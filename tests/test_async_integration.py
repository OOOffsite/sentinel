"""Independent wire tests for the adopted async transport contract (5eb33a3 and later adopted amendments).

Every request goes over loopback HTTP to a receiver started from a private copy of
tools/ and web/. All data is synthetic, in a throwaway journal and namespace.
"""
import http.client, json, pathlib, shutil, socket, subprocess, sys, tempfile, time, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tools')]
import test_native_evidence as native
import test_module as legacy
from jsonschema import Draft202012Validator

NODE = 'test-node'
CFG = dict(native.CFG, bindings={NODE: 'foundation.lead'})


def now(offset_s=0):
    return time.time_ns() - 1_000_000 + int(offset_s * 10**9)


def metrics(ts, activity='working'):
    """Reuse the legacy sample builder under this module's namespace and instance."""
    text = json.dumps(legacy.sample(ts, activity=activity))
    return json.loads(text.replace(legacy.NAMESPACE, 'fixture').replace(legacy.INSTANCE, 'fixture-instance'))


class Receiver:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        for name in ('tools', 'web'):
            shutil.copytree(HERE.parent / name, self.root / name, ignore=shutil.ignore_patterns('__pycache__'))
        (self.root / 'cfg.json').write_text(json.dumps(CFG))
        sock = socket.socket(); sock.bind(('127.0.0.1', 0)); self.port = sock.getsockname()[1]; sock.close()
        self.proc = None
        self.open = []
        self.start()

    def start(self):
        self.proc = subprocess.Popen(
            [sys.executable, '-B', str(self.root / 'tools/sentinel.py'), 'serve', '--config', str(self.root / 'cfg.json'),
             '--db', str(self.root / 'journal.sqlite'), '--port', str(self.port)],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        assert b'Sentinel' in self.proc.stdout.readline()
        self.proc.stdout.readline()

    def stop(self):
        for conn in self.open:
            conn.close()
        self.open = []
        self.proc.terminate(); self.proc.wait(timeout=10); self.proc.stdout.close()

    def close(self):
        self.stop(); self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def post(self, signal, payload, content_type='application/json'):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        status, raw = self.request('POST', '/v1/' + signal, body, {'Content-Type': content_type})
        return status, json.loads(raw)

    def get(self, path):
        return json.loads(self.request('GET', path)[1])

    def stream(self, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=8)
        conn.request('GET', '/api/v2/events', headers=headers or {})
        # Hold the socket: a Connection: close response detaches it from conn.
        sock = conn.sock
        response = conn.getresponse()
        stream = Stream(conn, sock, response)
        self.open.append(stream)
        return stream


class Stream:
    def __init__(self, conn, sock, response):
        self.conn, self.sock, self.response = conn, sock, response
        self.status = response.status

    def next(self, timeout=8):
        """Next dispatched event as (name, data, id), or None on timeout."""
        end = time.monotonic() + timeout
        name = data = ident = None
        while time.monotonic() < end:
            self.sock.settimeout(max(0.05, end - time.monotonic()))
            try:
                line = self.response.fp.readline()
            except (TimeoutError, OSError):
                return None
            if not line:
                return None
            line = line.decode().rstrip('\r\n')
            if line.startswith('event:'):
                name = line[6:].strip()
            elif line.startswith('data:'):
                data = line[5:].strip()
            elif line.startswith('id:'):
                ident = line[3:].strip()
            elif not line and data is not None:
                return name, json.loads(data), ident
        return None

    def next_snapshot(self, timeout=4):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            event = self.next(max(0.05, end - time.monotonic()))
            if event and event[0] == 'snapshot':
                return event[1]
        return None

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.response.close(); self.conn.close()


class Base(unittest.TestCase):
    def setUp(self):
        self.rx = Receiver()
        self.addCleanup(self.rx.close)

    def connected(self):
        stream = self.rx.stream()
        self.assertEqual(stream.status, 200)
        first = stream.next_snapshot()
        self.assertIsNotNone(first, 'no snapshot event on connect')
        return stream, first


class EventStream(Base):
    def test_first_event_shape_headers_and_empty_journal(self):
        stream, first = self.connected()
        self.assertEqual(stream.response.headers.get_content_type(), 'text/event-stream')
        self.assertEqual(stream.response.headers['Cache-Control'], 'no-store')
        self.assertEqual(stream.response.headers['X-Content-Type-Options'], 'nosniff')
        self.assertIsNone(stream.response.headers['Access-Control-Allow-Origin'])
        self.assertEqual(set(first), {'schema_version', 'epoch', 'observation_cursor', 'native_sample_id'})
        self.assertEqual((first['schema_version'], first['observation_cursor'], first['native_sample_id']), ('1.0.0', 0, None))

    def test_read_guard_applies(self):
        for headers in ({'Sec-Fetch-Site': 'cross-site'}, {'Sec-Fetch-Site': 'same-site'},
                        {'Origin': 'http://example.invalid'}):
            self.assertEqual(self.rx.stream(headers).status, 403, headers)

    def test_named_ping_arrives(self):
        stream, _ = self.connected()
        seen = []
        end = time.monotonic() + 7
        while time.monotonic() < end and 'ping' not in seen:
            event = stream.next(end - time.monotonic())
            if event:
                seen.append(event[0])
        self.assertIn('ping', seen)

    def test_commit_native_only_dedupe_and_rollback(self):
        stream, _ = self.connected()
        batch = metrics(now())
        self.assertEqual(self.rx.post('metrics', batch)[0], 200)
        after = stream.next_snapshot()
        self.assertEqual(after['observation_cursor'], self.rx.get('/api/v1/status')['cursor'])

        self.assertEqual(self.rx.post('logs', native.envelope(native.payload(now())))[0], 200)
        native_only = stream.next_snapshot()
        self.assertEqual(native_only['observation_cursor'], after['observation_cursor'])
        self.assertIsNotNone(native_only['native_sample_id'])

        self.assertEqual(self.rx.post('metrics', batch)[0], 200)
        bad = metrics(now(), activity='idle')
        bad['resourceMetrics'] += json.loads(json.dumps(bad['resourceMetrics']).replace('fixture-instance', 'other'))
        self.assertEqual(self.rx.post('metrics', bad)[0], 400)
        self.assertIsNone(stream.next_snapshot(3), 'dedupe or rollback announced a commit')

    def test_late_native_sample_still_advances_highest_id(self):
        stream, _ = self.connected()
        newer = now()
        self.rx.post('logs', native.envelope(native.payload(newer)))
        first = stream.next_snapshot()
        self.rx.post('logs', native.envelope(native.payload(newer - 10**9)))
        self.assertGreater(stream.next_snapshot()['native_sample_id'], first['native_sample_id'])

    def test_four_streams_then_503_and_slot_release(self):
        streams = [self.connected()[0] for _ in range(4)]
        self.assertEqual(self.rx.stream().status, 503)
        streams[0].close()
        end = time.monotonic() + 15
        status = 503
        while time.monotonic() < end and status != 200:
            time.sleep(1)
            status = self.rx.stream().status
        self.assertEqual(status, 200, 'slot not released after disconnect')

    def test_open_streams_do_not_block_ingest_or_reads(self):
        for _ in range(4):
            self.connected()
        started = time.monotonic()
        self.assertEqual(self.rx.post('metrics', metrics(now()))[0], 200)
        self.assertEqual(self.rx.request('GET', '/api/v2/snapshot')[0], 200)
        self.assertLess(time.monotonic() - started, 3)

    def test_restart_changes_epoch_and_resends_current_counters(self):
        self.rx.post('metrics', metrics(now()))
        _, before = self.connected()
        self.rx.stop(); self.rx.start()
        stream = self.rx.stream({'Last-Event-ID': 'stale.0.0'})
        after = stream.next_snapshot()
        self.assertNotEqual(after['epoch'], before['epoch'])
        self.assertEqual(after['observation_cursor'], before['observation_cursor'])


class Intake(Base):
    def test_currently_accepted_requests_stay_accepted(self):
        """Regression guard: a new rejection can block the pinned exporter."""
        for signal, payload in (('metrics', {'resourceMetrics': []}), ('logs', {'resourceLogs': []}),
                                ('metrics', metrics(now(86400)))):
            self.assertEqual(self.rx.post(signal, payload)[0], 200)

    def test_status_codes_unchanged_and_diagnostics_do_not_echo(self):
        self.rx.post('metrics', metrics(now()))
        secret = 'qa-submitted-marker'
        cases = [
            (b'{' + secret.encode(), 'application/json', 400),
            (json.loads(json.dumps(metrics(now())).replace('fixture-instance', secret)), 'application/json', 400),
            (json.loads(json.dumps(metrics(now())).replace('"fixture"', '"' + secret + '"')), 'application/json', 400),
            (metrics(now()), 'text/plain', 415),
        ]
        for payload, content_type, expected in cases:
            status, body = self.rx.post('metrics', payload, content_type)
            self.assertEqual(status, expected)
            self.assertNotIn(secret, json.dumps(body))
            self.assertLessEqual({'error', 'code', 'stage', 'status', 'retryable'}, set(body))
            self.assertIs(body['retryable'], False)

    def test_success_body_unchanged(self):
        batch = metrics(now())
        self.assertEqual(self.rx.post('metrics', batch), (200, {}))
        self.assertEqual(self.rx.post('metrics', batch), (200, {}))


class IntakeProjection(Base):
    """GET /api/v2/intake: fixed per-outcome request counts for one receiver process."""
    def outcomes(self):
        body = self.rx.get('/api/v2/intake')
        Draft202012Validator(json.loads((HERE.parent / 'contracts/intake.schema.json').read_text())).validate(body)
        return body, {(o['code'], o['status']): o['count'] for o in body['outcomes']}

    def test_counts_requests_not_rows_and_never_echoes(self):
        empty, counts = self.outcomes()
        self.assertEqual(counts, {})
        marker = 'qa-submitted-marker'
        batch = metrics(now())
        self.rx.post('metrics', batch); self.rx.post('metrics', batch)
        self.rx.post('metrics', {'resourceMetrics': []})
        self.rx.post('logs', native.envelope(native.payload(now())))
        self.rx.post('metrics', b'{' + marker.encode())
        self.rx.post('metrics', json.loads(json.dumps(batch).replace('fixture-instance', marker)))
        self.rx.post('metrics', batch, 'text/plain')
        self.rx.request('POST', '/v1/' + marker, b'{}', {'Content-Type': 'application/json'})
        body, counts = self.outcomes()
        self.assertEqual(counts, {('records_received', 200): 3, ('no_record', 200): 1, ('malformed_json', 400): 1,
                                  ('instance_changed', 400): 1, ('unsupported_media', 415): 1, ('unsupported_signal', 404): 1})
        self.assertNotIn(marker, json.dumps(body))
        self.assertEqual(body['epoch'], empty['epoch'])

    def test_browser_originated_posts_only_reach_the_guard_row(self):
        for headers in ({'Origin': 'http://example.invalid'}, {'Sec-Fetch-Site': 'cross-site'}):
            for path in ('/v1/metrics', '/v1/unknown'):
                self.rx.request('POST', path, b'not json', dict(headers, **{'Content-Type': 'text/plain'}))
        self.assertEqual(self.outcomes()[1], {('request_forbidden', 403): 4})

    def test_reads_are_guarded_and_never_counted(self):
        self.rx.request('GET', '/api/v1/status')
        for site in ('same-site', 'cross-site'):
            headers = {'Sec-Fetch-Site': site, 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-User': '?1'}
            self.assertEqual(self.rx.request('GET', '/api/v2/intake', headers=headers)[0], 403)
        self.assertEqual(self.outcomes()[1], {})

    def test_restart_resets_counts_and_matches_the_stream_epoch(self):
        self.rx.post('metrics', metrics(now()))
        before = self.outcomes()[0]
        self.rx.stop(); self.rx.start()
        after, counts = self.outcomes()
        self.assertEqual(counts, {})
        self.assertNotEqual(after['epoch'], before['epoch'])
        self.assertEqual(self.connected()[1]['epoch'], after['epoch'])


class FutureClock(Base):
    def seat(self, path='/api/v1/snapshot'):
        return next(s for s in self.rx.get(path)['seats'] if s['node_id'] == NODE)

    def test_later_correct_sample_wins_over_future_sample(self):
        self.rx.post('metrics', metrics(now()))
        self.rx.post('metrics', metrics(now(86400), activity='working'))
        self.rx.post('metrics', metrics(now(), activity='idle'))
        self.assertEqual((self.seat()['presence'], self.seat()['activity']), ('running', 'idle'))

    def test_ahead_source_is_unknown_and_stays_excluded_after_its_time(self):
        """Zero receipt allowance: never show the older value, never admit the point later."""
        self.rx.post('metrics', metrics(now()))
        self.rx.post('metrics', metrics(now(2), activity='idle'))
        view = lambda: (self.seat()['presence'], self.seat()['activity'])
        self.assertEqual(view(), ('unknown', 'unknown'))
        time.sleep(2.2)
        self.assertEqual(view(), ('unknown', 'unknown'))
        self.rx.post('metrics', metrics(now(), activity='needs-input'))
        self.assertEqual(view(), ('running', 'needs-input'))

    def test_exact_resend_does_not_clear_a_block_and_every_cursor_replays(self):
        good = metrics(now())
        views, cursors = [], []
        for batch in (good, metrics(now(3600), activity='idle'), good, metrics(now(), activity='needs-input')):
            self.assertEqual(self.rx.post('metrics', batch)[0], 200)
            cursors.append(self.rx.get('/api/v1/status')['cursor'])
            views.append(self.seat()['activity'])
        self.assertEqual(views, ['working', 'unknown', 'unknown', 'needs-input'])
        self.rx.stop(); self.rx.start()
        self.assertEqual([self.seat(f'/api/v1/snapshot?at={c}')['activity'] for c in cursors], views)

    def test_replay_stays_deterministic_and_records_are_kept(self):
        self.rx.post('metrics', metrics(now()))
        cursor = self.rx.get('/api/v1/status')['cursor']
        before = self.seat(f'/api/v1/snapshot?at={cursor}')
        self.rx.post('metrics', metrics(now(86400)))
        count = self.rx.get('/api/v1/status')['record_count']
        self.rx.post('metrics', metrics(now(), activity='idle'))
        self.assertEqual(self.seat(f'/api/v1/snapshot?at={cursor}'), before)
        self.assertGreater(self.rx.get('/api/v1/status')['record_count'], count)


class AssetPinning(Base):
    def test_disk_edit_and_delete_do_not_change_served_assets(self):
        paths = ('/', '/assets/live-adapter.js', '/assets/sentinel-elements.js', '/assets/sentinel.css')
        before = {p: self.rx.request('GET', p) for p in paths}
        web = self.rx.root / 'web'
        (web / 'live.html').write_text('<!doctype html>later')
        (web / 'assets/live-adapter.js').write_text('// later generation')
        (web / 'assets/sentinel.css').unlink()
        for path in paths:
            self.assertEqual(self.rx.request('GET', path), before[path], path)


class DocumentNavigation(Base):
    """Proposed exception: a user-activated top-level navigation may load the two documents."""
    NAV = {'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-User': '?1'}

    def status(self, path, extra, method='GET'):
        headers = {k: v for k, v in dict(self.NAV, **extra).items() if v is not None}
        return self.rx.request(method, path, b'{}' if method == 'POST' else None, headers)[0]

    def test_user_navigation_loads_documents(self):
        for site in ('same-site', 'cross-site'):
            for path in ('/', '/simulation.html'):
                self.assertEqual(self.status(path, {'Sec-Fetch-Site': site}), 200, (site, path))

    def test_documents_sever_the_opener(self):
        for path in ('/', '/simulation.html'):
            conn = http.client.HTTPConnection('127.0.0.1', self.rx.port, timeout=10)
            conn.request('GET', path)
            response = conn.getresponse(); response.read(); conn.close()
            self.assertEqual(response.headers['Cross-Origin-Opener-Policy'], 'same-origin', path)

    def test_everything_else_stays_refused(self):
        for site in ('same-site', 'cross-site'):
            for path in ('/assets/live-adapter.js', '/assets/sentinel.css', '/api/v1/status', '/api/v1/roster',
                         '/api/v1/history', '/api/v2/snapshot', '/api/v2/events', '/unknown', '//api/v1/status'):
                self.assertEqual(self.status(path, {'Sec-Fetch-Site': site}), 403, (site, path))
            for change in ({'Sec-Fetch-User': None}, {'Sec-Fetch-User': '?0'}, {'Sec-Fetch-Mode': None},
                           {'Sec-Fetch-Mode': 'cors'}, {'Sec-Fetch-Mode': 'no-cors'}, {'Sec-Fetch-Dest': None},
                           {'Sec-Fetch-Dest': 'iframe'}, {'Sec-Fetch-Dest': 'empty'}, {'Sec-Fetch-Dest': 'script'},
                           {'Origin': 'http://example.invalid'}, {'Origin': f'http://127.0.0.1:{self.rx.port}'},
                           {'Origin': 'null'}, {'Host': 'example.invalid'}):
                self.assertEqual(self.status('/', dict(change, **{'Sec-Fetch-Site': site})), 403, (site, change))
            for path in ('/', '/v1/metrics', '/v1/logs'):
                self.assertEqual(self.status(path, {'Sec-Fetch-Site': site}, 'POST'), 403, (site, path))


if __name__ == '__main__':
    unittest.main()
