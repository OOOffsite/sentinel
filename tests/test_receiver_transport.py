"""Receiver transport behaviour over real loopback HTTP, with synthetic fixtures only."""
import contextlib, json, pathlib, shutil, socket, sqlite3, subprocess, sys, tempfile, unittest, urllib.error, urllib.request
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = {'version': '1.1.0', 'project_id': 'fixture', 'title': 'Fixture', 'namespace': 'fixture', 'ttl_seconds': 90,
       'bindings': {}, 'roster': [{'seat': 'dev.lead', 'team': 'dev', 'runtime': 'codex'}]}


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def receiver(folder, tree=ROOT):
    config = folder / 'config.json'
    config.write_text(json.dumps(CFG))
    port = free_port()
    with (folder / 'stderr.txt').open('w') as stderr:
        process = subprocess.Popen(
            [sys.executable, '-B', str(tree / 'tools/sentinel.py'), 'serve', '--config', str(config),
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


if __name__ == '__main__':
    unittest.main(verbosity=2)
