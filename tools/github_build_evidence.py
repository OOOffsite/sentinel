"""Default-off, read-only projection of one explicitly bound GitHub Actions run.

No scheduler, CLI, persistence, credentials discovery, or receiver/UI integration.
Only collect() performs I/O; importing this module and disabled configurations do not.
"""

import hashlib
import http.client
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote

API_HOST = 'api.github.com'
API_VERSION = '2026-03-10'
SCHEMA_VERSION = '1.0.0'
STATUSES = {'queued', 'in_progress', 'completed', 'waiting', 'requested', 'pending'}
CONCLUSIONS = {'success', 'failure', 'neutral', 'cancelled', 'skipped', 'timed_out',
               'action_required', 'stale'}
OUTCOMES = CONCLUSIONS | {'pending', 'unknown'}
REASONS = {'disabled', 'complete', 'missing_jobs', 'ambiguous_jobs', 'truncated',
           'source_changed', 'source_invalid', 'source_unavailable', 'binding_mismatch',
           'access_denied', 'not_found', 'rate_limited', 'redirect_rejected',
           'response_too_large', 'timeout', 'unsupported_state', 'request_refused'}
ID = re.compile(r'^[1-9][0-9]{0,18}$')
SHA = re.compile(r'^[a-f0-9]{40}$')
SLUG = re.compile(r'^[a-z][a-z0-9-]{0,62}$')
OWNER = re.compile(r'^[A-Za-z0-9][A-Za-z0-9-]{0,38}$')
REPO = re.compile(r'^[A-Za-z0-9_.-]{1,100}$')
WORKFLOW = re.compile(r'^\.github/workflows/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}\.ya?ml$')
STAMP = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$')


class SourceError(Exception):
    """Only fixed classifications cross the collector boundary."""
    def __init__(self, reason, retry_after_seconds=None):
        self.reason = reason if isinstance(reason, str) and reason in REASONS else 'source_unavailable'
        self.retry_after_seconds = (retry_after_seconds if type(retry_after_seconds) is int
                                    and 1 <= retry_after_seconds <= 86400 else None)
        super().__init__(self.reason)


@dataclass(frozen=True)
class Limits:
    pages: int = 3
    jobs: int = 200
    response_bytes: int = 262144
    timeout: float = 5.0
    collection_seconds: float = 20.0

    def __post_init__(self):
        for value, maximum in ((self.pages, 10), (self.jobs, 1000),
                               (self.response_bytes, 1048576)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError('invalid GitHub collection limits')
        for value, maximum in ((self.timeout, 10), (self.collection_seconds, 60)):
            if type(value) not in (int, float) or not 0 < value <= maximum:
                raise ValueError('invalid GitHub collection limits')


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict
    body: bytes


class PublicHTTPS:
    """Fixed HTTPS host, GET only, no proxy/redirect or ambient credential lookup.

    A credential, when explicitly supplied, lives only in this object's memory.
    OS DNS resolution is not interruptible by the Python socket timeout.
    """
    def __init__(self, token=None):
        if token is not None and (not isinstance(token, str) or not 1 <= len(token) <= 4096
                                  or any(not 33 <= ord(c) <= 126 for c in token)):
            raise ValueError('invalid GitHub credential')
        self._token = token

    def get(self, path, *, timeout, max_bytes):
        deadline = time.monotonic() + timeout
        connection = http.client.HTTPSConnection(API_HOST, timeout=timeout)
        headers = {'Accept': 'application/vnd.github+json', 'Accept-Encoding': 'identity',
                   'X-GitHub-Api-Version': API_VERSION, 'User-Agent': 'sentinel-build-evidence/1'}
        if self._token is not None:
            headers['Authorization'] = 'Bearer ' + self._token
        try:
            connection.request('GET', path, headers=headers)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SourceError('timeout')
            sock = connection.sock
            if sock is not None:
                sock.settimeout(remaining)
            response = connection.getresponse()
            metadata = {k.lower(): v for k, v in response.getheaders()}
            # Error bodies may contain private metadata; never read or expose them.
            if response.status != 200:
                return Response(response.status, metadata, b'')
            length = metadata.get('content-length')
            if length is not None and (len(length) > 20 or not length.isdigit() or int(length) > max_bytes):
                raise SourceError('response_too_large')
            chunks = []; size = 0
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise SourceError('timeout')
                if sock is not None:
                    sock.settimeout(remaining)
                chunk = response.read1(min(65536, max_bytes + 1 - size))
                if not chunk:
                    break
                size += len(chunk)
                if size > max_bytes:
                    raise SourceError('response_too_large')
                chunks.append(chunk)
            return Response(200, metadata, b''.join(chunks))
        except TimeoutError:
            raise SourceError('timeout') from None
        except (OSError, http.client.HTTPException):
            raise SourceError('source_unavailable') from None
        finally:
            connection.close()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _text(value, pattern):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError()
    return value


def _config_id(value):
    _text(value, ID)
    if int(value) > 9223372036854775807:
        raise ValueError()
    return value


def validate_config(config=None):
    """Strict config, deliberately excludes credentials and arbitrary API URLs."""
    if config is None:
        return {'schema_version': SCHEMA_VERSION, 'enabled': False}
    try:
        if not isinstance(config, dict) or config.get('schema_version') != SCHEMA_VERSION:
            raise ValueError()
        if type(config.get('enabled')) is not bool:
            raise ValueError()
        fields = {'schema_version', 'enabled'}
        if config['enabled']:
            fields |= {'project_id', 'repository_id', 'owner', 'repository', 'commit_sha',
                       'workflow_id', 'workflow_path', 'event', 'run_id', 'required_jobs'}
        if set(config) != fields:
            raise ValueError()
        if config['enabled']:
            for key in ('repository_id', 'workflow_id', 'run_id'):
                _config_id(config[key])
            for key, pattern in (('project_id', SLUG), ('owner', OWNER), ('repository', REPO),
                                 ('commit_sha', SHA), ('workflow_path', WORKFLOW)):
                _text(config[key], pattern)
            if config['repository'] in {'.', '..'} or config['event'] not in {'push', 'workflow_dispatch'}:
                raise ValueError()
            names = config['required_jobs']
            if not isinstance(names, list) or not 1 <= len(names) <= 32:
                raise ValueError()
            for name in names:
                if not isinstance(name, str) or not 1 <= len(name) <= 128 or any(ord(c) < 32 or ord(c) == 127 for c in name):
                    raise ValueError()
            if len(set(names)) != len(names):
                raise ValueError()
        return json.loads(_canonical(config))
    except (ValueError, TypeError, KeyError):
        raise ValueError('invalid GitHub build configuration') from None


def _id(value):
    if type(value) is not int or not 1 <= value <= 9223372036854775807:
        raise SourceError('source_invalid')
    return str(value)


def _attempt(value):
    if type(value) is not int or not 1 <= value <= 1000000:
        raise SourceError('source_invalid')
    return value


def _stamp(value, nullable=False):
    if nullable and value is None:
        return None
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise SourceError('source_invalid')
    try:
        datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError:
        raise SourceError('source_invalid') from None
    return value


def _state(row):
    status = row.get('status'); conclusion = row.get('conclusion')
    if not isinstance(status, str) or status not in STATUSES:
        raise SourceError('unsupported_state')
    if conclusion is not None and (not isinstance(conclusion, str) or conclusion not in CONCLUSIONS):
        raise SourceError('unsupported_state')
    if (status == 'completed') != (conclusion is not None):
        raise SourceError('unsupported_state')
    return status, conclusion


def _run(raw, config):
    if not isinstance(raw, dict):
        raise SourceError('source_invalid')
    try:
        if (_id(raw['id']) != config['run_id'] or _id(raw['workflow_id']) != config['workflow_id']
                or _id(raw['repository']['id']) != config['repository_id']
                or _id(raw['head_repository']['id']) != config['repository_id']
                or raw['repository']['full_name'].lower() != (config['owner'] + '/' + config['repository']).lower()
                or raw['head_sha'] != config['commit_sha'] or raw['path'] != config['workflow_path']
                or raw['event'] != config['event']):
            raise SourceError('binding_mismatch')
        status, conclusion = _state(raw)
        created = _stamp(raw['created_at']); updated = _stamp(raw['updated_at'])
        if updated < created:
            raise SourceError('source_invalid')
        return {'id': config['run_id'], 'attempt': _attempt(raw['run_attempt']),
                'status': status, 'conclusion': conclusion,
                'created_at': created, 'updated_at': updated}
    except (KeyError, TypeError, AttributeError):
        raise SourceError('source_invalid') from None


def _job(raw, config, run):
    if not isinstance(raw, dict):
        raise SourceError('source_invalid')
    try:
        identity = _id(raw['id'])
        if (_id(raw['run_id']) != config['run_id'] or raw['head_sha'] != config['commit_sha']
                or _attempt(raw['run_attempt']) != run['attempt']):
            raise SourceError('binding_mismatch')
        name = raw['name']
        if not isinstance(name, str):
            raise SourceError('source_invalid')
        if name not in config['required_jobs']:
            return identity, None  # Do not retain unrelated names, runner metadata or steps.
        status, conclusion = _state(raw)
        started = _stamp(raw['started_at'], True)
        completed = _stamp(raw['completed_at'], True)
        if completed is not None and (started is None or completed < started):
            raise SourceError('source_invalid')
        if status == 'completed' and completed is None:
            raise SourceError('source_invalid')
        return identity, {'id': identity, 'name': name, 'status': status,
                          'conclusion': conclusion, 'started_at': started, 'completed_at': completed}
    except (KeyError, TypeError):
        raise SourceError('source_invalid') from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError()
        result[key] = value
    return result


def _read(transport, path, limits, deadline, monotonic, now_ns):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise SourceError('timeout')
    try:
        response = transport.get(path, timeout=min(limits.timeout, remaining), max_bytes=limits.response_bytes)
    except TimeoutError:
        raise SourceError('timeout') from None
    except (OSError, http.client.HTTPException):
        raise SourceError('source_unavailable') from None
    if monotonic() > deadline:
        raise SourceError('timeout')
    status = response.status
    headers = {k.lower(): v for k, v in response.headers.items()}
    if status == 429 or (status == 403 and (headers.get('x-ratelimit-remaining') == '0' or 'retry-after' in headers)):
        delay = headers.get('retry-after', '')
        reset = headers.get('x-ratelimit-reset', '')
        retry = None
        if len(delay) <= 6 and delay.isdigit():
            retry = max(1, min(86400, int(delay)))
        elif len(reset) <= 20 and reset.isdigit():
            retry = max(1, min(86400, int(reset) - now_ns() // 1000000000))
        raise SourceError('rate_limited', retry)
    if status == 401:
        raise SourceError('access_denied')
    if status == 403:
        raise SourceError('request_refused')
    if status == 404:
        raise SourceError('not_found')
    if 300 <= status < 400:
        raise SourceError('redirect_rejected')
    if status != 200:
        raise SourceError('source_unavailable')
    if len(response.body) > limits.response_bytes:
        raise SourceError('response_too_large')
    if (headers.get('content-type', '').split(';')[0].strip() not in {'application/json', 'application/vnd.github+json'}
            or headers.get('content-encoding', 'identity') != 'identity'):
        raise SourceError('source_invalid')
    try:
        return json.loads(response.body, object_pairs_hook=_pairs,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, RecursionError):
        raise SourceError('source_invalid') from None


def collect(config=None, *, transport=None, token=None, limits=None,
            now_ns=time.time_ns, monotonic=time.monotonic):
    """Collect one bound run's current attempt; return strict, bounded metadata.

    Inject a transport with get(path, timeout=..., max_bytes=...) -> Response for tests.
    No retries or scheduling: rate-limited callers must back off outside this module.
    """
    config = validate_config(config)
    limits = limits or Limits()
    start = now_ns()
    enabled = config['enabled']
    result = {'schema_version': SCHEMA_VERSION, 'provider': 'github-actions',
              'config_digest': hashlib.sha256(_canonical(config).encode()).hexdigest(),
              'state': 'unavailable' if enabled else 'disabled',
              'reason': 'source_unavailable' if enabled else 'disabled', 'outcome': 'unknown',
              'retry_after_seconds': None,
              'collection_start_ns': str(start), 'collection_end_ns': str(start),
              'binding': {k: v for k, v in config.items() if k not in {'schema_version', 'enabled'}} if enabled else None,
              'run': None, 'jobs': [], 'coverage': {'complete': False, 'truncated': False,
                  'jobs_seen': 0, 'pages': 0, 'missing': list(config.get('required_jobs', [])), 'ambiguous': []}}
    if not enabled:
        return result
    transport = transport if transport is not None else PublicHTTPS(token)
    deadline = monotonic() + limits.collection_seconds
    base = '/repos/' + quote(config['owner'], safe='') + '/' + quote(config['repository'], safe='')
    run_path = base + '/actions/runs/' + config['run_id']
    try:
        first = _run(_read(transport, run_path, limits, deadline, monotonic, now_ns), config)
        result['run'] = first
        seen = set(); jobs = []; total = None; truncated = False
        for page in range(1, limits.pages + 1):
            path = run_path + '/attempts/' + str(first['attempt']) + '/jobs?per_page=100&page=' + str(page)
            raw = _read(transport, path, limits, deadline, monotonic, now_ns)
            if (not isinstance(raw, dict) or type(raw.get('total_count')) is not int
                    or not 0 <= raw['total_count'] <= 1000000 or not isinstance(raw.get('jobs'), list)
                    or len(raw['jobs']) > 100):
                raise SourceError('source_invalid')
            if total is not None and total != raw['total_count']:
                raise SourceError('source_changed')
            total = raw['total_count']; result['coverage']['pages'] = page
            for row in raw['jobs']:
                if len(seen) >= limits.jobs:
                    truncated = True
                    break
                identity, job = _job(row, config, first)
                if identity in seen:
                    raise SourceError('source_changed')
                seen.add(identity)
                if job is not None:
                    jobs.append(job)
            if len(seen) > total or (not raw['jobs'] and len(seen) < total):
                raise SourceError('source_changed')
            if truncated or len(seen) == total:
                break
            if len(seen) >= limits.jobs:
                truncated = True
                break
            if len(raw['jobs']) != 100:
                raise SourceError('source_changed')
        truncated = truncated or len(seen) < total
        last = _run(_read(transport, run_path, limits, deadline, monotonic, now_ns), config)
        if first != last:
            raise SourceError('source_changed')
        jobs.sort(key=lambda job: (job['name'], int(job['id'])))
        counts = {name: sum(job['name'] == name for job in jobs) for name in config['required_jobs']}
        missing = [name for name, count in counts.items() if count == 0]
        ambiguous = [name for name, count in counts.items() if count > 1]
        result['jobs'] = jobs
        complete = not (truncated or missing or ambiguous)
        result['coverage'].update(complete=complete, truncated=truncated, jobs_seen=len(seen),
                                  missing=missing, ambiguous=ambiguous)
        result['state'] = 'available' if complete else 'partial'
        result['reason'] = ('truncated' if truncated else 'ambiguous_jobs' if ambiguous
                            else 'missing_jobs' if missing else 'complete')
        if complete:
            if first['status'] != 'completed' or any(job['status'] != 'completed' for job in jobs):
                result['outcome'] = 'pending'
            else:
                conclusions = {job['conclusion'] for job in jobs}
                result['outcome'] = next(c for c in ('failure', 'timed_out', 'cancelled', 'action_required',
                                                     'stale', 'skipped', 'neutral', 'success') if c in conclusions)
    except SourceError as error:
        result.update(state='unavailable', reason=error.reason, outcome='unknown', run=None, jobs=[])
        result['retry_after_seconds'] = error.retry_after_seconds
        result['coverage'].update(complete=False, truncated=False, jobs_seen=0, missing=list(config['required_jobs']), ambiguous=[])
    result['collection_end_ns'] = str(now_ns())
    return result
