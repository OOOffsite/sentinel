"""Shared source-to-API isolation using synthetic collectors and loopback fixtures."""
from contextlib import contextmanager
import copy
import http.client
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
import evidence_sources
import hook_capture
import mcp_adapter
import namespaces
import test_desktop_evidence as desktop
import test_github_build_evidence as github
import test_native_evidence as native
from test_namespaces import registry, metric_payload, fetch, post


def source_registry(folder):
    value = registry()
    value['version'] = '1.1.0'
    for entry in value['namespaces']:
        namespace, project = entry['id'], entry['config']['project_id']
        document = desktop.envelope(desktop.observation(str((int(time.time()) - 1) * 10**9)))
        document['project_id'] = project
        source = folder / (namespace + '-desktop.json')
        source.write_text(json.dumps(document))
        directory = folder / (namespace + '-hooks')
        directory.mkdir(mode=0o700)
        (directory / 'setup.json').write_text(json.dumps({
            'schema_version': '1.0.0', 'project_id': project, 'namespace': namespace,
            'harness': 'claude-code', 'hook_token': 'a' * 32}))
        entry['hook_directory'] = str(directory)
        entry['evidence_config'] = {'schema_version': '1.0.0', 'project_id': project, 'sources': {
            'github': {'interval_seconds': 180, 'ttl_seconds': 180, 'config': {**github.CFG, 'project_id': project}},
            'desktop': {'interval_seconds': 5, 'ttl_seconds': 90, 'config': {
                'project_id': project, 'host_id': 'local', 'epoch_id': 'fixture-epoch',
                'policy_sha256': 'a' * 64, 'thread_ids': [desktop.PARENT, desktop.SUCCESSOR],
                'snapshot_path': str(source)}}}}
    return value


@contextmanager
def running(registry, *, collect=False, **options):
    server = namespaces.make_server(registry, 0, **options)
    if collect:
        def factory(store):
            cfg = store.config['sources']['github']['config']
            return evidence_sources.Coordinator(store, collectors={
                'github': lambda: github.g.collect(cfg, transport=github.fixture(), now_ns=time.time_ns)})
        registry.start(factory)
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.stop_event.set()
        server.shutdown()
        server.server_close()
        registry.close()
        thread.join(2)


class Stream:
    def __init__(self, base, path):
        self.connection = http.client.HTTPConnection('127.0.0.1', int(base.rsplit(':', 1)[1]), timeout=3)
        self.connection.request('GET', path)
        self.response = self.connection.getresponse()

    def event(self):
        fields = {}
        while True:
            line = self.response.readline()
            if not line:
                return None
            if line == b'\n':
                if fields:
                    return fields
                continue
            key, _, value = line.decode().rstrip('\n').partition(': ')
            if key == 'data':
                value = json.loads(value)
            fields[key] = value

    def snapshot(self):
        for _ in range(30):
            event = self.event()
            if event is None or event.get('event') == 'snapshot':
                return event
        raise AssertionError('no snapshot after bounded pings')

    def close(self):
        self.response.close()
        self.connection.close()


class SharedSources(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def project(self, configured=True):
        return namespaces.Registry(self.folder / 'state', source_registry(self.folder) if configured else registry())

    def read(self, base, namespace, resource, version='v3'):
        code, _, raw = fetch(f'{base}/api/{version}/namespaces/{namespace}/{resource}')
        return code, json.loads(raw)

    def stream(self, base, namespace, version='v2'):
        stream = Stream(base, f'/api/{version}/namespaces/{namespace}/events')
        self.addCleanup(stream.close)
        return stream

    def test_legacy_registry_stays_closed_and_source_bindings_validate_before_writes(self):
        value = source_registry(self.folder)
        legacy = copy.deepcopy(value)
        legacy['version'] = '1.0.0'
        with self.assertRaises(ValueError): namespaces.validate_registry(legacy)
        value['namespaces'][1]['evidence_config']['project_id'] = 'project-alpha'
        with self.assertRaises(ValueError): namespaces.Registry(self.folder / 'never', value)
        self.assertFalse((self.folder / 'never').exists())
        value = registry(); value['version'] = '1.1.0'
        value['namespaces'][0]['hook_directory'] = '/var/../private/source'
        with self.assertRaises(ValueError): namespaces.validate_registry(value)

    def test_wrong_hook_binding_fails_before_any_store_opens(self):
        value = source_registry(self.folder)
        value['namespaces'][1]['hook_directory'] = value['namespaces'][0]['hook_directory']
        with self.assertRaisesRegex(ValueError, 'project-bound hook'):
            namespaces.Registry(self.folder / 'never', value)
        self.assertFalse((self.folder / 'never').exists())

    def test_real_source_coordinators_feed_independent_journals_and_mcp(self):
        project = self.project()
        with running(project, collect=True) as base:
            for namespace in ('alpha', 'beta'):
                until = time.monotonic() + 3
                while True:
                    status, body = self.read(base, namespace, 'evidence')
                    self.assertEqual(status, 200)
                    if all(body['sources'][key]['state'] != 'waiting' for key in ('github', 'desktop')):
                        break
                    self.assertLess(time.monotonic(), until)
                    time.sleep(.02)
                mcp_adapter.validate_payload('evidence-v3.schema.json', body)
                self.assertEqual(body['project_id'], 'project-' + namespace)
                self.assertEqual(body['sources']['github']['payload']['binding']['project_id'], body['project_id'])
                self.assertEqual(body['sources']['desktop']['payload']['project_id'], body['project_id'])
                self.assertEqual(body['sources']['github']['payload']['outcome'], 'success')
                self.assertEqual(body['sources']['desktop']['payload']['state'], 'observed')
                self.assertEqual(project.store(namespace).counters()['observation_cursor'], 0)
                receiver = mcp_adapter.Receiver.from_url(base, body['project_id'], namespace, mode='shared')
                result = mcp_adapter.read_tool(receiver, 'sentinel_evidence', {})
                self.assertEqual(result['data']['project_id'], body['project_id'])
                for tool in ('sentinel_intake', 'sentinel_hooks'):
                    mcp_adapter.read_tool(receiver, tool, {})
            public = json.dumps(json.loads(fetch(base + '/api/v1/namespaces')[2]))
            self.assertNotIn('snapshot_path', public)
            self.assertNotIn('hook_directory', public)
            self.assertNotIn(str(self.folder), public)
            self.assertEqual(len(project.coordinators), 2)
            project.start(lambda _: self.fail('coordinator duplicated'))
        self.assertEqual(project.coordinators, {})

    def test_hooks_are_bound_current_reads_not_native_identity_or_replay(self):
        project = self.project()
        hook_capture.capture(project.hook_directories['alpha'], {'hook_event_name': 'Stop', 'session_id': 'secret-session'})
        with running(project) as base:
            code, body = self.read(base, 'alpha', 'hooks?limit=1')
            self.assertEqual((code, len(body['events'])), (200, 1))
            mcp_adapter.validate_payload('hook-evidence.schema.json', body)
            self.assertEqual(body['claims']['agent_liveness'], 'unverified')
            self.assertEqual(self.read(base, 'beta', 'hooks')[1]['events'], [])
            self.assertEqual(self.read(base, 'alpha', 'snapshot', 'v2')[1]['observation']['seats'], [])
            for query in ('limit=0', 'limit=251', 'limit=1&limit=2', 'namespace=beta', 'limit=01'):
                self.assertEqual(self.read(base, 'alpha', 'hooks?' + query)[0], 400)
            target = project.hook_directories['alpha'] / 'setup.json'
            cfg = json.loads(target.read_text()); cfg['namespace'] = 'beta'; target.write_text(json.dumps(cfg))
            code, body = self.read(base, 'alpha', 'hooks')
            self.assertEqual((code, body['reason'], body['events']), (503, 'binding_changed', []))

    def test_per_namespace_intake_counts_and_unconfigured_reads(self):
        project = self.project(False)
        with running(project) as base:
            self.assertEqual(post(base + '/namespaces/alpha/v1/metrics', metric_payload('alpha'))[0], 200)
            self.assertEqual(post(base + '/namespaces/alpha/v1/metrics', metric_payload('beta'))[0], 400)
            alpha = self.read(base, 'alpha', 'intake', 'v2')[1]
            beta = self.read(base, 'beta', 'intake', 'v2')[1]
            mcp_adapter.validate_payload('intake.schema.json', alpha)
            self.assertEqual({row['code'] for row in alpha['outcomes']}, {'records_received', 'source_mismatch'})
            self.assertEqual(beta['outcomes'], [])
            for resource in ('evidence', 'events', 'hooks'):
                self.assertEqual(self.read(base, 'alpha', resource)[0], 404)
            self.assertEqual(self.read(base, 'alpha', 'intake?namespace=beta', 'v2')[0], 400)

    def test_sustained_stream_changes_only_for_its_namespace_and_releases_capacity(self):
        project = self.project(False)
        with running(project, max_streams=2, namespace_streams=1, ping_seconds=.05, stream_seconds=3) as base:
            stream = self.stream(base, 'alpha')
            self.assertEqual(stream.response.status, 200)
            self.assertEqual(stream.snapshot()['data']['namespace'], 'alpha')
            refused = self.stream(base, 'alpha')
            self.assertEqual(refused.response.status, 503)
            beta = self.stream(base, 'beta')
            self.assertEqual(beta.response.status, 200)
            beta.snapshot()
            self.assertEqual(self.read(base, 'alpha', 'status', 'v1')[0], 200)
            post(base + '/namespaces/beta/v1/metrics', metric_payload('beta'))
            self.assertEqual(stream.event()['event'], 'ping')
            post(base + '/namespaces/alpha/v1/metrics', metric_payload('alpha'))
            notice = stream.snapshot()['data']
            self.assertEqual((notice['namespace'], notice['observation_cursor']), ('alpha', 1))
            self.assertNotIn('evidence_revision', notice)
            stream.close()
            until = time.monotonic() + 2
            while True:
                replacement = self.stream(base, 'alpha')
                if replacement.response.status == 200:
                    self.assertEqual(replacement.snapshot()['data']['observation_cursor'], 1)
                    break
                replacement.close()
                self.assertLess(time.monotonic(), until)
                time.sleep(.02)

    def test_v3_revisions_invalidate_without_changing_observation_cursor(self):
        project = self.project()
        with running(project, ping_seconds=.05, stream_seconds=3) as base:
            stream = self.stream(base, 'alpha', 'v3')
            first = stream.snapshot()['data']
            store = project.store('alpha').evidence
            cfg = store.config['sources']['github']['config']
            store.record('github', store.selections['github'], github.g.collect(cfg, transport=github.fixture(), now_ns=time.time_ns))
            second = stream.snapshot()['data']
            self.assertEqual(second['schema_version'], '3.0.0')
            self.assertGreater(second['evidence_revision'], first['evidence_revision'])
            self.assertEqual(second['observation_cursor'], first['observation_cursor'])
            self.assertEqual(second['namespace'], 'alpha')
            self.assertEqual(project.store('beta').evidence.snapshot()['sources']['github']['state'], 'waiting')

    def test_slow_header_connections_have_bounded_threads_and_timeout(self):
        project = self.project(False)
        accepted=threading.Event()
        original=namespaces.NamespaceHTTPServer.process_request_thread
        def started(server,*args):
            accepted.set()
            return original(server,*args)
        with patch.object(namespaces,'REQUEST_TIMEOUT',1), patch.object(namespaces.NamespaceHTTPServer,'process_request_thread',started), running(project,max_requests=1) as base:
            address = ('127.0.0.1', int(base.rsplit(':', 1)[1]))
            with socket.create_connection(address, timeout=3) as slow:
                slow.sendall(b'GET /api/v1/namespaces HTTP/1.0\r\n')
                self.assertTrue(accepted.wait(2))
                self.assertEqual(fetch(base + '/api/v1/namespaces')[0], 503)
                self.assertEqual(slow.recv(1), b'')
                self.assertEqual(fetch(base + '/api/v1/namespaces')[0], 200)

    def test_native_evidence_ingests_only_into_its_explicit_namespace(self):
        project = self.project(False)
        with running(project) as base:
            value = native.payload(time.time_ns() - 1000000)
            self.assertEqual(post(base + '/namespaces/alpha/v1/logs', native.envelope(value, namespace='alpha'))[0], 200)
            alpha = self.read(base, 'alpha', 'snapshot', 'v2')[1]
            beta = self.read(base, 'beta', 'snapshot', 'v2')[1]
            self.assertEqual(alpha['native']['payload'], value)
            self.assertIsNone(beta['native']['payload'])
            self.assertEqual(alpha['observation']['cursor'], 0)
            self.assertIsNone(self.read(base, 'alpha', 'snapshot?at=0', 'v2')[1]['native']['payload'])

    def test_duplicate_keys_do_not_commit(self):
        project = self.project(False)
        with running(project) as base:
            address = ('127.0.0.1', int(base.rsplit(':', 1)[1]))
            payload = b'{"resourceMetrics":[],"resourceMetrics":[]}'
            conn = http.client.HTTPConnection(*address, timeout=2)
            conn.request('POST', '/namespaces/alpha/v1/metrics', body=payload, headers={'Content-Type': 'application/json'})
            response = conn.getresponse()
            self.assertEqual(response.status, 400)
            self.assertEqual(json.loads(response.read())['code'], 'malformed_json')
            conn.close()
            self.assertEqual(project.store('alpha').status()['record_count'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
