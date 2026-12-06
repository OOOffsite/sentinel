"""Explicit local evidence sources, isolated revisions, and one serial coordinator.

Only the trusted coordinator records samples. No network or file collection occurs
in snapshot/counter reads. Credentials, source paths and raw exceptions are not journaled.
"""
import hashlib
import json
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager

try:
    from . import github_build_evidence as github
    from . import desktop_evidence as desktop
    from . import config_epochs
except ImportError:
    import github_build_evidence as github
    import desktop_evidence as desktop
    import config_epochs

SOURCES = ('github', 'desktop')
MAX_SAMPLE_BYTES = 384 * 1024
MAX_REVISION = 9007199254740991
DOMAIN_STATES = {'disabled','waiting','current','partial','stale','unknown','unavailable'}
DOMAIN_REASONS = {'not_configured','awaiting_sample','stale','partial_coverage','future_clock','clock_regression','source_invalid','source_unavailable'}
DEC = re.compile(r'^(0|[1-9][0-9]{0,19})$')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def nano(value):
    if not isinstance(value, str) or not DEC.fullmatch(value) or int(value) > 18446744073709551615:
        raise ValueError('invalid evidence clock')
    return int(value)


def _keys(value, fields):
    if not isinstance(value,dict) or set(value)!=set(fields.split()):raise ValueError('invalid source projection')


def _count(value, maximum, minimum=0):
    if type(value) is not int or not minimum<=value<=maximum:raise ValueError('invalid source projection')


def _github_projection(p, cfg):
    _keys(p,'schema_version provider config_digest state reason outcome retry_after_seconds collection_start_ns collection_end_ns binding run jobs coverage')
    if p['state'] not in {'available','partial','unavailable'} or p['reason'] not in github.REASONS or p['outcome'] not in github.OUTCOMES:raise ValueError('invalid source projection')
    if p['retry_after_seconds'] is not None:_count(p['retry_after_seconds'],86400,1)
    nano(p['collection_start_ns']);nano(p['collection_end_ns'])
    run=p['run']
    if run is not None:
        _keys(run,'id attempt status conclusion created_at updated_at');github._config_id(run['id']);github._attempt(run['attempt']);github._state(run)
        github._stamp(run['created_at']);github._stamp(run['updated_at'])
        if run['id']!=cfg['run_id']:raise ValueError('invalid source projection')
    if not isinstance(p['jobs'],list) or len(p['jobs'])>1000:raise ValueError('invalid source projection')
    ids=set();counts={name:0 for name in cfg['required_jobs']}
    for job in p['jobs']:
        _keys(job,'id name status conclusion started_at completed_at');github._config_id(job['id']);github._state(job)
        github._stamp(job['started_at'],True);github._stamp(job['completed_at'],True)
        if job['id'] in ids or job['name'] not in counts:raise ValueError('invalid source projection')
        ids.add(job['id']);counts[job['name']]+=1
    coverage=p['coverage'];_keys(coverage,'complete truncated jobs_seen pages missing ambiguous')
    _count(coverage['jobs_seen'],1000);_count(coverage['pages'],10)
    if type(coverage['complete']) is not bool or type(coverage['truncated']) is not bool:raise ValueError('invalid source projection')
    missing=[name for name,n in counts.items() if n==0];ambiguous=[name for name,n in counts.items() if n>1]
    if coverage['missing']!=missing or coverage['ambiguous']!=ambiguous or coverage['jobs_seen']<len(ids):raise ValueError('invalid source projection')
    complete=not(missing or ambiguous or coverage['truncated'])
    if coverage['complete']!=complete or (p['state']=='available')!=complete:raise ValueError('invalid source projection')
    if complete:
        if run is None:raise ValueError('invalid source projection')
        expected='pending' if run['status']!='completed' or any(j['status']!='completed' for j in p['jobs']) else next(x for x in ('failure','timed_out','cancelled','action_required','stale','skipped','neutral','success') if any(j['conclusion']==x for j in p['jobs']))
        if p['outcome']!=expected:raise ValueError('invalid source projection')
    elif p['outcome']!='unknown':raise ValueError('invalid source projection')


def _desktop_projection(p, cfg, ttl):
    _keys(p,'schema project_id host_id epoch_id policy_sha256 adapter_read_ns state reason source_sha256 threads coverage source ttl_seconds claims')
    if (p['source']!='codex.wait_threads' or p['ttl_seconds']!=ttl or p['claims']!=desktop.CLAIMS
            or p['state'] not in {'waiting','observed','stale','unknown','unavailable'}
            or p['reason'] not in {None,'source_unavailable','source_size_or_type','source_changed_during_read','source_directory_changed','invalid_source_contract','duplicate_json_key','source_binding_changed','source_integrity_failure','duplicate_thread'}):raise ValueError('invalid source projection')
    nano(p['adapter_read_ns'])
    if p['source_sha256'] is not None and (not isinstance(p['source_sha256'],str) or not desktop.HASH.fullmatch(p['source_sha256'])):raise ValueError('invalid source projection')
    if not isinstance(p['threads'],list) or len(p['threads'])>2:raise ValueError('invalid source projection')
    ids=set()
    for row in p['threads']:
        _keys(row,'thread_id turn_id reported_turn_status turn_started_at turn_completed_at collector_observed_ns timestamp_precision collector_age_ns freshness')
        if row['thread_id'] not in cfg['thread_ids'] or row['thread_id'] in ids:raise ValueError('invalid source projection')
        ids.add(row['thread_id'])
        if not isinstance(row['turn_id'],str) or not desktop.UUID.fullmatch(row['turn_id']):raise ValueError('invalid source projection')
        if row['reported_turn_status'] not in desktop.TURN_STATES or row['freshness'] not in {'fresh','stale','unknown','future'} or row['timestamp_precision'] not in {'unknown','one_second','nanosecond'}:raise ValueError('invalid source projection')
        desktop._number(row['turn_started_at']);desktop._number(row['turn_completed_at'])
        for key in ('collector_observed_ns','collector_age_ns'):
            if row[key] is not None:desktop._ns(row[key])
        if (row['collector_observed_ns'] is None)!=(row['timestamp_precision']=='unknown'):raise ValueError('invalid source projection')
    coverage=p['coverage'];_keys(coverage,'basis configured observed history_completeness')
    if coverage!={'basis':'explicit_parent_successor_binding','configured':len(cfg['thread_ids']),'observed':len(ids),'history_completeness':'unknown'}:raise ValueError('invalid source projection')
    _count(coverage['configured'],2,1);_count(coverage['observed'],2)


def validate_config(value, project_id):
    """Separate opt-in contract; no source paths or credentials enter API selection rows."""
    if value is None:
        return None
    try:
        if (not isinstance(value, dict) or set(value) != {'schema_version', 'project_id', 'sources'}
                or value['schema_version'] != '1.0.0' or value['project_id'] != project_id
                or not github.SLUG.fullmatch(project_id) or not isinstance(value['sources'], dict)
                or not set(value['sources']) <= set(SOURCES)):
            raise ValueError()
        for source, entry in value['sources'].items():
            if not isinstance(entry, dict) or set(entry) != {'interval_seconds', 'ttl_seconds', 'config'}:
                raise ValueError()
            interval = entry['interval_seconds']; ttl = entry['ttl_seconds']; cfg = entry['config']
            if type(interval) is not int or type(ttl) is not int:
                raise ValueError()
            if source == 'github':
                github.validate_config(cfg)
                if not cfg['enabled'] or cfg['project_id'] != project_id or not 180 <= interval <= ttl <= 86400:
                    raise ValueError()
            else:
                fields = {'project_id', 'host_id', 'epoch_id', 'policy_sha256', 'thread_ids', 'snapshot_path'}
                if not isinstance(cfg, dict) or set(cfg) != fields or cfg['project_id'] != project_id:
                    raise ValueError()
                if not isinstance(cfg['thread_ids'], list) or not 5 <= interval <= ttl <= 600:
                    raise ValueError()
                desktop.Binding(project_id, cfg['host_id'], cfg['epoch_id'], cfg['policy_sha256'], tuple(cfg['thread_ids']), ttl)
                path = cfg['snapshot_path']
                if (not isinstance(path, str) or not path.startswith('/') or len(path) > 4096
                        or '..' in path.split('/') or '\x00' in path):
                    raise ValueError()
        return json.loads(canonical(value))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError('invalid project-bound evidence configuration') from None


class EvidenceStore:
    def __init__(self, path, config, project_id, *, now_ns=time.time_ns, config_generation=None):
        self.path = path
        self.config = validate_config(config, project_id)
        self.project_id = project_id
        self.now_ns = now_ns
        self.enabled = bool(self.config and self.config['sources'])
        self.selections = {}
        self.config_generation = config_generation
        if self.config is None:
            return
        with self.db(write=True) as c:
            c.execute('CREATE TABLE IF NOT EXISTS evidence_meta (id INTEGER PRIMARY KEY CHECK(id=1),version INTEGER NOT NULL,project_id TEXT NOT NULL)')
            meta = c.execute('SELECT version,project_id FROM evidence_meta WHERE id=1').fetchone()
            if meta and meta != (1, project_id):
                raise ValueError('evidence journal project or version mismatch')
            c.execute('INSERT OR IGNORE INTO evidence_meta VALUES(1,1,?)', (project_id,))
            c.execute('''CREATE TABLE IF NOT EXISTS evidence_revisions (
                revision INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL,
                epoch TEXT NOT NULL,kind TEXT NOT NULL,received_ns TEXT NOT NULL,
                observed_ns TEXT,admission TEXT,error TEXT,payload TEXT)''')
            c.execute('CREATE INDEX IF NOT EXISTS evidence_revision_source ON evidence_revisions(source,kind,revision)')
            c.execute('CREATE INDEX IF NOT EXISTS evidence_revision_epoch ON evidence_revisions(epoch,kind,revision)')
            c.execute('''CREATE TABLE IF NOT EXISTS evidence_rejected_captures (
                epoch TEXT NOT NULL,thread_id TEXT NOT NULL,captured_ns TEXT NOT NULL,
                PRIMARY KEY(epoch,thread_id,captured_ns)) WITHOUT ROWID''')
            c.execute('''CREATE TABLE IF NOT EXISTS evidence_bindings (
                epoch TEXT PRIMARY KEY,source TEXT NOT NULL,digest TEXT NOT NULL,
                selection_revision INTEGER NOT NULL,ttl_seconds INTEGER NOT NULL,enabled INTEGER NOT NULL,
                high_observed TEXT,high_received TEXT,desktop_clocks TEXT NOT NULL)''')
            for source in SOURCES:
                entry = self.config['sources'].get(source)
                key = digest(entry)
                old = c.execute('''SELECT b.epoch,b.digest FROM evidence_bindings b
                    JOIN evidence_revisions r ON r.revision=b.selection_revision
                    WHERE b.source=? ORDER BY r.revision DESC LIMIT 1''', (source,)).fetchone()
                if old and old[1] == key:
                    if entry is not None:self.selections[source] = old[0]
                    continue
                if old is None and entry is None:
                    continue
                epoch = secrets.token_hex(16)
                revision = self._revision(c, source, epoch, 'selection', str(now_ns()))
                c.execute('INSERT INTO evidence_bindings VALUES(?,?,?,?,?,?,NULL,NULL,?)',
                          (epoch, source, key, revision, entry['ttl_seconds'] if entry else 0, int(entry is not None), '{}'))
                if entry is not None:self.selections[source] = epoch

    @contextmanager
    def db(self, write=False):
        c = sqlite3.connect(self.path, timeout=5)
        try:
            with c:
                c.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                if self.config_generation is None:
                    self.config_generation = config_epochs.read_config_state(c)['generation']
                config_epochs.guard_generation(c, self.config_generation)
                yield c
        finally:
            c.close()

    @staticmethod
    def _revision(c, source, epoch, kind, received, observed=None, admission=None, error=None, payload=None):
        nano(received)
        high = c.execute('SELECT COALESCE(MAX(revision),0) FROM evidence_revisions').fetchone()[0]
        if high >= MAX_REVISION:
            raise ValueError('evidence revision range exhausted')
        return c.execute('INSERT INTO evidence_revisions(source,epoch,kind,received_ns,observed_ns,admission,error,payload) VALUES(?,?,?,?,?,?,?,?)',
                         (source, epoch, kind, received, observed, admission, error, payload)).lastrowid

    def record(self, source, epoch, payload, error=None):
        """Trusted coordinator seam only; there is deliberately no HTTP submission route."""
        if source not in self.selections or epoch != self.selections[source]:
            return False
        if error not in {None, 'source_unavailable', 'source_invalid'}:
            raise ValueError('invalid evidence error')
        received = str(self.now_ns()); nano(received)
        entry = self.config['sources'][source]
        clocks = {}
        if payload is None:
            if error is None:raise ValueError('missing source payload')
            observed = received; raw = None
        else:
            # These adapters own strict normalization. Enforce the configured subject again
            # before persistence; callers cannot switch project/source/binding behind a selection.
            if error is not None or not isinstance(payload, dict):raise ValueError('invalid source projection')
            if source == 'github':
                _github_projection(payload,entry['config'])
                expected = {k: v for k, v in entry['config'].items() if k not in {'schema_version', 'enabled'}}
                if (payload.get('provider') != 'github-actions' or payload.get('schema_version') != '1.0.0'
                        or payload.get('binding') != expected or payload.get('config_digest') != digest(entry['config'])):
                    raise ValueError('invalid source projection')
                observed = payload['collection_end_ns']; nano(payload['collection_start_ns'])
            else:
                cfg = entry['config']
                _desktop_projection(payload,cfg,entry['ttl_seconds'])
                if payload.get('schema') != 'sentinel.desktop-evidence/1' or any(payload.get(k) != cfg[k] for k in ('project_id', 'host_id', 'epoch_id', 'policy_sha256')):
                    raise ValueError('invalid source projection')
                observed = payload['adapter_read_ns']
                for thread in payload['threads']:
                    if thread['thread_id'] not in cfg['thread_ids']:raise ValueError('invalid source projection')
                    captured = thread['collector_observed_ns']
                    if captured is not None:clocks[thread['thread_id']] = str(nano(captured))
            nano(observed)
            raw = canonical(payload)
            if len(raw.encode()) > MAX_SAMPLE_BYTES:raise ValueError('oversized source projection')
        with self.db(write=True) as c:
            active = c.execute('SELECT epoch FROM evidence_revisions WHERE source=? AND kind=? ORDER BY revision DESC LIMIT 1', (source, 'selection')).fetchone()
            if active is None or active[0] != epoch:return False
            high_observed, high_received, prior_clocks = c.execute('SELECT high_observed,high_received,desktop_clocks FROM evidence_bindings WHERE epoch=?', (epoch,)).fetchone()
            prior_clocks = json.loads(prior_clocks)
            admission = 'current'
            for thread_id,captured in clocks.items():
                if int(captured)>int(received):
                    c.execute('INSERT OR IGNORE INTO evidence_rejected_captures VALUES(?,?,?)',(epoch,thread_id,captured))
            quarantined=any(c.execute('SELECT 1 FROM evidence_rejected_captures WHERE epoch=? AND thread_id=? AND captured_ns=?',(epoch,thread_id,captured)).fetchone() for thread_id,captured in clocks.items())
            if int(observed) > int(received) or quarantined:
                admission = 'future_clock'
            elif ((high_observed is not None and int(observed) < int(high_observed))
                  or (high_received is not None and int(received) < int(high_received))
                  or any(key in prior_clocks and int(value) < int(prior_clocks[key]) for key, value in clocks.items())
                  or (source == 'github' and payload is not None and int(payload['collection_start_ns']) > int(observed))):
                admission = 'clock_regression'
            self._revision(c, source, epoch, 'sample', received, observed, admission, error, raw)
            if admission == 'current' and error is None:
                prior_clocks.update(clocks)
                c.execute('UPDATE evidence_bindings SET high_observed=?,high_received=?,desktop_clocks=? WHERE epoch=?',
                          (observed, received, canonical(prior_clocks), epoch))
        return True

    def snapshot(self, at=None, _connection=None, _now=None):
        if _connection is None:
            with self.db() as c:
                return self.snapshot(at,c,_now)
        c = _connection
        config_epochs.guard_generation(c, self.config_generation)
        high = c.execute('SELECT COALESCE(MAX(revision),0) FROM evidence_revisions').fetchone()[0]
        if at is not None and (type(at) is not int or not 0 <= at <= high):raise ValueError('invalid evidence cursor')
        cursor = high if at is None else at
        receipt = c.execute('SELECT received_ns FROM evidence_revisions WHERE revision<=? ORDER BY revision DESC LIMIT 1', (cursor,)).fetchone()
        when = str(self.now_ns() if _now is None else _now) if at is None else receipt[0] if receipt else '0'
        result = {'schema_version': '3.0.0', 'project_id': self.project_id, 'cursor': cursor,
                  'high_watermark': high, 'as_of_ns': when, 'mode': 'current' if at is None else 'replay',
                  'sources': {source: None for source in SOURCES}}
        for source in SOURCES:
            binding = c.execute('''SELECT b.epoch,b.digest,b.selection_revision,b.ttl_seconds,b.enabled
                FROM evidence_bindings b WHERE b.source=? AND b.selection_revision<=?
                ORDER BY b.selection_revision DESC LIMIT 1''', (source, cursor)).fetchone()
            if binding is None or not binding[4]:continue
            epoch, key, selection, ttl, _ = binding
            view = {'binding_epoch': epoch, 'config_digest': key, 'selection_revision': selection,
                    'revision': None, 'received_ns': None, 'observed_ns': None, 'ttl_seconds': ttl,
                    'state': 'waiting', 'admission': None, 'error': None, 'payload': None}
            row = c.execute('''SELECT revision,received_ns,observed_ns,admission,error,payload
                FROM evidence_revisions WHERE epoch=? AND kind='sample' AND revision<=?
                ORDER BY revision DESC LIMIT 1''', (epoch, cursor)).fetchone()
            if row:
                revision, received, observed, admission, error, raw = row
                age = int(when) - int(received)
                state = 'unknown' if admission != 'current' or age < 0 or error is not None else 'stale' if age > ttl * 1000000000 else 'current'
                payload = json.loads(raw) if raw is not None else None
                if source == 'desktop' and payload is not None:
                    self._desktop_age(payload, int(when), admission, ttl)
                view.update(revision=revision, received_ns=received, observed_ns=observed,
                            state=state, admission=admission, error=error, payload=payload)
            result['sources'][source] = view
        return result


    @staticmethod
    def _desktop_age(payload, when, admission, ttl):
        freshness = set()
        for thread in payload['threads']:
            captured = thread['collector_observed_ns']
            age = None if captured is None else when - int(captured)
            state = 'unknown' if admission != 'current' or age is None else 'future' if age < 0 else 'stale' if age > ttl * 1000000000 else 'fresh'
            thread.update(collector_age_ns=str(age) if age is not None and age >= 0 else None, freshness=state)
            freshness.add(state)
        if payload['state'] != 'unavailable':
            payload['state'] = 'waiting' if not freshness else 'observed' if freshness == {'fresh'} else 'stale' if freshness == {'stale'} else 'unknown'


def domain_summary(source, view):
    row = {'id':source,'state':'disabled','reason_code':'not_configured','revision':None,
           'last_observed_ns':None,'last_received_ns':None}
    if view is None:return row
    row.update(revision=view['revision'],last_observed_ns=view['observed_ns'],last_received_ns=view['received_ns'])
    state=view['state'];reason=None
    if state=='waiting':reason='awaiting_sample'
    elif state=='stale':reason='stale'
    elif state=='unknown':
        reason=view['admission'] if view['admission'] in {'future_clock','clock_regression'} else view['error'] or 'clock_regression'
        if view['error'] is not None:state='unavailable'
    else:
        payload=view['payload'];availability=payload['state']
        if availability in {'unavailable','disabled'}:state='unavailable';reason='source_unavailable'
        elif availability in {'waiting','unknown','stale'}:
            state=availability;reason={'waiting':'awaiting_sample','unknown':'source_unavailable','stale':'stale'}[state]
        elif availability=='partial' or (source=='desktop' and payload['coverage']['observed']<payload['coverage']['configured']):
            state='partial';reason='partial_coverage'
        else:state='current'
    row.update(state=state,reason_code=reason)
    return row


class Coordinator:
    """One serial daemon; no source calls while a journal transaction or request is held."""
    def __init__(self, store, *, collectors=None, monotonic=time.monotonic, extra_jobs=None):
        self.store = store; self.collectors = collectors or {}; self.monotonic = monotonic
        self.stop_event = threading.Event(); self.thread = None; self.desktop_reader = None
        self.due = {source: 0.0 for source in store.selections}
        self.extra_jobs = {}
        if extra_jobs is not None:
            if type(extra_jobs) is not dict or len(extra_jobs) > 8:raise ValueError('invalid extra evidence jobs')
            for name, job in extra_jobs.items():
                if (type(name) is not str or not re.fullmatch(r'[a-z][a-z0-9_-]{0,31}', name) or name in SOURCES
                        or type(job) is not dict or set(job) != {'interval_seconds','collect'}
                        or type(job['interval_seconds']) is not int or not 5 <= job['interval_seconds'] <= 600
                        or not callable(job['collect'])):raise ValueError('invalid extra evidence job')
                self.extra_jobs[name] = dict(job)
        self.extra_due = {name: 0.0 for name in self.extra_jobs}

    def once_extra(self, name):
        if self.stop_event.is_set():return
        try:self.extra_jobs[name]['collect']()
        finally:self.extra_due[name] = self.monotonic() + self.extra_jobs[name]['interval_seconds']

    def _collect(self, source):
        if source in self.collectors:return self.collectors[source]()
        entry = self.store.config['sources'][source]; cfg = entry['config']
        if source == 'github':return github.collect(cfg)
        if self.desktop_reader is None:
            binding = desktop.Binding(cfg['project_id'], cfg['host_id'], cfg['epoch_id'], cfg['policy_sha256'], tuple(cfg['thread_ids']), entry['ttl_seconds'])
            self.desktop_reader = desktop.DesktopEvidence(cfg['snapshot_path'], binding, self.store.project_id)
        return self.desktop_reader.snapshot()

    def once(self, source):
        payload = None; error = None
        try:payload = self._collect(source)
        except Exception:error = 'source_unavailable'  # fixed boundary; no source exception text escapes
        if self.stop_event.is_set():return
        try:self.store.record(source, self.store.selections[source], payload, error)
        except sqlite3.Error:raise
        except Exception:
            self.store.record(source, self.store.selections[source], None, 'source_invalid')
        interval = self.store.config['sources'][source]['interval_seconds']
        retry = payload.get('retry_after_seconds') if isinstance(payload, dict) else None
        if type(retry) is int and 1 <= retry <= 86400:interval = max(interval, retry)
        self.due[source] = self.monotonic() + interval

    def _run(self):
        while not self.stop_event.is_set():
            for source in self.due:
                if self.stop_event.is_set():return
                if self.monotonic() >= self.due[source]:
                    try:self.once(source)
                    except (sqlite3.Error, OSError):
                        # No uncommitted success is advertised; retained samples age normally.
                        self.due[source] = self.monotonic() + self.store.config['sources'][source]['interval_seconds']
            for name in self.extra_due:
                if self.stop_event.is_set():return
                if self.monotonic() >= self.extra_due[name]:
                    try:self.once_extra(name)
                    except Exception:pass  # job owns fixed-code failure persistence; no private error text
            deadlines = [*self.due.values(), *self.extra_due.values()]
            delay = max(0.1, min(deadlines) - self.monotonic()) if deadlines else 60
            self.stop_event.wait(delay)

    def start(self):
        if self.thread is not None or (not self.store.enabled and not self.extra_jobs):return
        self.thread = threading.Thread(target=self._run, name='sentinel-evidence', daemon=True)
        self.thread.start()

    def close(self):
        self.stop_event.set()
        if self.thread is not None:self.thread.join(timeout=1)
