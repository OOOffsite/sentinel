"""Independent runtime checks for the optional v3 evidence sources. Synthetic only, no network.

The receiver runs in its own process. Its GitHub collector is replaced by the repository's
offline fixture transport; the desktop source reads a local synthetic snapshot.
"""
import http.client, json, os, pathlib, socket, subprocess, sys, tempfile, time, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tools')]
import test_async_integration as wire
import test_desktop_evidence as de
import test_github_build_evidence as gh
import test_evidence_sources as backend

LAUNCH = '''
import json, pathlib, sys, time
sys.path[:0] = [{tools!r}, {tests!r}]
import sentinel as s, evidence_sources as e, test_github_build_evidence as gh
root = pathlib.Path({root!r})
store = s.Store(root / 'journal.sqlite', json.loads((root / 'cfg.json').read_text()),
                json.loads((root / 'evidence.json').read_text()) if (root / 'evidence.json').exists() else None)
def github():
    if (root / 'raise').exists(): raise RuntimeError('qa-secret-exception-text')
    return gh.g.collect(gh.CFG, transport=gh.fixture(), now_ns=time.time_ns)
s.server(store, {port}, evidence_coordinator=e.Coordinator(store.evidence, collectors={{'github': github}}))
'''
THREAD = de.PARENT


class Receiver:
    def __init__(self, sources=('github', 'desktop'), captured_offset=-1, fail_github=False):
        self.tmp = tempfile.TemporaryDirectory(); self.root = pathlib.Path(self.tmp.name).resolve()
        (self.root / 'cfg.json').write_text(json.dumps(backend.BASE))
        self.captured(captured_offset)
        if fail_github: (self.root / 'raise').touch()
        entries = {'github': {'interval_seconds': 180, 'ttl_seconds': 180, 'config': gh.CFG},
                   'desktop': {'interval_seconds': 5, 'ttl_seconds': 90, 'config': {
                       'project_id': 'sentinel', 'host_id': 'local', 'epoch_id': 'fixture-epoch', 'policy_sha256': 'a' * 64,
                       'thread_ids': [de.PARENT, de.SUCCESSOR], 'snapshot_path': str(self.root / 'desktop.json')}}}
        if sources:
            self.declare({k: entries[k] for k in sources})
        sock = socket.socket(); sock.bind(('127.0.0.1', 0)); self.port = sock.getsockname()[1]; sock.close()
        self.open, self.proc = [], None
        self.start()

    def declare(self, entries):
        (self.root / 'evidence.json').write_text(json.dumps(
            {'schema_version': '1.0.0', 'project_id': 'sentinel', 'sources': entries}))

    def captured(self, offset_s):
        # Whole seconds, matching the declared precision.
        self.captured_ns = str((int(time.time()) + offset_s) * 10**9)
        value = de.envelope(de.observation(self.captured_ns))
        value['project_id'] = 'sentinel'
        (self.root / 'desktop.json').write_text(json.dumps(value))

    def start(self):
        code = LAUNCH.format(tools=str(HERE.parent / 'tools'), tests=str(HERE), root=str(self.root), port=self.port)
        self.proc = subprocess.Popen([sys.executable, '-B', '-c', code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        assert b'Sentinel' in self.proc.stdout.readline(); self.proc.stdout.readline()

    stop = wire.Receiver.stop
    request = wire.Receiver.request
    get = wire.Receiver.get

    def stream(self, path):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=8); conn.request('GET', path)
        sock = conn.sock; response = conn.getresponse()
        stream = wire.Stream(conn, sock, response); self.open.append(stream)
        return stream

    def evidence(self, query=''):
        body = self.get('/api/v3/evidence' + query)
        backend.validate('evidence-v3.schema.json', body)
        return body

    def sampled(self, *names, timeout=8):
        end = time.monotonic() + timeout
        while True:
            body = self.evidence()
            if all(body['sources'][n] and body['sources'][n]['state'] != 'waiting' for n in names): return body
            assert time.monotonic() < end, 'sources never sampled: ' + json.dumps(body)[:300]
            time.sleep(0.2)

    def close(self):
        self.stop(); self.tmp.cleanup()


class Base(unittest.TestCase):
    def receiver(self, **kw):
        rx = Receiver(**kw); self.addCleanup(rx.close); return rx


class DefaultOff(Base):
    def test_no_config_means_404_and_disabled_coverage_without_new_tables(self):
        rx = self.receiver(sources=())
        for path in ('/api/v3/evidence', '/api/v3/events'):
            self.assertEqual(rx.request('GET', path)[0], 404, path)
        coverage = rx.get('/api/v3/coverage'); backend.validate('coverage-v3.schema.json', coverage)
        self.assertEqual([d['state'] for d in coverage['domains']], ['disabled', 'disabled'])
        self.assertEqual(coverage['evidence_revision'], 0)


class Runtime(Base):
    def test_responses_match_schemas_and_coverage_agrees(self):
        rx = self.receiver()
        body = rx.sampled('github', 'desktop')
        self.assertEqual({k: v['state'] for k, v in body['sources'].items()}, {'github': 'current', 'desktop': 'current'})
        coverage = rx.get('/api/v3/coverage'); backend.validate('coverage-v3.schema.json', coverage)
        self.assertEqual([d['id'] for d in coverage['domains']], ['github', 'desktop'])
        self.assertEqual(coverage['domains'][1]['state'], 'partial')  # one of two configured threads
        self.assertNotIn(str(rx.root), json.dumps([body, coverage]))
        if os.environ.get('QA_DUMP'):
            pathlib.Path(os.environ['QA_DUMP']).write_text(json.dumps(body))

    def test_query_and_guard_rejections(self):
        rx = self.receiver(); high = rx.sampled('github')['high_watermark']
        for query in ('?at=-1', '?at=x', '?at=', '?at=01', f'?at={high + 1000}', '?at=1&at=1', '?x=1'):
            self.assertEqual(rx.request('GET', '/api/v3/evidence' + query)[0], 400, query)
        for path in ('/api/v3/coverage?x=1', '/api/v3/events?x=1'):
            self.assertEqual(rx.request('GET', path)[0], 400, path)
        for path in ('/api/v3/evidence', '/api/v3/coverage', '/api/v3/events'):
            self.assertEqual(rx.request('GET', path, headers={'Sec-Fetch-Site': 'same-site'})[0], 403, path)

    def test_replay_is_stable_across_later_samples_and_restart(self):
        rx = self.receiver()
        first = rx.sampled('github', 'desktop'); at = f"?at={first['cursor']}"
        before = rx.evidence(at)
        time.sleep(5.5)
        self.assertGreater(rx.evidence()['high_watermark'], first['high_watermark'])
        after = rx.evidence(at)
        self.assertEqual(after['sources'], before['sources'])
        rx.stop(); rx.start()
        self.assertEqual(rx.evidence(at)['sources'], before['sources'])

    def test_source_only_change_notifies_v3_but_not_v2_and_streams_share_the_cap(self):
        rx = self.receiver(sources=('desktop',)); rx.sampled('desktop')
        v3, v2 = rx.stream('/api/v3/events'), rx.stream('/api/v2/events')
        a, b = v3.next_snapshot(), v2.next_snapshot()
        self.assertEqual(set(a), {'schema_version', 'epoch', 'observation_cursor', 'native_sample_id', 'evidence_revision'})
        self.assertEqual(set(b), {'schema_version', 'epoch', 'observation_cursor', 'native_sample_id'})
        later = v3.next_snapshot(8)
        self.assertGreater(later['evidence_revision'], a['evidence_revision'])
        self.assertEqual(later['observation_cursor'], a['observation_cursor'])
        self.assertIsNone(v2.next_snapshot(1))
        rx.stream('/api/v2/events'); rx.stream('/api/v3/events')
        for path in ('/api/v2/events', '/api/v3/events'):
            self.assertEqual(rx.stream(path).status, 503, path)

    def test_future_capture_stays_quarantined_after_its_time_and_restart(self):
        rx = self.receiver(sources=('desktop',), captured_offset=6)
        view = rx.sampled('desktop')['sources']['desktop']
        self.assertEqual((view['state'], view['admission']), ('unknown', 'future_clock'))
        time.sleep(8)  # reread of the same file, now no longer in the future
        for _ in range(2):
            view = rx.sampled('desktop')['sources']['desktop']
            self.assertEqual((view['state'], view['admission']), ('unknown', 'future_clock'))
            rx.stop(); rx.start(); time.sleep(0.5)
        rx.captured(-1); time.sleep(5.5)
        self.assertEqual(rx.evidence()['sources']['desktop']['state'], 'current')

    def test_collector_failure_is_a_fixed_code_without_exception_text(self):
        rx = self.receiver(sources=('github',), fail_github=True)
        body = rx.sampled('github'); view = body['sources']['github']
        self.assertEqual((view['state'], view['error'], view['payload']), ('unknown', 'source_unavailable', None))
        coverage = rx.get('/api/v3/coverage')
        self.assertEqual(coverage['domains'][0]['state'], 'unavailable')
        self.assertNotIn('qa-secret', json.dumps([body, coverage]))

    def test_selection_change_opens_a_new_epoch_and_keeps_history(self):
        rx = self.receiver(sources=('desktop',))
        old = rx.sampled('desktop'); epoch = old['sources']['desktop']['binding_epoch']
        at = f"?at={old['cursor']}"; before = rx.evidence(at)['sources']
        rx.stop()
        entry = json.loads((rx.root / 'evidence.json').read_text())['sources']['desktop']
        rx.declare({'desktop': dict(entry, ttl_seconds=120)}); rx.start()
        self.assertNotEqual(rx.evidence()['sources']['desktop']['binding_epoch'], epoch)
        self.assertEqual(rx.evidence(at)['sources'], before)


if __name__ == '__main__':
    unittest.main()
