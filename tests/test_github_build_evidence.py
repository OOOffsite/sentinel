"""Deterministic provider fixtures; never contact GitHub or execute a workflow."""
import copy
import json
import pathlib
import sys
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import github_build_evidence as g

SHA = 'f2174d45144b8754e01a9d433e953c4049f86d86'
CFG = {'schema_version': '1.0.0', 'enabled': True, 'project_id': 'sentinel',
       'owner': 'OOOffsite', 'repository': 'sentinel', 'repository_id': '1470733947',
       'commit_sha': SHA, 'workflow_id': '429491228', 'workflow_path': '.github/workflows/release.yml',
       'event': 'workflow_dispatch', 'run_id': '46377449359',
       'required_jobs': ['build', 'test-wheel (3.11)']}
RUN = {'id': 46377449359, 'repository': {'id': 1470733947, 'full_name': 'OOOffsite/sentinel'},
       'head_repository': {'id': 1470733947}, 'head_sha': SHA, 'workflow_id': 429491228,
       'path': '.github/workflows/release.yml', 'event': 'workflow_dispatch', 'run_attempt': 1,
       'status': 'completed', 'conclusion': 'success', 'created_at': '2026-11-30T07:55:21Z',
       'updated_at': '2026-11-30T07:56:16Z', 'actor': {'login': 'PRIVATE-ACTOR'}}


def job(identity=141708210950, name='build', conclusion='success', attempt=1):
    return {'id': identity, 'name': name, 'run_id': RUN['id'], 'run_attempt': attempt,
            'head_sha': SHA, 'status': 'completed', 'conclusion': conclusion,
            'started_at': '2026-11-30T07:55:26Z', 'completed_at': '2026-11-30T07:55:48Z',
            'runner_name': 'PRIVATE-RUNNER', 'steps': [{'name': 'PRIVATE-STEP'}],
            'check_run_url': 'https://untrusted.invalid/private-token'}


def response(value, status=200, headers=None):
    return g.Response(status, {'content-type': 'application/json', **(headers or {})},
                      json.dumps(value).encode())


class HTTP:
    def __init__(self, replies):
        self.replies = iter(replies); self.calls = []

    def get(self, path, **kwargs):
        self.calls.append((path, kwargs))
        result = next(self.replies)
        if isinstance(result, Exception):
            raise result
        return result


def fixture(jobs=None, run=None, last=None):
    run = copy.deepcopy(RUN if run is None else run)
    jobs = jobs if jobs is not None else [job(), job(141708377105, 'test-wheel (3.11)')]
    return HTTP([response(run), response({'total_count': len(jobs), 'jobs': jobs}),
                 response(run if last is None else last)])


class Tests(unittest.TestCase):
    def collect(self, transport, config=CFG, **kwargs):
        value = g.collect(config, transport=transport, now_ns=lambda: 1796025600000000000, **kwargs)
        schema = json.loads((ROOT / 'contracts/github-build-evidence.schema.json').read_text())
        Draft202012Validator(schema).validate(value)
        return value

    def test_default_off_does_not_construct_http(self):
        with patch.object(g, 'PublicHTTPS', side_effect=AssertionError('network activation')):
            result = self.collect(None, None)
            self.assertEqual((result['state'], result['reason'], result['binding']), ('disabled', 'disabled', None))

    def test_config_is_exact_and_never_accepts_secret_or_remote_url(self):
        schema = Draft202012Validator(json.loads((ROOT / 'contracts/github-build-config.schema.json').read_text()))
        schema.validate(CFG); schema.validate(g.validate_config())
        for change in ({'token': 'DO-NOT-EXPOSE'}, {'api_url': 'https://example.com'},
                       {'repository_id': 1470733947}, {'repository_id': '9999999999999999999'},
                       {'commit_sha': 'main'}, {'owner': '../other'}, {'workflow_path': '../ci.yml'},
                       {'event': 'pull_request'}, {'required_jobs': []}, {'required_jobs': ['build', 'build']},
                       {'required_jobs': ['line\nbreak']}, {'enabled': 1}):
            with self.subTest(change=tuple(change)):
                with self.assertRaisesRegex(ValueError, '^invalid GitHub build configuration$'):
                    g.validate_config({**CFG, **change})
        with self.assertRaises(ValueError):
            g.validate_config({**CFG, 'enabled': False})
        result = g.validate_config(CFG); result['required_jobs'].append('other')
        self.assertEqual(len(CFG['required_jobs']), 2)

    def test_success_is_scoped_to_selected_jobs_and_metadata_is_allowlisted(self):
        http = fixture(jobs=[job(), job(2, 'test-wheel (3.11)'), job(3, 'PRIVATE-OTHER', 'failure')],
                       run={**RUN, 'conclusion': 'failure'})
        value = self.collect(http)
        self.assertEqual((value['state'], value['outcome']), ('available', 'success'))
        self.assertEqual(value['run']['conclusion'], 'failure')
        self.assertTrue(value['coverage']['complete']); self.assertEqual(value['coverage']['jobs_seen'], 3)
        self.assertEqual(len(value['jobs']), 2)
        self.assertNotIn('PRIVATE', json.dumps(value)); self.assertNotIn('untrusted', json.dumps(value))
        self.assertEqual(http.calls[0][0], '/repos/OOOffsite/sentinel/actions/runs/46377449359')
        self.assertIn('/attempts/1/jobs?per_page=100&page=1', http.calls[1][0])
        self.assertEqual(http.calls[0][0], http.calls[2][0])

    def test_repository_commit_workflow_run_and_event_binding(self):
        changes = [{'id': 9}, {'workflow_id': 9}, {'head_sha': '0' * 40}, {'path': '.github/workflows/other.yml'},
                   {'event': 'push'}, {'repository': {'id': 9, 'full_name': 'OOOffsite/sentinel'}},
                   {'repository': {'id': RUN['repository']['id'], 'full_name': 'another/sentinel'}},
                   {'head_repository': {'id': 9}}]
        for change in changes:
            with self.subTest(change=change):
                value = self.collect(HTTP([response({**RUN, **change})]))
                self.assertEqual((value['state'], value['reason']), ('unavailable', 'binding_mismatch'))
                self.assertIsNone(value['run']); self.assertEqual(value['jobs'], [])

    def test_job_binding_and_attempt_change_do_not_mix_evidence(self):
        for change in ({'run_id': 9}, {'head_sha': '0' * 40}, {'run_attempt': 2}):
            with self.subTest(change=change):
                value = self.collect(fixture(jobs=[{**job(), **change}]))
                self.assertEqual(value['reason'], 'binding_mismatch'); self.assertEqual(value['jobs'], [])
        for change in ({'run_attempt': 2}, {'updated_at': '2026-11-30T08:00:00Z'},
                       {'status': 'in_progress', 'conclusion': None}):
            value = self.collect(fixture(last={**RUN, **change}))
            self.assertEqual(value['reason'], 'source_changed'); self.assertIsNone(value['run'])

    def test_missing_ambiguous_and_empty_required_coverage_cannot_be_green(self):
        for rows, reason in (([], 'missing_jobs'), ([job()], 'missing_jobs'),
                             ([job(), job(2), job(3, 'test-wheel (3.11)')], 'ambiguous_jobs')):
            value = self.collect(fixture(jobs=rows))
            self.assertEqual((value['state'], value['reason'], value['outcome']), ('partial', reason, 'unknown'))
            self.assertFalse(value['coverage']['complete'])

    def test_all_terminal_conclusions_remain_distinct(self):
        for conclusion in sorted(g.CONCLUSIONS):
            with self.subTest(conclusion=conclusion):
                value = self.collect(fixture(jobs=[job(conclusion=conclusion), job(2, 'test-wheel (3.11)')]))
                self.assertEqual(value['outcome'], conclusion)
        value = self.collect(fixture(run={**RUN, 'status': 'in_progress', 'conclusion': None}))
        self.assertEqual(value['outcome'], 'pending')

    def test_unknown_or_inconsistent_states_fail_closed(self):
        for change in ({'conclusion': 'PRIVATE-NEW-STATE'}, {'status': 'completed', 'conclusion': None},
                       {'status': 'in_progress', 'conclusion': 'success'}, {'status': []}):
            with self.subTest(change=change):
                value = self.collect(fixture(run={**RUN, **change}))
                self.assertEqual(value['reason'], 'unsupported_state')
                self.assertNotIn('PRIVATE', json.dumps(value))
        value = self.collect(fixture(jobs=[{**job(), 'conclusion': 'new-conclusion'}]))
        self.assertEqual(value['reason'], 'unsupported_state')

    def test_paginated_attempt_jobs_are_complete_and_bounded(self):
        first = [job(i + 1, 'unselected') for i in range(99)] + [job(100)]
        second = [job(101, 'test-wheel (3.11)')]
        http = HTTP([response(RUN), response({'total_count': 101, 'jobs': first}),
                     response({'total_count': 101, 'jobs': second}), response(RUN)])
        value = self.collect(http)
        self.assertEqual((value['outcome'], value['coverage']['pages'], value['coverage']['jobs_seen']), ('success', 2, 101))
        self.assertTrue(http.calls[2][0].endswith('page=2'))
        for limits in (g.Limits(pages=1), g.Limits(jobs=100)):
            http = HTTP([response(RUN), response({'total_count': 101, 'jobs': first}), response(RUN)])
            value = self.collect(http, limits=limits)
            self.assertEqual((value['reason'], value['outcome']), ('truncated', 'unknown'))
            self.assertTrue(value['coverage']['truncated']); self.assertEqual(len(http.calls), 3)

    def test_duplicate_page_rows_and_changed_total_are_not_complete(self):
        first = [job(i + 1, 'unselected') for i in range(100)]
        for second in ({'total_count': 101, 'jobs': [first[0]]},
                       {'total_count': 102, 'jobs': [job(101)]},
                       {'total_count': 101, 'jobs': []}):
            http = HTTP([response(RUN), response({'total_count': 101, 'jobs': first}), response(second)])
            self.assertEqual(self.collect(http)['reason'], 'source_changed')

    def test_refusal_rate_limit_and_network_error_are_unknown_and_private(self):
        for status, headers, reason in ((401, {}, 'access_denied'), (403, {}, 'request_refused'),
                (403, {'x-ratelimit-remaining': '0', 'retry-after': '120'}, 'rate_limited'),
                (429, {'retry-after': '999999'}, 'rate_limited'), (404, {}, 'not_found'),
                (302, {'location': 'https://other.invalid/SECRET'}, 'redirect_rejected'),
                (503, {}, 'source_unavailable')):
            with self.subTest(status=status, headers=headers):
                value = self.collect(HTTP([response({'error': 'SECRET'}, status, headers)]))
                self.assertEqual((value['state'], value['reason'], value['outcome']), ('unavailable', reason, 'unknown'))
                self.assertNotIn('SECRET', json.dumps(value))
                if headers.get('retry-after') == '120':self.assertEqual(value['retry_after_seconds'], 120)
                if headers.get('retry-after') == '999999':self.assertEqual(value['retry_after_seconds'], 86400)
        value = self.collect(HTTP([response({}, 403, {'x-ratelimit-remaining': '0', 'x-ratelimit-reset': '1796025660'})]))
        self.assertEqual(value['retry_after_seconds'], 60)
        for error, reason in ((TimeoutError('SECRET'), 'timeout'), (OSError('SECRET'), 'source_unavailable')):
            self.assertEqual(self.collect(HTTP([error]))['reason'], reason)

    def test_invalid_response_body_size_types_and_json(self):
        responses = [g.Response(200, {'content-type': 'application/json'}, b'{"id":1,"id":2}'),
                     g.Response(200, {'content-type': 'application/json'}, b'{"id":NaN}'),
                     g.Response(200, {'content-type': 'text/html'}, b'<html>SECRET</html>'),
                     response(RUN, headers={'content-encoding': 'gzip'}), response([]),
                     response({**RUN, 'id': True}), response({**RUN, 'created_at': 'not-a-date'})]
        for raw in responses:
            self.assertEqual(self.collect(HTTP([raw]))['reason'], 'source_invalid')
        value = self.collect(HTTP([response(RUN)]), limits=g.Limits(response_bytes=10))
        self.assertEqual(value['reason'], 'response_too_large')

    def test_collection_deadline_includes_injected_transport(self):
        clock = iter([0, 0, 21])
        value = self.collect(HTTP([response(RUN)]), monotonic=lambda: next(clock))
        self.assertEqual(value['reason'], 'timeout')

    def test_stdlib_transport_bounds_streamed_bodies_and_closes_connections(self):
        class Socket:
            def settimeout(self, timeout):pass
        class Reply:
            status = 200
            def __init__(self):self.chunks = iter([b'123456', b'789012', b''])
            def getheaders(self):return [('Content-Type', 'application/json')]
            def read1(self, size):return next(self.chunks)
        class Connection:
            def __init__(self, host, timeout):self.sock = Socket(); self.closed = False; instances.append(self)
            def request(self, *args, **kwargs):pass
            def getresponse(self):return Reply()
            def close(self):self.closed = True
        instances = []
        with patch.object(g.http.client, 'HTTPSConnection', Connection):
            value = self.collect(g.PublicHTTPS(), limits=g.Limits(response_bytes=10))
        self.assertEqual(value['reason'], 'response_too_large')
        self.assertTrue(instances[0].closed)
        with patch.object(Reply, 'getheaders', return_value=[('Content-Length', '9' * 5000)]), \
             patch.object(g.http.client, 'HTTPSConnection', Connection):
            value = self.collect(g.PublicHTTPS())
        self.assertEqual(value['reason'], 'response_too_large')
        self.assertTrue(instances[-1].closed)

    def test_schema_contracts_and_limit_validation(self):
        for path in (ROOT / 'contracts').glob('github-build*.json'):
            Draft202012Validator.check_schema(json.loads(path.read_text()))
        for change in ({'pages': 0}, {'pages': True}, {'jobs': 1001}, {'response_bytes': 1048577},
                       {'timeout': float('nan')}, {'collection_seconds': 61}):
            with self.assertRaises(ValueError):g.Limits(**change)

    def test_stdlib_transport_is_get_only_no_redirect_no_ambient_credentials(self):
        class Socket:
            def settimeout(self, timeout):self.timeout = timeout
        class Reply:
            status = 302
            def getheaders(self):return [('Location', 'https://other.invalid/SECRET')]
            def read1(self, size):raise AssertionError('error body read')
        class Connection:
            def __init__(self, host, timeout):self.host = host; self.sock = Socket(); self.closed = False; instances.append(self)
            def request(self, method, path, headers):self.requested = (method, path, headers)
            def getresponse(self):return Reply()
            def close(self):self.closed = True
        instances = []
        with patch.object(g.http.client, 'HTTPSConnection', Connection):
            value = self.collect(g.PublicHTTPS('fixture-secret'))
        self.assertEqual(value['reason'], 'redirect_rejected'); self.assertEqual(len(instances), 1)
        conn = instances[0]
        self.assertEqual(conn.host, 'api.github.com'); self.assertEqual(conn.requested[0], 'GET')
        self.assertEqual(conn.requested[2]['Authorization'], 'Bearer fixture-secret')
        self.assertEqual(conn.requested[2]['X-GitHub-Api-Version'], g.API_VERSION)
        self.assertTrue(conn.closed); self.assertNotIn('fixture-secret', json.dumps(value))
        for value in ('line\r\nbreak', 'with space', ''):
            with self.assertRaisesRegex(ValueError, '^invalid GitHub credential$'):g.PublicHTTPS(value)


if __name__ == '__main__':
    unittest.main()
