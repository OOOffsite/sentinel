"""Receiver transport behaviour over real loopback HTTP, with synthetic fixtures only."""
import contextlib, json, pathlib, shutil, socket, sqlite3, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = {'version': '1.1.0', 'project_id': 'fixture', 'title': 'Fixture', 'namespace': 'fixture', 'ttl_seconds': 90,
       'bindings': {}, 'roster': [{'seat': 'dev.lead', 'team': 'dev', 'runtime': 'codex'}]}


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def receiver(folder, tree=ROOT, launcher=()):
    config = folder / 'config.json'
    config.write_text(json.dumps(CFG))
    port = free_port()
    with (folder / 'stderr.txt').open('w') as stderr:
        process = subprocess.Popen(
            [sys.executable, '-B', *launcher, str(tree / 'tools/sentinel.py'), 'serve', '--config', str(config),
             '--db', str(folder / 'journal.sqlite'), '--port', str(port)],
            stdout=subprocess.PIPE, stderr=stderr)
        try:
            assert b'Sentinel' in process.stdout.readline()
            process.stdout.readline()
            yield f'http://127.0.0.1:{port}'
        finally:
            process.terminate()
            process.communicate(timeout=5)


def fetch(url, data=None, headers=None):
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class AssetCoherence(Case):
    def test_running_receiver_serves_the_asset_bytes_it_started_with(self):
        tree = self.folder / 'tree'
        for part in ('tools', 'web'):
            shutil.copytree(ROOT / part, tree / part)
        routes = ['/assets/live-adapter.js', '/assets/sentinel.css', '/simulation.html']
        with receiver(self.folder, tree) as base:
            before = {route: fetch(base + route) for route in routes}
            (tree / 'web/assets/live-adapter.js').write_text('// replaced by an in-place upgrade')
            (tree / 'web/assets/sentinel.css').unlink()
            (tree / 'web/simulation.html').write_text('replaced')
            after = {route: fetch(base + route) for route in routes}
        self.assertEqual(before, after)

    def test_asset_missing_at_start_stays_unavailable(self):
        tree = self.folder / 'tree'
        for part in ('tools', 'web'):
            shutil.copytree(ROOT / part, tree / part)
        asset = tree / 'web/assets/sentinel.css'
        original = asset.read_bytes()
        asset.unlink()
        with receiver(self.folder, tree) as base:
            asset.write_bytes(original)
            status, _ = fetch(base + '/assets/sentinel.css')
        self.assertEqual(status, 503)


MARKER = 'SECRET-MARKER'


def kv(key, value):
    return {'key': key, 'value': {'stringValue': value}}


def resource(instance='inst-a', namespace='fixture'):
    return {'attributes': [kv('service.name', 'openrig-telemetry-exporter'),
                           kv('openrig.source.namespace', namespace), kv('service.instance.id', instance)]}


def log_batch(instance='inst-a', namespace='fixture', version='1', name='openrig.telemetry.gap', count=1, observed=1000):
    record = {'body': {'stringValue': name}, 'observedTimeUnixNano': str(observed), 'attributes': []}
    return {'resourceLogs': [{'resource': resource(instance, namespace), 'scopeLogs': [
        {'scope': {'name': 'openrig.telemetry.queue_transitions', 'version': version}, 'logRecords': [record] * count}]}]}


def native_batch(observed, digest='a' * 64):
    nothing = {'state': 'unavailable', 'reason': 'source_unavailable', 'rows': []}
    payload = {'schema_version': '1.0.0', 'config_digest': digest, 'source_version': '0.7.21', 'source_boot': 'boot-a',
               'observed_ns': str(observed), 'transport': {**nothing, 'truncated': False},
               'health': {**nothing, 'scope': 'rig', 'coverage_scope': 'source_global', 'evaluated_ns': None,
                          'source_evaluated_ns': None, 'truncated': False, 'coverage': []},
               'missions': {**nothing, 'declared_total': 0, 'indexed_count': 0}}
    record = {'body': {'stringValue': 'sentinel.native.snapshot'}, 'observedTimeUnixNano': str(observed),
              'attributes': [kv('sentinel.native.payload', json.dumps(payload))]}
    return {'resourceLogs': [{'resource': resource(), 'scopeLogs': [
        {'scope': {'name': 'sentinel.openrig.native', 'version': '1'}, 'logRecords': [record]}]}]}


def post(base, body, path='/v1/logs', headers=None):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    status, reply = fetch(base + path, raw, {'Content-Type': 'application/json', **(headers or {})})
    return status, json.loads(reply)


class IntakeDiagnostics(Case):
    def test_each_existing_failure_keeps_its_status_and_names_a_fixed_reason(self):
        schema = json.loads((ROOT / 'contracts/intake-error.schema.json').read_text())
        batch = 'unsupported or malformed telemetry batch'
        bad_native = native_batch(1000)
        bad_native['resourceLogs'][0]['scopeLogs'][0]['logRecords'][0]['attributes'][0]['value']['stringValue'] = MARKER
        cases = [
            (dict(body=b'{' + MARKER.encode()), 400, batch, 'malformed_json', 'parse'),
            (dict(body={MARKER: 1}), 400, batch, 'invalid_envelope', 'validate'),
            (dict(body=log_batch(version=MARKER)), 400, batch, 'unsupported_scope', 'validate'),
            (dict(body=log_batch(name=MARKER)), 400, batch, 'unsupported_record', 'validate'),
            (dict(body=log_batch(namespace=MARKER)), 400, batch, 'source_mismatch', 'validate'),
            (dict(body=log_batch(count=449)), 400, batch, 'batch_limit', 'validate'),
            (dict(body=log_batch(observed=MARKER)), 400, batch, 'invalid_batch', 'validate'),
            (dict(body=bad_native), 400, batch, 'native_payload_invalid', 'validate'),
            (dict(body=log_batch(instance='inst-other')), 400, batch, 'instance_changed', 'commit'),
            (dict(body=native_batch(2000, 'b' * 64)), 400, batch, 'native_config_changed', 'commit'),
            (dict(body=b''), 413, 'invalid batch length', 'invalid_length', 'headers'),
            (dict(body={}, headers={'Content-Type': 'text/plain'}), 415, 'OTLP JSON only', 'unsupported_media', 'headers'),
            (dict(body={}, path='/v1/traces'), 404, 'unsupported OTLP signal', 'unsupported_signal', 'route'),
            (dict(body={}, headers={'Origin': 'https://other.example'}), 403, 'local exporter only', 'request_forbidden', 'guard'),
        ]
        with receiver(self.folder) as base:
            self.assertEqual(post(base, log_batch()), (200, {}))
            self.assertEqual(post(base, native_batch(1000)), (200, {}))
            before = fetch(base + '/api/v1/history')
            for request, status, error, code, stage in cases:
                with self.subTest(code=code):
                    got_status, reply = post(base, **request)
                    self.assertEqual((got_status, reply), (status, {
                        'error': error, 'code': code, 'stage': stage, 'status': status, 'retryable': False}))
                    Draft202012Validator(schema).validate(reply)
                    self.assertNotIn(MARKER, json.dumps(reply))
            self.assertEqual(fetch(base + '/api/v1/history'), before)

    def test_locked_journal_is_reported_as_retryable(self):
        with receiver(self.folder) as base:
            with contextlib.closing(sqlite3.connect(self.folder / 'journal.sqlite')) as lock:
                lock.execute('BEGIN IMMEDIATE')
                status, reply = post(base, log_batch())
        self.assertEqual((status, reply['code'], reply['stage'], reply['retryable']),
                         (503, 'journal_unavailable', 'commit', True))

    def test_empty_and_future_dated_batches_stay_accepted(self):
        with receiver(self.folder) as base:
            self.assertEqual(post(base, {'resourceLogs': []}), (200, {}))
            self.assertEqual(post(base, log_batch(observed=2 ** 63)), (200, {}))


@contextlib.contextmanager
def stream(base):
    with urllib.request.urlopen(base + '/api/v2/events', timeout=8) as response:
        yield response


def next_event(response):
    fields = {}
    while True:
        line = response.readline().decode()
        if line in ('\n', ''):
            if 'event' in fields or line == '':
                return fields.get('event'), json.loads(fields.get('data', 'null'))
            continue
        key, _, value = line.rstrip('\n').partition(': ')
        fields[key] = value


def next_snapshot(response):
    while True:
        name, data = next_event(response)
        if name != 'ping':
            assert name == 'snapshot', name
            return data


class EventStream(Case):
    def test_reports_current_counters_then_only_committed_changes(self):
        schema = json.loads((ROOT / 'contracts/stream-event.schema.json').read_text())
        with receiver(self.folder) as base, stream(base) as events:
            self.assertEqual(events.headers.get_content_type(), 'text/event-stream')
            self.assertEqual(events.headers['Cache-Control'], 'no-store')
            self.assertEqual(events.headers['X-Content-Type-Options'], 'nosniff')
            self.assertIsNone(events.headers['Access-Control-Allow-Origin'])
            first = next_snapshot(events)
            Draft202012Validator(schema).validate(first)
            self.assertEqual((first['observation_cursor'], first['native_sample_id']), (0, None))
            post(base, native_batch(1000))
            native_only = next_snapshot(events)
            self.assertEqual((native_only['observation_cursor'], native_only['native_sample_id']), (0, 1))
            post(base, native_batch(900))  # late sample is stale but still changes the view
            self.assertEqual(next_snapshot(events)['native_sample_id'], 2)
            post(base, native_batch(900))  # exact duplicate
            post(base, log_batch(version='999'))  # rejected
            self.assertEqual(next_event(events), ('ping', {}))
            post(base, log_batch())
            self.assertEqual(next_snapshot(events), {**first, 'observation_cursor': 1, 'native_sample_id': 2})
            with stream(base) as reconnected:
                self.assertEqual(next_snapshot(reconnected)['observation_cursor'], 1)

    def test_epoch_changes_when_the_receiver_restarts(self):
        epochs = []
        for _ in range(2):
            with receiver(self.folder) as base, stream(base) as events:
                epochs.append(next_snapshot(events)['epoch'])
        self.assertNotEqual(*epochs)

    def test_four_streams_then_503_and_a_closed_stream_frees_its_slot(self):
        with receiver(self.folder) as base:
            held = [urllib.request.urlopen(base + '/api/v2/events', timeout=8) for _ in range(4)]
            try:
                for response in held:
                    next_snapshot(response)
                status, body = fetch(base + '/api/v2/events')
                self.assertEqual((status, json.loads(body)['code']), (503, 'stream_capacity'))
                self.assertEqual(post(base, log_batch()), (200, {}))  # intake is not starved
                held.pop().close()
                deadline = time.monotonic() + 3
                while True:
                    try:
                        held.append(urllib.request.urlopen(base + '/api/v2/events', timeout=8))
                        break
                    except urllib.error.HTTPError:
                        self.assertLess(time.monotonic(), deadline, 'closed stream kept its slot')
                        time.sleep(0.1)
            finally:
                for response in held:
                    response.close()

    def test_stream_keeps_the_read_guard(self):
        with receiver(self.folder) as base:
            for headers in ({'Origin': 'https://other.example'}, {'Sec-Fetch-Site': 'same-site'}):
                self.assertEqual(fetch(base + '/api/v2/events', headers=headers)[0], 403)


class HighDescriptors(Case):
    def test_stream_survives_descriptors_above_the_select_limit(self):
        # Hold 1100 descriptors before serving, so every accepted socket is numbered above FD_SETSIZE.
        launcher = ('import os,resource,runpy,sys;'
                    'resource.setrlimit(resource.RLIMIT_NOFILE,(4096,resource.getrlimit(resource.RLIMIT_NOFILE)[1]));'
                    'held=[os.open(os.devnull,os.O_RDONLY) for _ in range(1100)];'
                    'sys.argv=sys.argv[1:];sys.path.insert(0,os.path.dirname(sys.argv[0]));'
                    "runpy.run_path(sys.argv[0],run_name='__main__')")
        with receiver(self.folder, launcher=['-c', launcher]) as base, stream(base) as events:
            next_snapshot(events)
            self.assertEqual(next_event(events), ('ping', {}))


def intake(base):
    status, body = fetch(base + '/api/v2/intake')
    assert status == 200, status
    return json.loads(body)


def counts(view):
    return {(row['code'], row['stage'], row['status']): row['count'] for row in view['outcomes']}


class IntakeProjection(Case):
    def test_counts_completed_requests_by_fixed_outcome_and_nothing_submitted(self):
        schema = json.loads((ROOT / 'contracts/intake.schema.json').read_text())
        with receiver(self.folder) as base:
            empty = intake(base)
            Draft202012Validator(schema).validate(empty)
            self.assertEqual(empty['outcomes'], [])
            with stream(base) as events:
                self.assertEqual(next_snapshot(events)['epoch'], empty['epoch'])
            post(base, log_batch())
            post(base, log_batch())  # exact duplicate still counts as a request
            post(base, native_batch(1000))
            post(base, {'resourceLogs': []})
            post(base, log_batch(namespace=MARKER))
            post(base, {}, path='/v1/' + MARKER)
            post(base, log_batch(), headers={'Origin': 'https://other.example'})
            fetch(base + '/api/v1/status')
            view = intake(base)
        Draft202012Validator(schema).validate(view)
        self.assertEqual(counts(view), {
            ('no_record', 'validate', 200): 1, ('records_received', 'commit', 200): 3,
            ('request_forbidden', 'guard', 403): 1, ('source_mismatch', 'validate', 400): 1,
            ('unsupported_signal', 'route', 404): 1})
        keys = [(row['code'], row['stage'], row['status']) for row in view['outcomes']]
        self.assertEqual(keys, sorted(keys))
        self.assertNotIn(MARKER, json.dumps(view))
        self.assertEqual((view['epoch'], view['since_ns']), (empty['epoch'], empty['since_ns']))
        with receiver(self.folder) as base:
            restarted = intake(base)
        self.assertNotEqual(restarted['epoch'], view['epoch'])
        self.assertEqual(restarted['outcomes'], [])

    def test_concurrent_requests_are_all_counted(self):
        with receiver(self.folder) as base:
            with ThreadPoolExecutor(4) as pool:  # stay within the receiver's listen backlog
                list(pool.map(lambda n: post(base, log_batch(observed=n) if n % 2 else {'x': 1}), range(40)))
                views = list(pool.map(lambda _: intake(base), range(8)))
        for view in views:
            self.assertEqual(counts(view), {('invalid_envelope', 'validate', 400): 20,
                                            ('records_received', 'commit', 200): 20})

    def test_failed_response_write_after_commit_is_not_counted(self):
        launcher = ('import os,socketserver,sys;sys.argv=sys.argv[1:];sys.path.insert(0,os.path.dirname(sys.argv[0]));'
                    'write=socketserver._SocketWriter.write\n'
                    'def broken(self,data):\n'
                    '    if bytes(data)==b"{}": raise BrokenPipeError\n'
                    '    return write(self,data)\n'
                    'socketserver._SocketWriter.write=broken\n'
                    'import sentinel;sentinel.main()')
        with receiver(self.folder, launcher=['-c', launcher]) as base:
            with self.assertRaises(Exception):
                post(base, log_batch())
            self.assertEqual(len(json.loads(fetch(base + '/api/v1/history')[1])['rows']), 1)
            self.assertEqual(intake(base)['outcomes'], [])

    def test_counts_saturate_and_keep_the_latest_occurrence_when_the_clock_regresses(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import sentinel
        with patch.object(sentinel.time, 'time_ns', return_value=500):
            tally = sentinel.IntakeCounts()
            tally.add('no_record', 'validate', 200)
        tally.rows[('no_record', 'validate', 200)] = (9007199254740991, '500')
        with patch.object(sentinel.time, 'time_ns', return_value=100):
            tally.add('no_record', 'validate', 200)
        self.assertEqual(tally.view(), [{'code': 'no_record', 'stage': 'validate', 'status': 200,
                                         'retryable': False, 'count': 9007199254740991, 'last_ns': '100'}])

    def test_projection_keeps_the_read_guard(self):
        with receiver(self.folder) as base:
            self.assertEqual(fetch(base + '/api/v2/intake', headers={'Sec-Fetch-Site': 'same-site'})[0], 403)
            with urllib.request.urlopen(base + '/api/v2/intake', timeout=8) as response:
                self.assertEqual(response.headers['Cache-Control'], 'no-store')


class StreamLifetime(Case):
    SHORT = 3

    def test_every_stream_ends_and_frees_its_slot_even_if_nothing_is_read(self):
        launcher = ('import os,sys;sys.argv=sys.argv[1:];sys.path.insert(0,os.path.dirname(sys.argv[0]));'
                    f'import sentinel;sentinel.STREAM_SECONDS={self.SHORT};sentinel.main()')
        with receiver(self.folder, launcher=['-c', launcher]) as base:
            started = time.monotonic()
            held = [urllib.request.urlopen(base + '/api/v2/events', timeout=8) for _ in range(4)]
            try:
                self.assertEqual(fetch(base + '/api/v2/events')[0], 503)
                reader = held[0]
                first = next_snapshot(reader)
                while reader.readline():  # ends only when the receiver closes
                    self.assertLess(time.monotonic() - started, self.SHORT + 4)
                self.assertGreaterEqual(time.monotonic() - started, self.SHORT)
                time.sleep(1.5)  # the other three were never read
                with stream(base) as again:
                    self.assertEqual(next_snapshot(again), first)  # ordinary reconnect, same epoch
            finally:
                for response in held:
                    response.close()

    def test_default_lifetime_is_five_minutes(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import sentinel
        self.assertEqual(sentinel.STREAM_SECONDS, 300)


class DocumentNavigation(Case):
    CLICK = {'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-User': '?1'}

    def test_user_navigation_from_another_loopback_page_opens_only_the_two_documents(self):
        with receiver(self.folder) as base:
            for site in ('same-site', 'cross-site'):
                for path in ('/', '/simulation.html'):
                    with self.subTest(site=site, path=path):
                        request = urllib.request.Request(base + path, headers={**self.CLICK, 'Sec-Fetch-Site': site})
                        with urllib.request.urlopen(request, timeout=8) as response:
                            self.assertEqual(response.status, 200)
                            self.assertEqual(response.headers['Cross-Origin-Opener-Policy'], 'same-origin')

    def test_every_other_cross_page_request_stays_refused(self):
        with receiver(self.folder) as base:
            for site in ('same-site', 'cross-site'):
                click = {**self.CLICK, 'Sec-Fetch-Site': site}
                cases = {
                    'no mode': {**click, 'Sec-Fetch-Mode': None}, 'fetch': {**click, 'Sec-Fetch-Mode': 'cors'},
                    'nested navigation': {**click, 'Sec-Fetch-Mode': 'nested-navigate'},
                    'iframe': {**click, 'Sec-Fetch-Dest': 'iframe'}, 'no dest': {**click, 'Sec-Fetch-Dest': None},
                    'script navigation': {**click, 'Sec-Fetch-User': None}, 'user ?0': {**click, 'Sec-Fetch-User': '?0'},
                    'foreign origin': {**click, 'Origin': 'https://other.example'},
                    'own origin': {**click, 'Origin': base}, 'null origin': {**click, 'Origin': 'null'},
                    'bad host': {**click, 'Host': 'other.example'},
                }
                for label, headers in cases.items():
                    with self.subTest(site=site, case=label):
                        sent = {key: value for key, value in headers.items() if value is not None}
                        self.assertEqual(fetch(base + '/', headers=sent)[0], 403)
                for path in ('/assets/live-adapter.js', '/api/v1/status', '/api/v1/roster', '/api/v1/snapshot',
                             '/api/v1/history', '/api/v2/snapshot', '/api/v2/events', '/api/v2/intake', '/missing'):
                    with self.subTest(site=site, path=path):
                        self.assertEqual(fetch(base + path, headers=click)[0], 403)
                with self.subTest(site=site, method='POST'):
                    self.assertEqual(post(base, log_batch(), headers=click)[0], 403)
                    self.assertEqual(fetch(base + '/', data=b'{}', headers=click)[0], 403)


if __name__ == '__main__':
    unittest.main(verbosity=2)
