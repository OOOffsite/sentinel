#!/usr/bin/env python3
"""Sentinel OpenRig companion. Local-only, metadata-only, no harness writes."""
import argparse, hashlib, json, os, re, secrets, selectors, sqlite3, sys, threading, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from contextlib import contextmanager
try:
    from . import native_evidence
    from . import web_entry as entry_ui
    from . import evidence_sources
    from . import hook_capture
    from . import config_epochs
    from . import binding_state
    from . import task_evidence
    from . import recovery_store, fleet_evidence
except ImportError:
    import native_evidence
    import web_entry as entry_ui
    import evidence_sources
    import hook_capture
    import config_epochs
    import binding_state
    import task_evidence
    import recovery_store, fleet_evidence
ROOT=Path(__file__).resolve().parents[1]
TOKEN=re.compile(r'^[A-Za-z0-9._:-]{1,256}$')
DEC=re.compile(r'^(0|[1-9][0-9]{0,19})$')
ACT={'working','idle','needs-input','unknown'}; PRES={'running','exited','stopped','detached','unknown'}
RUNTIME={'claude-code','codex','pi','omp','terminal','stub'}
QUEUE={'pending','in-progress','done','blocked','failed','denied','canceled','handed-off'}
CLOSURE={'handed_off_to','blocked_on','denied','canceled','no-follow-on','escalation','superseded'}
GAPS={'historical_transitions_not_read','boot_boundary_history_unverified','watermark_regression_history_unverified','before_retained_floor','retained_sequence_gap','conflicting_transition_id','oversized_field','invalid_type','invalid_timestamp','record_byte_limit','gap_details_truncated','page_intervals_suppressed','open_interval_evicted','invalid_interval_boundary'}
GAUGES={'openrig.seat.activity','openrig.seat.presence','openrig.seat.needs_input'}
COUNTERS={'openrig.queue.transition.observed','openrig.telemetry.coverage.gap','openrig.telemetry.failure'}
HIST='openrig.queue.state.duration'
LOG_KINDS={'queue_transition','seat_tenure_change','gap','failure'}
MAX_BODY=2*1024*1024; MAX_POINTS=5376; MAX_LOGS=448
# Fixed intake diagnostics. retryable mirrors the statuses the pinned exporter retries.
RETRYABLE={429,502,503,504}
MAX_STREAMS=4; PING_SECONDS=5  # browsers allow about six HTTP/1.x connections per host
STREAM_SECONDS=300  # rotation target without acknowledgements; I/O timeouts bound any overrun
INTAKE_CODES={'request_forbidden','unsupported_signal','unsupported_media','invalid_length','malformed_json','invalid_envelope','unsupported_scope','unsupported_record','source_mismatch','batch_limit','native_payload_invalid','invalid_batch','instance_changed','native_config_changed','journal_unavailable'}
INTAKE_STAGES={'guard','route','headers','parse','validate','commit'}
# Every (code, stage, status) the intake can produce; nothing else enters the projection.
INTAKE_OUTCOMES={('records_received','commit',200),('no_record','validate',200),('request_forbidden','guard',403),('unsupported_signal','route',404),('unsupported_media','headers',415),('invalid_length','headers',413),('malformed_json','parse',400),('instance_changed','commit',400),('native_config_changed','commit',400),('journal_unavailable','commit',503)}|{(code,'validate',400) for code in ('invalid_envelope','unsupported_scope','unsupported_record','source_mismatch','batch_limit','native_payload_invalid','invalid_batch')}
MAX_SAFE=9007199254740991  # JavaScript's largest exact integer; counts saturate here

class IntakeCounts:
    """Requests this receiver process answered. Not telemetry, identity or delivery proof."""
    def __init__(self): self.lock=threading.Lock(); self.since=str(time.time_ns()); self.rows={}
    def add(self,code,stage,status):
        key=(code,stage,status); now=str(time.time_ns())
        with self.lock: self.rows[key]=(min(self.rows.get(key,(0,None))[0]+1,MAX_SAFE),now)
    def view(self):
        with self.lock: rows=sorted(self.rows.items())
        return [{'code':code,'stage':stage,'status':status,'retryable':status in RETRYABLE,'count':count,'last_ns':last} for (code,stage,status),(count,last) in rows]
# Exact packaged routes only: never translate an arbitrary request path to a file.
WEB_ROUTES={
    '/':('live.html','text/html; charset=utf-8'),
    '/simulation.html':('simulation.html','text/html; charset=utf-8'),
    '/assets/sentinel-elements.js':('assets/sentinel-elements.js','text/javascript; charset=utf-8'),
    '/assets/live-adapter.js':('assets/live-adapter.js','text/javascript; charset=utf-8'),
    '/assets/fleet-view.js':('assets/fleet-view.js','text/javascript; charset=utf-8'),
    '/assets/task-view.js':('assets/task-view.js','text/javascript; charset=utf-8'),
    '/assets/simulation-adapter.js':('assets/simulation-adapter.js','text/javascript; charset=utf-8'),
    '/assets/simulation-model.js':('assets/simulation-model.js','text/javascript; charset=utf-8'),
    '/assets/unh-overlay.js':('assets/unh-overlay.js','text/javascript; charset=utf-8'),
    '/assets/sentinel.css':('assets/sentinel.css','text/css; charset=utf-8'),
}

def canon(o): return json.dumps(o,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(o): return hashlib.sha256(canon(o).encode()).hexdigest()
def token(s):
    if not isinstance(s,str) or not TOKEN.fullmatch(s): raise ValueError('invalid metadata identifier')
    return s

def decimal(s):
    if not isinstance(s,str) or not DEC.fullmatch(s) or int(s)>18446744073709551615: raise ValueError('invalid uint64 string')
    return s

def enum(s, allowed):
    if s not in allowed: raise ValueError('unsupported enum')
    return s

def attrs(items):
    # OTLP AnyValue supports more than strings. Read strings only; never persist arbitrary values.
    if not isinstance(items,list): raise ValueError('attributes must be list')
    out={}
    for a in items:
        k=a['key']; v=a['value'];
        if k in out: raise ValueError('duplicate attribute')
        out[k]=v.get('stringValue') if isinstance(v,dict) else None
    return out

def res_identity(r, namespace):
    a=attrs(r.get('resource',{}).get('attributes',[]))
    if a.get('service.name')!='openrig-telemetry-exporter' or a.get('openrig.source.namespace')!=namespace: raise native_evidence.Reject('source_mismatch')
    return token(a['service.instance.id'])

def norm(signal, payload, namespace):
    if not isinstance(payload,dict): raise native_evidence.Reject('invalid_envelope')
    rows=[]; key='resourceMetrics' if signal=='metrics' else 'resourceLogs'
    if key not in payload or not isinstance(payload[key],list): raise native_evidence.Reject('invalid_envelope')
    for resource in payload[key]:
        instance=res_identity(resource,namespace)
        for scope in resource.get('scopeMetrics' if signal=='metrics' else 'scopeLogs',[]):
            if signal=='logs' and scope.get('scope')=={'name':native_evidence.SCOPE,'version':'1'}:
                logs=scope.get('logRecords',[])
                if len(logs)!=1 or any(r['kind']=='native' for r in rows):raise native_evidence.Reject('batch_limit')
                try: rows.append(native_evidence.normalize_log(logs[0],instance,namespace))
                except (ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError): raise native_evidence.Reject('native_payload_invalid') from None
                continue
            expected='openrig.telemetry.metrics' if signal=='metrics' else 'openrig.telemetry.queue_transitions'
            if scope.get('scope',{}).get('name')!=expected or scope.get('scope',{}).get('version')!='1': raise native_evidence.Reject('unsupported_scope')
            if signal=='metrics':
                for metric in scope.get('metrics',[]):
                    name=metric['name']; typ='gauge' if name in GAUGES else 'sum' if name in COUNTERS else 'histogram' if name==HIST else None
                    if typ is None: raise native_evidence.Reject('unsupported_record')
                    for pt in metric[typ]['dataPoints']:
                        a=attrs(pt.get('attributes',[])); ts=decimal(pt['timeUnixNano']); flags=pt.get('flags',0)
                        if type(flags) is not int or flags not in (0,1): raise ValueError('invalid flags')
                        value=None if flags==1 else decimal(pt['count'] if typ=='histogram' else pt['asInt'])
                        data={}
                        if name in GAUGES:
                            data['node_id']=token(a['openrig.seat.node_id'])
                            if a.get('openrig.seat.runtime') is not None: data['runtime']=enum(a['openrig.seat.runtime'],RUNTIME)
                            if name.endswith('.activity'): data['label']=enum(a['openrig.seat.state'],ACT)
                            if name.endswith('.presence'): data['label']=enum(a['openrig.seat.status'],PRES)
                            if name!='openrig.seat.needs_input' and value not in (None,'0','1'): raise ValueError('invalid gauge')
                        elif name in ('openrig.queue.transition.observed',HIST):
                            data['label']=a.get('openrig.queue.state') if a.get('openrig.queue.state') in QUEUE else 'unknown'
                            if name==HIST: data['departure_state']=enum(a['openrig.queue.departure_state'],QUEUE)
                            if a.get('openrig.queue.closure_reason') in CLOSURE: data['closure_reason']=a['openrig.queue.closure_reason']
                        elif name.endswith('.gap'):
                            # Unknown future codes are represented as unknown, never copied verbatim.
                            data['label']=a.get('openrig.gap.code') if a.get('openrig.gap.code') in GAPS else 'unknown'
                        else:
                            data['label']=enum(a['openrig.failure.stage'],{'source','export','ledger'})
                            # Exporter categories can evolve. Do not persist arbitrary strings.
                        if typ!='gauge': data['start_ns']=decimal(pt['startTimeUnixNano'])
                        rows.append(dict(kind='metric',namespace=namespace,instance=instance,observed_ns=ts,name=name,value=value,data=data))
                        if len(rows)>MAX_POINTS: raise native_evidence.Reject('batch_limit')
            else:
                for log in scope.get('logRecords',[]):
                    a=attrs(log.get('attributes',[])); name=log.get('body',{}).get('stringValue')
                    allowed={'openrig.queue.transition','openrig.seat.tenure_change.observed','openrig.telemetry.gap','openrig.telemetry.failure'}
                    if name not in allowed: raise native_evidence.Reject('unsupported_record')
                    ts=decimal(log['observedTimeUnixNano']); data={}
                    if a.get('openrig.source.boot_epoch') is not None: data['boot_epoch']=token(a['openrig.source.boot_epoch'])
                    if name=='openrig.queue.transition':
                        data['transition_id']=decimal(a['openrig.transition.id']); data['label']=a.get('openrig.queue.state') if a.get('openrig.queue.state') in QUEUE else 'unknown'
                        if a.get('openrig.coverage.status') in {'retained_window','partial','unavailable'}: data['coverage']=a['openrig.coverage.status']
                        if a.get('openrig.identity.provenance') in {'transport:v1','relay:v1','claimed:v1','origin-unknown:v1','principal:v1'}: data['identity_provenance']=a['openrig.identity.provenance']
                        if a.get('openrig.queue.closure_reason') in CLOSURE: data['closure_reason']=a['openrig.queue.closure_reason']
                    elif name=='openrig.seat.tenure_change.observed':
                        data['node_id']=token(a['openrig.seat.node_id']); data['prior_generation']=token(a['openrig.tenure.prior_generation']); data['new_generation']=token(a['openrig.tenure.new_generation']); data['continuity']='intermediate_changes_unknown'
                    elif name=='openrig.telemetry.gap':
                        data['label']=a.get('openrig.gap.code') if a.get('openrig.gap.code') in GAPS else 'unknown'
                        for suffix in ('id','from','through'):
                            if a.get('openrig.gap.'+suffix) is not None: data['gap_'+suffix]=decimal(a['openrig.gap.'+suffix])
                    else: data['label']=enum(a['openrig.failure.stage'],{'source','export','ledger'})
                    if log.get('timeUnixNano') is not None: data['occurred_ns']=decimal(log['timeUnixNano'])
                    rows.append(dict(kind='log',namespace=namespace,instance=instance,observed_ns=ts,name=name,value=None,data=data))
                    if len(rows)>MAX_LOGS: raise native_evidence.Reject('batch_limit')
    return rows

SLUG=re.compile(r'^[a-z][a-z0-9-]{0,62}$')
def roster_index(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=128: raise ValueError('roster must contain 1–128 seats')
    result={}
    for r in rows:
        if set(r)!={'seat','team','runtime'} or not SLUG.fullmatch(r['team']) or r['team']=='unmapped': raise ValueError('invalid roster team')
        parts=r['seat'].split('.')
        if len(parts)!=2 or parts[0]!=r['team'] or not SLUG.fullmatch(parts[1]) or r['seat'] in result or r['runtime'] not in RUNTIME: raise ValueError('invalid or duplicate seat')
        result[r['seat']]=r
    if len({r['team'] for r in rows})>16: raise ValueError('maximum 16 teams')
    return result

# A metric is admissible when its source time is not after its own receipt. Both are uint64
# decimal strings, so compare by (length, text); never cast. {0} is a row alias.
ADMITTED='(LENGTH({0}.observed_ns)<LENGTH({0}.received_ns) OR (LENGTH({0}.observed_ns)=LENGTH({0}.received_ns) AND {0}.observed_ns<={0}.received_ns))'
def admitted(observed_ns,received_ns): return (len(observed_ns),observed_ns)<=(len(received_ns),received_ns)

def validate_config(c):
    if not isinstance(c,dict) or set(c)!={'version','project_id','title','namespace','ttl_seconds','bindings','roster'} or c['version']!='1.1.0': raise ValueError('unsupported config; initialize v1.1 with explicit roster, preserve legacy journal')
    if not SLUG.fullmatch(c['project_id']) or not isinstance(c['title'],str) or not 1<=len(c['title'])<=160: raise ValueError('invalid project')
    seats=roster_index(c['roster'])
    token(c['namespace']);
    if len(c['namespace'])>128 or type(c['ttl_seconds']) is not int or not 10<=c['ttl_seconds']<=600: raise ValueError('invalid namespace or TTL')
    if not isinstance(c['bindings'],dict) or len(c['bindings'])>128: raise ValueError('invalid bindings')
    for k,v in c['bindings'].items(): token(k); enum(v,seats)
    if len(set(c['bindings'].values()))!=len(c['bindings']): raise ValueError('duplicate seat binding')
    return c

def load_config(path): return validate_config(json.loads(path.read_text()))

class Store:
    def __init__(self,path,config,evidence_config=None,task_config=None,metric_details=False,*,recovery_config=None,recovery_interval=30,fleet_config=None):
        self.path=path; self.config=validate_config(json.loads(canon(config))); self.seats=roster_index(self.config['roster'])
        with self.db(_initialize=True) as c:
            c.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)'); c.execute('CREATE TABLE IF NOT EXISTS records (seq INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE NOT NULL,received_ns TEXT NOT NULL, record TEXT NOT NULL, kind TEXT NOT NULL, node TEXT, name TEXT NOT NULL,label TEXT NOT NULL, observed_ns TEXT NOT NULL)'); c.execute('CREATE INDEX IF NOT EXISTS record_series ON records(kind,node,name,label,seq)')
            native_evidence.initialize(c)
            v=digest(self.config); state=config_epochs.read_config_state(c)
            if state['active_digest'] is not None and state['active_digest']!=v:
                raise ValueError('journal configuration changed; select its active configuration or preview an offline binding migration')
            c.execute("INSERT OR IGNORE INTO meta VALUES('config',?)",(v,))
            self.config_generation=state['generation']; self.config_digest=v
            self.config_epoch=(0,0,None,v) if state['legacy'] else c.execute(
                'SELECT generation,start_seq,operation_id,config_digest FROM sentinel_config_epochs ORDER BY generation DESC LIMIT 1').fetchone()
            self._prepare_projection(c)
            self._prepare_admission(c)
        self.evidence=evidence_sources.EvidenceStore(path,evidence_config,self.config['project_id'],config_generation=self.config_generation)
        self.tasks=None
        self.recovery=None
        self.fleet=None
        if type(metric_details) is not bool:raise ValueError('invalid metric detail selection')
        self.capture_metric_details=metric_details
        if task_config is not None:
            task_config=task_evidence.validate_config(task_config)
            if task_config['project_id']!=self.config['project_id'] or task_config['namespace']!=self.config['namespace']:
                raise ValueError('task scope differs from receiver')
            self.tasks=task_evidence.TaskStore(path,task_config)
        if recovery_config is not None:
            recovery_config=recovery_store.source.validate_config(recovery_config,self.config['project_id'])
            self.recovery=recovery_store.RecoveryStore(path,recovery_config,namespace=self.config['namespace'],interval_seconds=recovery_interval)
        if fleet_config is not None:
            fleet_config=fleet_evidence.validate_config(fleet_config,self.config['project_id'])
            if fleet_config['namespace']!=self.config['namespace']:raise ValueError('fleet scope differs from receiver')
            self.fleet=fleet_evidence.FleetStore(path,fleet_config)
        with self.db(write=True) as c:
            c.execute('CREATE TABLE IF NOT EXISTS metric_detail_samples (seq INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE NOT NULL, received_ns TEXT NOT NULL, record TEXT NOT NULL)')

    def _prepare_projection(self,c):
        """Build internal indexes once, atomically with the existing config binding.

        INSERT triggers keep projections correct for both this receiver and older
        receivers after rollback. The journal remains append-only and unchanged.
        This internal version does not change the public observation/config schema.
        """
        c.execute('''CREATE TABLE IF NOT EXISTS sentinel_state (
            id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL,
            record_count INTEGER NOT NULL, cursor INTEGER NOT NULL,
            last_received_ns TEXT)''')
        state=c.execute('SELECT version FROM sentinel_state WHERE id=1').fetchone()
        if state:
            if state[0]!=1: raise ValueError('unsupported journal projection version')
            return
        c.execute('''CREATE TABLE sentinel_metric_heads (
            node TEXT NOT NULL,name TEXT NOT NULL,label TEXT NOT NULL,
            seq INTEGER NOT NULL,observed_ns TEXT NOT NULL,first_seq INTEGER NOT NULL,
            PRIMARY KEY(node,name,label)) WITHOUT ROWID''')
        c.execute('''CREATE TABLE sentinel_metric_winners (
            node TEXT NOT NULL,name TEXT NOT NULL,label TEXT NOT NULL,seq INTEGER NOT NULL,
            PRIMARY KEY(node,name,label,seq)) WITHOUT ROWID''')
        c.execute('''CREATE TABLE sentinel_receipt_highs (
            seq INTEGER PRIMARY KEY,received_ns TEXT NOT NULL)''')
        c.execute("CREATE INDEX record_log_seq ON records(seq) WHERE kind='log'")
        # Encode exactly LENGTH(text),text ordering; never cast uint64 timestamps
        # to SQLite's signed INTEGER or floating point. Include equal timestamps:
        # later seq wins even when a value becomes null or runtime metadata changes.
        c.execute('''INSERT INTO sentinel_metric_winners
            SELECT node,name,label,seq FROM (
                SELECT node,name,label,seq,
                    printf('%02d:%s',LENGTH(observed_ns),observed_ns) AS source_key,
                    MAX(printf('%02d:%s',LENGTH(observed_ns),observed_ns)) OVER (
                        PARTITION BY node,name,label ORDER BY seq
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS high
                FROM records WHERE kind='metric' AND node IS NOT NULL)
            WHERE source_key=high''')
        c.execute('''INSERT INTO sentinel_metric_heads
            SELECT w.node,w.name,w.label,w.seq,r.observed_ns,w.first_seq FROM (
                SELECT node,name,label,MAX(seq) AS seq,MIN(seq) AS first_seq
                FROM sentinel_metric_winners GROUP BY node,name,label) AS w
            JOIN records r ON r.seq=w.seq''')
        # MAX(received_ns) intentionally retains the original TEXT comparison,
        # including clock regressions; a cursor in a dedupe hole still seeks back.
        c.execute('''INSERT INTO sentinel_receipt_highs
            SELECT seq,received_ns FROM (
                SELECT seq,received_ns,MAX(received_ns) OVER (
                    ORDER BY seq ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior
                FROM records) WHERE prior IS NULL OR received_ns>prior''')
        c.execute('''INSERT INTO sentinel_state
            SELECT 1,1,COUNT(*),COALESCE(MAX(seq),0),MAX(received_ns) FROM records''')
        c.execute('''CREATE TRIGGER sentinel_record_insert AFTER INSERT ON records BEGIN
            INSERT INTO sentinel_receipt_highs(seq,received_ns)
                SELECT NEW.seq,NEW.received_ns FROM sentinel_state
                WHERE id=1 AND (last_received_ns IS NULL OR NEW.received_ns>last_received_ns);
            INSERT INTO sentinel_metric_winners(node,name,label,seq)
                SELECT NEW.node,NEW.name,NEW.label,NEW.seq
                WHERE NEW.kind='metric' AND NEW.node IS NOT NULL AND NOT EXISTS (
                    SELECT 1 FROM sentinel_metric_heads h
                    WHERE h.node=NEW.node AND h.name=NEW.name AND h.label=NEW.label
                    AND (LENGTH(h.observed_ns)>LENGTH(NEW.observed_ns)
                        OR (LENGTH(h.observed_ns)=LENGTH(NEW.observed_ns)
                            AND (h.observed_ns>NEW.observed_ns
                                OR (h.observed_ns=NEW.observed_ns AND h.seq>=NEW.seq)))));
            INSERT INTO sentinel_metric_heads(node,name,label,seq,observed_ns,first_seq)
                SELECT NEW.node,NEW.name,NEW.label,NEW.seq,NEW.observed_ns,NEW.seq
                WHERE NEW.kind='metric' AND NEW.node IS NOT NULL
                ON CONFLICT(node,name,label) DO UPDATE SET
                    seq=excluded.seq,observed_ns=excluded.observed_ns
                WHERE LENGTH(excluded.observed_ns)>LENGTH(observed_ns)
                    OR (LENGTH(excluded.observed_ns)=LENGTH(observed_ns)
                        AND (excluded.observed_ns>observed_ns
                            OR (excluded.observed_ns=observed_ns AND excluded.seq>seq)));
            UPDATE sentinel_state SET record_count=record_count+1,
                cursor=MAX(cursor,NEW.seq),
                last_received_ns=CASE WHEN last_received_ns IS NULL
                    OR NEW.received_ns>last_received_ns THEN NEW.received_ns
                    ELSE last_received_ns END WHERE id=1;
        END''')

    def _prepare_admission(self,c):
        """Additive projection of admissible metrics, built in the caller's transaction.

        Existing tables, trigger and sentinel_state.version are untouched, so an older
        receiver still opens the journal and this trigger covers the rows it inserts.
        """
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='sentinel_admitted_state'").fetchone():
            if c.execute('SELECT version FROM sentinel_admitted_state').fetchall()!=[(1,)]: raise ValueError('unsupported journal admission version')
            return
        c.execute("CREATE INDEX record_node_field ON records(node,name,seq) WHERE kind='metric'")
        c.execute('''CREATE TABLE sentinel_admitted_heads (
            node TEXT NOT NULL,name TEXT NOT NULL,label TEXT NOT NULL,
            seq INTEGER NOT NULL,observed_ns TEXT NOT NULL,first_seq INTEGER NOT NULL,
            PRIMARY KEY(node,name,label)) WITHOUT ROWID''')
        c.execute('''CREATE TABLE sentinel_admitted_winners (
            node TEXT NOT NULL,name TEXT NOT NULL,label TEXT NOT NULL,seq INTEGER NOT NULL,
            PRIMARY KEY(node,name,label,seq)) WITHOUT ROWID''')
        c.execute(f'''INSERT INTO sentinel_admitted_winners
            SELECT node,name,label,seq FROM (
                SELECT node,name,label,seq,
                    printf('%02d:%s',LENGTH(observed_ns),observed_ns) AS source_key,
                    MAX(printf('%02d:%s',LENGTH(observed_ns),observed_ns)) OVER (
                        PARTITION BY node,name,label ORDER BY seq
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS high
                FROM records WHERE kind='metric' AND node IS NOT NULL AND {ADMITTED.format('records')})
            WHERE source_key=high''')
        c.execute('''INSERT INTO sentinel_admitted_heads
            SELECT w.node,w.name,w.label,w.seq,r.observed_ns,w.first_seq FROM (
                SELECT node,name,label,MAX(seq) AS seq,MIN(seq) AS first_seq
                FROM sentinel_admitted_winners GROUP BY node,name,label) AS w
            JOIN records r ON r.seq=w.seq''')
        c.execute(f'''CREATE TRIGGER sentinel_admitted_insert AFTER INSERT ON records
            WHEN NEW.kind='metric' AND NEW.node IS NOT NULL AND {ADMITTED.format('NEW')} BEGIN
            INSERT INTO sentinel_admitted_winners(node,name,label,seq)
                SELECT NEW.node,NEW.name,NEW.label,NEW.seq WHERE NOT EXISTS (
                    SELECT 1 FROM sentinel_admitted_heads h
                    WHERE h.node=NEW.node AND h.name=NEW.name AND h.label=NEW.label
                    AND (LENGTH(h.observed_ns)>LENGTH(NEW.observed_ns)
                        OR (LENGTH(h.observed_ns)=LENGTH(NEW.observed_ns)
                            AND (h.observed_ns>NEW.observed_ns
                                OR (h.observed_ns=NEW.observed_ns AND h.seq>=NEW.seq)))));
            INSERT INTO sentinel_admitted_heads(node,name,label,seq,observed_ns,first_seq)
                VALUES(NEW.node,NEW.name,NEW.label,NEW.seq,NEW.observed_ns,NEW.seq)
                ON CONFLICT(node,name,label) DO UPDATE SET
                    seq=excluded.seq,observed_ns=excluded.observed_ns
                WHERE LENGTH(excluded.observed_ns)>LENGTH(observed_ns)
                    OR (LENGTH(excluded.observed_ns)=LENGTH(observed_ns)
                        AND (excluded.observed_ns>observed_ns
                            OR (excluded.observed_ns=observed_ns AND excluded.seq>seq)));
        END''')
        c.execute('CREATE TABLE sentinel_admitted_state (id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL)')
        c.execute('INSERT INTO sentinel_admitted_state VALUES(1,1)')

    @contextmanager
    def db(self,write=False,*,_initialize=False):
        c=sqlite3.connect(self.path,timeout=5)
        try:
            with c:
                if _initialize: c.execute('PRAGMA journal_mode=WAL')
                c.execute('BEGIN IMMEDIATE' if write or _initialize else 'BEGIN')
                if not _initialize: config_epochs.guard_generation(c,self.config_generation)
                yield c
        finally: c.close()

    def check_generation(self):
        """Refuse cached metadata after an offline transition; never hot-reload it."""
        with self.db(): pass

    def collection_jobs(self):
        if self.recovery is None:return {}
        def collect():
            self.check_generation()
            return self.recovery.collect_once()
        return {'recovery':{'interval_seconds':self.recovery.interval_seconds,'collect':collect}}

    def roster(self):
        with self.db(): return json.loads(canon(self.config['roster']))

    def ingest_payload(self,signal,payload):
        tasks=[]
        fleet=[]
        if signal=='logs' and self.tasks is not None:
            payload,tasks=task_evidence.split_task_logs(payload,self.tasks.config)
        if signal=='logs' and self.fleet is not None:
            payload,fleet=fleet_evidence.split_fleet_logs(payload,self.fleet.config)
        rows=norm(signal,payload,self.config['namespace'])
        details=task_evidence.metric_details(signal,payload,self.config['namespace'],rows[0]['instance']) if self.capture_metric_details and rows and signal=='metrics' else []
        self.ingest(rows,tasks=tasks,details=details,fleet=fleet)
        return bool(rows or tasks or fleet)

    def ingest(self,rows,*,tasks=(),details=(),fleet=()):
        if tasks and self.tasks is None:raise ValueError('tasks not configured')
        for task in tasks:task_evidence.validate_payload(task,self.tasks.config)
        if fleet and self.fleet is None:raise ValueError('fleet not configured')
        for sample in fleet:fleet_evidence.validate_payload(sample,self.fleet.config)
        received=str(time.time_ns())
        with self.db(write=True) as c:
            for row in rows:
                prior=c.execute("SELECT value FROM meta WHERE key='instance'").fetchone()
                if prior and prior[0]!=row['instance']: raise native_evidence.Reject('instance_changed','commit')
                c.execute("INSERT OR IGNORE INTO meta VALUES('instance',?)",(row['instance'],))
                if row['kind']=='native':
                    native_evidence.ingest(c,row,received,digest,canon)
                    continue
                d=row['data']; c.execute('INSERT OR IGNORE INTO records(identity,received_ns,record,kind,node,name,label,observed_ns) VALUES(?,?,?,?,?,?,?,?)',(digest(row),received,canon(row),row['kind'],d.get('node_id'),row['name'],d.get('label',''),row['observed_ns']))
            for task in tasks:
                instance=self.tasks.config['instance_id']
                prior=c.execute("SELECT value FROM meta WHERE key='instance'").fetchone()
                if prior and prior[0]!=instance:raise native_evidence.Reject('instance_changed','commit')
                c.execute("INSERT OR IGNORE INTO meta VALUES('instance',?)",(instance,))
                self.tasks.ingest(task,_connection=c,_received_ns=received)
            for sample in fleet:
                instance=self.fleet.config['instance_id']
                prior=c.execute("SELECT value FROM meta WHERE key='instance'").fetchone()
                if prior and prior[0]!=instance:raise native_evidence.Reject('instance_changed','commit')
                c.execute("INSERT OR IGNORE INTO meta VALUES('instance',?)",(instance,))
                self.fleet.ingest(sample,_connection=c,_received_ns=received)
            for detail in details:
                c.execute('INSERT OR IGNORE INTO metric_detail_samples(identity,received_ns,record) VALUES(?,?,?)',(digest(detail),received,canon(detail)))

    def metric_details(self,after=0,limit=100):
        if type(after) is not int or after<0 or type(limit) is not int or not 1<=limit<=100:raise ValueError('invalid detail page')
        with self.db() as c:rows=c.execute('SELECT seq,received_ns,record FROM metric_detail_samples WHERE seq>? ORDER BY seq LIMIT ?',(after,limit+1)).fetchall()
        result=[{'seq':seq,'received_ns':received,**json.loads(raw)} for seq,received,raw in rows[:limit]]
        return {'schema_version':'sentinel.metric-details-history/1','namespace':self.config['namespace'],'scope':'source_global','rows':result,'next_after':result[-1]['seq'] if result else after,'has_more':len(rows)>limit}
    def status(self):
        with self.db() as c:
            n,high,latest=c.execute('SELECT record_count,cursor,last_received_ns FROM sentinel_state WHERE id=1').fetchone()
        return {'module':'sentinel-openrig','version':'0.8.1a0','project_id':self.config['project_id'],'title':self.config['title'],'namespace':self.config['namespace'],'record_count':n,'cursor':high,'last_received_ns':latest,'history_completeness':'unknown','bindings':len(self.config['bindings']),'scope':'local_metadata_only'}
    def counters(self,v3=False):
        """Committed change counters. One statement, so both come from the same journal state."""
        if v3:
            with self.db() as c: cursor,sample,evidence=c.execute('SELECT cursor,(SELECT MAX(id) FROM native_samples),(SELECT COALESCE(MAX(revision),0) FROM evidence_revisions) FROM sentinel_state WHERE id=1').fetchone()
            return {'observation_cursor':cursor,'native_sample_id':sample,'evidence_revision':evidence}
        with self.db() as c: cursor,sample=c.execute('SELECT cursor,(SELECT MAX(id) FROM native_samples) FROM sentinel_state WHERE id=1').fetchone()
        return {'observation_cursor':cursor,'native_sample_id':sample}
    def history(self,after,limit):
        with self.db() as c: records=c.execute('SELECT seq,received_ns,record FROM records WHERE seq>? ORDER BY seq LIMIT ?',(after,limit+1)).fetchall()
        rows=[{'seq':s,'received_ns':ts,**json.loads(rec)} for s,ts,rec in records[:limit]]
        return {'rows':rows,'next_cursor':rows[-1]['seq'] if rows else after,'has_more':len(records)>limit}
    def coverage(self,receiver_epoch,module_version):
        with self.db() as c:
            count,cursor,last,native=c.execute('SELECT record_count,cursor,last_received_ns,(SELECT MAX(id) FROM native_samples) FROM sentinel_state WHERE id=1').fetchone()
            bindings=list(self.config['bindings'])
            observed,bound=c.execute('SELECT COUNT(*),COALESCE(SUM(node IN ('+(','.join('?' for _ in bindings) or 'NULL')+')),0) FROM (SELECT DISTINCT node FROM sentinel_metric_heads)',bindings).fetchone()
            has_evidence=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evidence_revisions'").fetchone()
            revision=c.execute('SELECT COALESCE(MAX(revision),0) FROM evidence_revisions').fetchone()[0] if has_evidence else 0
            captured=time.time_ns()
            sources=self.evidence.snapshot(_connection=c,_now=captured)['sources'] if self.evidence.enabled else {source:None for source in evidence_sources.SOURCES}
            return {'schema_version':'1.0.0','receiver_epoch':receiver_epoch,'module_version':module_version,
                    'project_id':self.config['project_id'],'namespace':self.config['namespace'],'captured_ns':str(captured),
                    'ttl_seconds':self.config['ttl_seconds'],'configured_roster_count':len(self.config['roster']),
                    'configured_binding_count':len(self.config['bindings']),'retained_observation_count':count,
                    'observed_identity_count':observed,'bound_observed_identity_count':bound,
                    'observation_cursor':cursor,'native_sample_id':native,'last_received_ns':last,'evidence_revision':revision,
                    'domains':[evidence_sources.domain_summary(source,sources[source]) for source in evidence_sources.SOURCES]}
    def binding_state(self,receiver_epoch,module_version):
        """One bounded, current receiver frame; never an external owner attestation.

        The indexed generation guard and all rows below share one read snapshot.
        Sequence boundaries describe receipt order, not source emission time.
        """
        def safe(value,minimum=0):
            if type(value) is not int or not minimum<=value<=MAX_SAFE:
                raise ValueError('invalid revision')
            return value

        try:
            token(receiver_epoch); token(module_version)
            with self.db() as c:
                marker=c.execute("SELECT value FROM meta WHERE key='config'").fetchone()[0]
                if marker==config_epochs.MARKER:
                    generation,boundary,operation,config_digest,raw=c.execute('''
                        SELECT generation,start_seq,operation_id,config_digest,
                            CASE WHEN LENGTH(CAST(config_json AS BLOB))<=131072 THEN config_json END
                        FROM sentinel_config_epochs ORDER BY generation DESC LIMIT 1''').fetchone()
                    safe(generation,1); safe(boundary,1)
                    if not isinstance(operation,str) or not re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}',operation):
                        raise ValueError('invalid operation')
                    config=validate_config(json.loads(raw,object_pairs_hook=native_evidence.strict_object))
                else:
                    generation,boundary,operation,config_digest=0,0,None,marker
                    config=validate_config(self.config)
                if ((generation,boundary,operation,config_digest)!=self.config_epoch or
                        generation!=self.config_generation or digest(config)!=config_digest or
                        config_digest!=self.config_digest or digest(self.config)!=self.config_digest):
                    raise ValueError('active configuration mismatch')
                captured=decimal(str(time.time_ns()))
                cursor=safe(c.execute('SELECT cursor FROM sentinel_state WHERE id=1').fetchone()[0])
                pinned=c.execute("SELECT value FROM meta WHERE key='instance'").fetchone()
                instance=token(pinned[0]) if pinned else None
                roster=roster_index(config['roster']); bindings=[]; ttl=config['ttl_seconds']*10**9

                def metric(row,node,name,label=None):
                    seq,received,observed,identity,raw=row
                    safe(seq,1); decimal(received); decimal(observed)
                    if seq>cursor or raw is None: raise ValueError('invalid retained metric')
                    record=json.loads(raw,object_pairs_hook=native_evidence.strict_object)
                    token(record['instance'])
                    if (set(record)!={'kind','namespace','instance','observed_ns','name','value','data'} or
                            record['kind']!='metric' or record['namespace']!=config['namespace'] or
                            record['instance']!=instance or record['observed_ns']!=observed or
                            record['name']!=name or digest(record)!=identity):
                        raise ValueError('inconsistent retained metric')
                    data=record['data']; field=name.removeprefix(binding_state.PREFIX)
                    allowed=PRES if field=='presence' else ACT if field=='activity' else None
                    if (not isinstance(data,dict) or set(data)-{'node_id','label','runtime'} or
                            data.get('node_id')!=node or
                            (allowed is None and 'label' in data) or
                            (allowed is not None and data.get('label') not in allowed) or
                            (label is not None and data.get('label','')!=label)):
                        raise ValueError('invalid metric identity')
                    if 'runtime' in data: enum(data['runtime'],RUNTIME)
                    if record['value'] is not None:
                        decimal(record['value'])
                        if allowed is not None and record['value'] not in ('0','1'):
                            raise ValueError('invalid one-hot value')
                    sample={'seq':seq,'received_ns':received,'observed_ns':observed,
                            'instance':instance,'label':data.get('label'),'value':record['value'],
                            'runtime':data.get('runtime'),'received_under_current_config':seq>=boundary}
                    return record,sample

                for node,seat in sorted(config['bindings'].items()):
                    # At most ten valid gauge series per configured node. LIMIT detects
                    # corrupt excess without walking the unbounded historical inventory.
                    heads=c.execute('''SELECT h.name,h.label,h.observed_ns,h.first_seq,
                            r.seq,r.received_ns,r.observed_ns,r.identity,
                            CASE WHEN LENGTH(CAST(r.record AS BLOB))<=? THEN r.record END
                        FROM sentinel_admitted_heads h LEFT JOIN records r ON r.seq=h.seq
                        WHERE h.node=? ORDER BY h.name,h.label LIMIT 11''',
                        (binding_state.MAX_RECORD_BYTES,node)).fetchall()
                    if len(heads)>10: raise ValueError('metric series bound')
                    points=[]; samples={}; blocked={}; blockers={}
                    for name,label,observed,first,*row in heads:
                        if name not in GAUGES: raise ValueError('invalid metric field')
                        record,sample=metric(row,node,name,label)
                        safe(first,1)
                        if first>sample['seq'] or observed!=sample['observed_ns'] or not admitted(observed,sample['received_ns']):
                            raise ValueError('inconsistent admitted head')
                        points.append(record); samples[id(record)]=sample
                    for field in binding_state.FIELDS:
                        name=binding_state.PREFIX+field
                        row=c.execute('''SELECT seq,received_ns,observed_ns,identity,
                                CASE WHEN LENGTH(CAST(record AS BLOB))<=? THEN record END
                            FROM records INDEXED BY record_node_field
                            WHERE kind='metric' AND node=? AND name=? ORDER BY seq DESC LIMIT 1''',
                            (binding_state.MAX_RECORD_BYTES,node,name)).fetchone()
                        if row is None:
                            if any(point['name']==name for point in points): raise ValueError('missing latest metric')
                            continue
                        record,sample=metric(row,node,name)
                        if not admitted(record['observed_ns'],sample['received_ns']):
                            blocked[name]=(sample['seq'],record); blockers[name]=sample
                        elif not any(point['name']==name and point['data'].get('label')==record['data'].get('label')
                                     and int(point['observed_ns'])>=int(record['observed_ns']) for point in points):
                            raise ValueError('missing admitted head')
                    values=binding_state.reduce_seat(node,points,blocked,config['bindings'],roster,captured,ttl)
                    fields={}
                    for field in binding_state.FIELDS:
                        name=binding_state.PREFIX+field
                        view=binding_state.reduce_field(points,name,captured,ttl,name in blocked)
                        view['support']=[samples[id(point)] for point in view['support']]
                        view['blocker']=blockers.get(name)
                        view['suppressed_by_presence']=field=='activity' and values['presence']!='running'
                        view['value']=values[field]
                        fields[field]=view
                    bindings.append({**values,'declared_runtime':roster[seat]['runtime'],
                                     'observed':bool(points or blocked),'fields':fields})
                value={'schema_version':'1.0.0','receiver_epoch':receiver_epoch,'module_version':module_version,
                       'project_id':config['project_id'],'namespace':config['namespace'],
                       'captured_ns':captured,'observation_cursor':cursor,
                       'configuration':{'schema_version':config['version'],'generation':generation,
                           'digest':config_digest,'effective_from_seq':boundary,
                           'origin':'receiver_migration' if generation else 'startup_baseline',
                           'operation_id':operation,'ttl_seconds':config['ttl_seconds']},
                       'producer':{'state':'journal_pinned' if instance else 'absent',
                                   'instance':instance,'metric_source_boot':None},
                       'external_lineage':{'state':'unavailable','reason':'not_collected',
                           'declaration_digest':None,'source_map_digest':None,'owner_witness':None},
                       'bindings':bindings}
            if len(canon(value).encode())>binding_state.MAX_RESPONSE_BYTES:
                raise ValueError('binding response bound')
            return value
        except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError,RecursionError) as error:
            raise sqlite3.OperationalError('binding state unavailable') from error

    def snapshot(self,at=None,_connection=None):
        if _connection is None:
            with self.db() as c:
                return self.snapshot(at,c)
        c=_connection
        config_epochs.guard_generation(c,self.config_generation)
        high=c.execute('SELECT cursor FROM sentinel_state WHERE id=1').fetchone()[0]
        if at is not None and (type(at) is not int or not 0<=at<=high): raise ValueError('cursor beyond journal')
        cursor=high if at is None else at
        config=config_epochs.config_at(c,at,self.config)
        roster=roster_index(config['roster'])
        if at is None:
            when=str(time.time_ns())
            rs=c.execute('''SELECT r.seq,r.record FROM sentinel_admitted_heads h
                JOIN records r ON r.seq=h.seq ORDER BY h.node,h.name,h.label''').fetchall()
        else:
            receipt=c.execute('''SELECT received_ns FROM sentinel_receipt_highs
                WHERE seq<=? ORDER BY seq DESC LIMIT 1''',(cursor,)).fetchone()
            when=receipt[0] if receipt else '0'
            rs=c.execute('''SELECT r.seq,r.record FROM sentinel_admitted_heads h
                JOIN records r ON r.seq=(
                    SELECT w.seq FROM sentinel_admitted_winners w
                    WHERE w.node=h.node AND w.name=h.name AND w.label=h.label AND w.seq<=?
                    ORDER BY w.seq DESC LIMIT 1)
                WHERE h.first_seq<=? ORDER BY h.node,h.name,h.label''',(cursor,cursor)).fetchall()
        logs=c.execute("SELECT seq,record FROM records INDEXED BY record_log_seq WHERE seq<=? AND kind='log' ORDER BY seq DESC LIMIT 40",(cursor,)).fetchall()
        # Listed nodes and fields come from every received row, so rejected ones stay visible.
        nodes={}; ttl=config['ttl_seconds']*10**9; blocked={}
        for node,name in c.execute('SELECT DISTINCT node,name FROM sentinel_metric_heads WHERE first_seq<=? ORDER BY node,name',(cursor,)).fetchall():
            nodes.setdefault(node,[])
            # The latest INSERTED row decides: if it was ahead of its receipt the field is unknown.
            seq,received,observed,raw=c.execute('''SELECT seq,received_ns,observed_ns,record FROM records INDEXED BY record_node_field
                WHERE kind='metric' AND node=? AND name=? AND seq<=? ORDER BY seq DESC LIMIT 1''',(node,name,cursor)).fetchone()
            if not admitted(observed,received): blocked.setdefault(node,{})[name]=(seq,json.loads(raw))
        for seq,raw in rs:
            r=json.loads(raw); node=r['data']['node_id']
            if r['name'] not in blocked.get(node,{}): nodes[node].append(r)
        seats=[]; binding=config['bindings']
        for node,points in sorted(nodes.items()):
            seats.append(binding_state.reduce_seat(node,points,blocked.get(node,{}),binding,roster,when,ttl))
        return {'cursor':cursor,'high_watermark':high,'as_of_ns':when,'mode':'observed' if at is None else 'replay','history_completeness':'unknown','ttl_seconds':config['ttl_seconds'],'seats':seats,'recent':[{'seq':s,**json.loads(r)} for s,r in logs],'communication_available':False}

    def snapshot_v2(self,at=None):
        with self.db() as c:
            observation=self.snapshot(at,c)
            native=native_evidence.snapshot(c,observation,at is None)
        return {'schema_version':'2.0.0','observation':observation,'native':native}

def make_store(path,config,evidence_config=None,*,archive_directory=None,archive_interval=None,**options):
    if archive_directory is None:
        if archive_interval is not None:raise ValueError('archive maintenance requires an explicit migrated archive store')
        return Store(path,config,evidence_config,**options)
    try:from .tiered_archive import ArchiveStore
    except ImportError:from tiered_archive import ArchiveStore
    directory=Path(archive_directory).absolute()
    if Path(path).absolute()!=directory/'journal.sqlite3':raise ValueError('archive journal path differs from explicit store')
    return ArchiveStore(directory,config,evidence_config,archive_interval=archive_interval,**options)

def local_public_origin(value):
    """An explicit loopback HTTP publication origin, never a wildcard/proxy header."""
    match=re.fullmatch(r'http://(127\.0\.0\.1|localhost|\[::1\]):([0-9]{1,5})/?',value)
    if not match or not 1<=int(match[2])<=65535:raise argparse.ArgumentTypeError('public origin must be an explicit loopback HTTP origin with port (127.0.0.1, localhost or [::1])')
    number=int(match[2]);return 'http://'+match[1]+(':'+str(number) if number!=80 else '')

def validate_hook_directory(directory,config):
    if directory is not None:
        value=hook_capture.snapshot(directory,config['project_id'],config['namespace'],limit=1)
        if value['state']=='invalid' or value['reason'] in {'not_initialized','hooks_disabled'}:
            raise ValueError('invalid project-bound hook directory')

def server(store,port,unh_overlay=False,public_origin=None,live_entry=None,evidence_coordinator=None,hook_directory=None):
    validate_hook_directory(hook_directory,store.config)
    live_entry=live_entry or entry_ui.load_entry(ROOT/'web/live.html')
    # Pin packaged bytes so an in-place upgrade cannot mix generations under a running receiver.
    assets={}
    for route,(relative,_) in WEB_ROUTES.items():
        if route=='/': continue  # already pinned as the live entry
        try: assets[route]=(ROOT/'web'/relative).read_bytes()
        except OSError: pass
    hosts={f'127.0.0.1:{port}',f'localhost:{port}'}
    origins={None,f'http://127.0.0.1:{port}',f'http://localhost:{port}'}
    if public_origin is not None:
        # Validate programmatic callers as well as argparse. The canonical port80 form is explicit here.
        public_origin=local_public_origin(public_origin+':80' if re.fullmatch(r'http://(?:127\.0\.0\.1|localhost|\[::1\])',public_origin) else public_origin)
        hosts.add(urlsplit(public_origin).netloc);origins.add(public_origin)
    epoch=secrets.token_hex(8); streams=threading.BoundedSemaphore(MAX_STREAMS); tally=IntakeCounts(); module_version=store.status()['version']
    class Handler(BaseHTTPRequestHandler):
        def setup(self): super().setup(); self.connection.settimeout(10)
        def log_message(self,*a): pass
        def send(self,status,obj,ctype='application/json',mock_connections=False,overlay=False,entry=None):
            body=canon(obj).encode() if ctype=='application/json' else obj
            connect_src="'self' ws://127.0.0.1:* ws://localhost:*" if mock_connections else "'self'"
            overlay_script=' http://127.0.0.1:4788/overlay.js' if overlay else ''
            overlay_frame='; frame-src http://127.0.0.1:4788' if overlay else ''
            self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('Content-Security-Policy',f"default-src 'self'; script-src 'self'{overlay_script}; style-src 'self' 'unsafe-inline'; connect-src {connect_src}; img-src 'self' data:; frame-ancestors 'none'{overlay_frame}")
            if ctype.startswith('text/html'): self.send_header('Cross-Origin-Opener-Policy','same-origin')  # sever the opener
            if entry is not None:
                self.send_header('X-Sentinel-Entry-Source',entry.source)
                self.send_header('X-Sentinel-Entry-SHA256',entry.sha256)
                self.send_header('X-Sentinel-Rendered-SHA256',hashlib.sha256(body).hexdigest())
            self.end_headers(); self.wfile.write(body)
        def allowed(self): return self.headers.get('Host') in hosts and self.headers.get('Origin') in origins and self.headers.get('Sec-Fetch-Site') not in {'cross-site','same-site'}
        def events(self,v3=False):
            """Invalidation notices only: clients re-read snapshots. No per-client queue."""
            if not streams.acquire(blocking=False): return self.send(503,{'error':'stream capacity reached','code':'stream_capacity'})
            closed=None
            try:
                current=store.counters(True) if v3 else store.counters()  # failure before headers remains 503
                try:
                    self.send_response(200)
                    for name,value in (('Content-Type','text/event-stream'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer')): self.send_header(name,value)
                    self.end_headers()
                    sent=None; ping_due=time.monotonic()+PING_SECONDS
                    # selectors, not select(): descriptors above FD_SETSIZE must not end the stream.
                    closed=selectors.DefaultSelector(); closed.register(self.connection,selectors.EVENT_READ)
                    expires=time.monotonic()+STREAM_SECONDS  # checked between operations, not a hard deadline
                    while time.monotonic()<expires:
                        if current!=sent:
                            data=canon({'schema_version':'3.0.0' if v3 else '1.0.0','epoch':epoch,**current})
                            event_id=f"{epoch}.{current['observation_cursor']}.{current['native_sample_id']}"+(f".{current['evidence_revision']}" if v3 else '')
                            self.wfile.write(f"event: snapshot\nid: {event_id}\ndata: {data}\n\n".encode()); sent=current
                        if time.monotonic()>=ping_due:
                            # EventSource drops an event without a data line.
                            self.wfile.write(b'event: ping\ndata: {}\n\n'); ping_due=time.monotonic()+PING_SECONDS
                        # A client sends nothing after its request, so readable means it closed.
                        if closed.select(1): return
                        current=store.counters(True) if v3 else store.counters()
                except (OSError,sqlite3.Error): return  # headers are out; closing makes the client resync
            finally:
                if closed: closed.close()
                streams.release()
        def user_navigation(self):
            """A person following a link from another page: only the two documents, never data or assets."""
            return (urlsplit(self.path).path in {'/','/simulation.html'} and self.headers.get('Host') in hosts
                and self.headers.get('Origin') is None and self.headers.get('Sec-Fetch-Mode')=='navigate'
                and self.headers.get('Sec-Fetch-Dest')=='document' and self.headers.get('Sec-Fetch-User')=='?1')
        def do_GET(self):
            if not (self.allowed() or self.user_navigation()): return self.send(403,{'error':'local requests only'})
            p=urlsplit(self.path); q=parse_qs(p.query)
            try:
                if p.path in WEB_ROUTES:
                    ctype=WEB_ROUTES[p.path][1]
                    if p.path=='/':
                        return self.send(200,live_entry.render(store.config['project_id'],unh_overlay),ctype,overlay=unh_overlay,entry=live_entry)
                    body=assets.get(p.path)
                    if body is None: return self.send(503,{'error':'packaged UI unavailable'})
                    return self.send(200,body,ctype,mock_connections=p.path=='/simulation.html')
                if p.path=='/api/v2/events': return self.events()
                if p.path in {'/api/v4/tasks','/api/v4/task-history','/api/v4/metric-details','/api/v4/recovery','/api/v4/recovery-history','/api/v4/fleet','/api/v4/fleet-history'}:
                    store.check_generation()
                    recovery=p.path in {'/api/v4/recovery','/api/v4/recovery-history'}
                    selected=store.recovery if recovery else store.fleet if p.path.startswith('/api/v4/fleet') else store.tasks
                    if (p.path=='/api/v4/metric-details' and not store.capture_metric_details) or (p.path!='/api/v4/metric-details' and selected is None):
                        return self.send(404,{'error':'not configured'})
                    q=parse_qs(p.query,keep_blank_values=True,strict_parsing=True,max_num_fields=2)
                    snapshot=p.path in {'/api/v4/tasks','/api/v4/recovery','/api/v4/fleet'}
                    allowed={'at'} if snapshot else {'after','limit'}
                    if set(q)-allowed or any(len(v)!=1 or not re.fullmatch(r'0|[1-9][0-9]{0,15}',v[0]) for v in q.values()):raise ValueError()
                    if snapshot:value=selected.snapshot(int(q['at'][0]) if 'at' in q else None)
                    else:
                        reader=store.metric_details if p.path=='/api/v4/metric-details' else selected.history
                        value=reader(int(q.get('after',['0'])[0]),int(q.get('limit',['100'])[0]))
                    return self.send(200,value)
                if p.path=='/api/v4/archive':
                    if p.query:raise ValueError()
                    if not hasattr(store,'archive_status'):return self.send(404,{'error':'not configured'})
                    store.check_generation()
                    return self.send(200,store.archive_status())
                if p.path=='/api/v3/coverage':
                    if p.query:raise ValueError()
                    return self.send(200,store.coverage(epoch,module_version))
                if p.path=='/api/v3/binding-state':
                    if '?' in self.path:raise ValueError()
                    return self.send(200,store.binding_state(epoch,module_version))
                if p.path=='/api/v3/hooks':
                    if hook_directory is None:return self.send(404,{'error':'not found'})
                    q=parse_qs(p.query,keep_blank_values=True,strict_parsing=True,max_num_fields=2)
                    if set(q)-{'limit'} or ('limit' in q and (len(q['limit'])!=1 or not re.fullmatch(r'[1-9][0-9]{0,2}',q['limit'][0]))):raise ValueError()
                    limit=int(q['limit'][0]) if 'limit' in q else 100
                    if not 1<=limit<=250:raise ValueError()
                    value=hook_capture.snapshot(hook_directory,store.config['project_id'],store.config['namespace'],limit=limit)
                    return self.send(503 if value['state']=='invalid' or value['reason']=='not_initialized' else 200,value)
                if p.path in {'/api/v3/events','/api/v3/evidence'}:
                    if not store.evidence.enabled:return self.send(404,{'error':'not found'})
                    if p.path=='/api/v3/events':
                        if p.query:raise ValueError()
                        return self.events(True)
                    q=parse_qs(p.query,keep_blank_values=True)
                    if set(q)-{'at'} or ('at' in q and (len(q['at'])!=1 or not re.fullmatch(r'0|[1-9][0-9]{0,15}',q['at'][0]))):raise ValueError()
                    return self.send(200,store.evidence.snapshot(int(q['at'][0]) if 'at' in q else None))
                if p.path=='/api/v2/intake': return self.send(200,{'schema_version':'1.0.0','epoch':epoch,'since_ns':tally.since,'outcomes':tally.view()})
                if p.path=='/api/v1/status': return self.send(200,store.status())
                if p.path=='/api/v1/roster': return self.send(200,store.roster())
                if p.path in {'/api/v1/snapshot','/api/v2/snapshot'}:
                    at=int(q['at'][0]) if 'at' in q else None
                    if at is not None and at<0: raise ValueError()
                    return self.send(200,store.snapshot_v2(at) if p.path=='/api/v2/snapshot' else store.snapshot(at))
                if p.path=='/api/v1/history':
                    after=int(q.get('after',['0'])[0]); limit=int(q.get('limit',['100'])[0]);
                    if after<0 or not 1<=limit<=500: raise ValueError()
                    return self.send(200,store.history(after,limit))
                return self.send(404,{'error':'not found'})
            except (ValueError,OverflowError): return self.send(400,{'error':'invalid query'})
            except sqlite3.Error: return self.send(503,{'error':'journal unavailable'})
        def refuse(self,status,error,code,stage):
            self.send(status,{'error':error,'code':code,'stage':stage,'status':status,'retryable':status in RETRYABLE})
            tally.add(code,stage,status)  # only reached when the response was written
        def do_POST(self):
            if not self.allowed() or self.headers.get('Origin') is not None or self.headers.get('Sec-Fetch-Site') is not None: return self.refuse(403,'local exporter only','request_forbidden','guard')
            if self.path not in {'/v1/logs','/v1/metrics'}: return self.refuse(404,'unsupported OTLP signal','unsupported_signal','route')
            if self.headers.get_content_type()!='application/json' or self.headers.get('Content-Encoding','identity')!='identity' or self.headers.get('Transfer-Encoding'): return self.refuse(415,'OTLP JSON only','unsupported_media','headers')
            invalid='unsupported or malformed telemetry batch'
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=MAX_BODY: return self.refuse(413,'invalid batch length','invalid_length','headers')
                raw=self.rfile.read(size)
                try: payload=json.loads(raw)
                except (ValueError,RecursionError): raise native_evidence.Reject('malformed_json','parse') from None
                changed=store.ingest_payload(self.path.split('/')[-1],payload)
                self.send(200,{})
                return tally.add(*(('records_received','commit') if changed else ('no_record','validate')),200)
            except native_evidence.Reject as reason: return self.refuse(400,invalid,reason.code,reason.stage)
            except (ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError): return self.refuse(400,invalid,'invalid_batch','validate')
            except sqlite3.Error: return self.refuse(503,'journal unavailable','journal_unavailable','commit')
    httpd=ThreadingHTTPServer(('127.0.0.1',port),Handler); print(f'Sentinel http://127.0.0.1:{port}/',flush=True)
    print('Sentinel entry '+canon({'source':live_entry.source,'path':str(live_entry.path),'sha256':live_entry.sha256}),flush=True)
    coordinator=evidence_coordinator or evidence_sources.Coordinator(store.evidence,extra_jobs=store.collection_jobs())
    coordinator.start()
    try:httpd.serve_forever()
    finally:
        coordinator.close();httpd.server_close()

def main():
    os.umask(0o077); p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('init'); i.add_argument('--config',type=Path,required=True); i.add_argument('--namespace',required=True); i.add_argument('--ttl',type=int,default=90); i.add_argument('--project-id',required=True); i.add_argument('--title',required=True); i.add_argument('--roster',type=Path,required=True)
    b=sub.add_parser('bind'); b.add_argument('--config',type=Path,required=True); b.add_argument('--node',required=True); b.add_argument('--seat',required=True)
    s=sub.add_parser('serve'); s.add_argument('--config',type=Path,required=True); s.add_argument('--db',type=Path,required=True); s.add_argument('--port',type=int,default=8766); s.add_argument('--unh-overlay',action='store_true',help='Opt in to the shared loopback UNH overlay (4788) for this configured project; off by default')
    s.add_argument('--fleet-config',type=Path,help='Explicit rig topology and admitted resource catalogs; off by default')
    s.add_argument('--archive-directory',type=Path,help='Existing explicitly migrated archive store; --db must be its journal.sqlite3')
    s.add_argument('--archive-interval',type=int,help='Opt-in archive maintenance through the existing coordinator;5–600 seconds')
    s.add_argument('--task-config',type=Path,help='Explicit reviewed project task roots and source identity; off by default')
    s.add_argument('--metric-details',action='store_true',help='Retain pinned histogram and failure dimensions; daemon-wide metadata')
    s.add_argument('--recovery-config',type=Path,help='Explicit project-bound UNH receipts to retain; no service controls')
    s.add_argument('--recovery-interval',type=int,default=30,help='Recovery collection interval,5–600 seconds; effective only with --recovery-config')
    s.add_argument('--public-origin',type=local_public_origin,help='Explicit loopback HTTP origin for local port forwarding, e.g. http://127.0.0.1:8772; never trusts forwarded headers')
    s.add_argument('--web-entry',type=Path,help='Explicit project-owned HTML entry created by materialize-entry; assets remain packaged')
    s.add_argument('--evidence-config',type=Path,help='Explicit optional project-bound source configuration; absent means no source collection or v3 evidence/events (coverage remains available)')
    s.add_argument('--hook-dir',type=Path,help='Explicit initialized .sentinel directory for read-only /api/v3/hooks; does not install hooks or collect events')
    n=sub.add_parser('serve-namespaces',help='Serve 2–8 explicitly registered local namespaces with isolated journals')
    n.add_argument('--registry',type=Path,required=True,help='Closed namespace registry; no discovery or implicit default namespace')
    n.add_argument('--data-dir',type=Path,required=True,help='New or existing directory containing one journal per registered namespace')
    n.add_argument('--port',type=int,default=8766)
    w=sub.add_parser('materialize-entry',help='Create a project-owned live HTML entry without starting a server or enabling UNH')
    w.add_argument('--output',type=Path,required=True,help='New .html file in an existing project directory; never overwritten')
    r=sub.add_parser('inspect-recovery',help='Read explicitly configured UNH recovery evidence once; no server or service control')
    r.add_argument('--recovery-config',type=Path,required=True,help='Project-bound recovery configuration with explicit source files and service declarations')
    r.add_argument('--project-id',required=True,help='Expected exact UNH project identity; must match the recovery configuration')
    migration=sub.add_parser('config-migration',help='Preview, commit or reconcile an offline binding-only journal transition')
    actions=migration.add_subparsers(dest='migration_action',required=True)
    preview=actions.add_parser('preview',help='Read-only plan; never edits the current configuration or journal')
    preview.add_argument('--db',type=Path,required=True)
    preview.add_argument('--config',type=Path,required=True,help='Current active receiver configuration')
    preview.add_argument('--bindings',type=Path,required=True,help='JSON object containing the complete desired exported-ID to roster-seat mapping')
    preview.add_argument('--operation-dir',type=Path,required=True,help='New dedicated directory for the separate operational config and recovery artifacts')
    commit=actions.add_parser('commit',help='Apply an exact reviewed plan after all journal users have been stopped')
    commit.add_argument('--plan',type=Path,required=True)
    commit.add_argument('--offline',action='store_true',required=True,help='Attest that the receiver, exporter and all other journal readers/writers are stopped; does not stop them')
    reconcile=actions.add_parser('reconcile',help='Read-only operation and artifact reconciliation; commit retries recover incomplete preparation')
    reconcile.add_argument('--db',type=Path,required=True)
    reconcile.add_argument('--operation-id',required=True)
    reconcile.add_argument('--operation-dir',type=Path,help='Preparation hint when no operation has committed to the journal')
    rollback=actions.add_parser('rollback',help='Preview a compensating binding epoch; commit the resulting plan separately')
    rollback.add_argument('--db',type=Path,required=True)
    rollback.add_argument('--operation-id',required=True,help='Active operation whose bindings should be reversed')
    rollback.add_argument('--config',type=Path,required=True,help='Current operational configuration')
    rollback.add_argument('--operation-dir',type=Path,required=True,help='New directory for the inverse operation; never restores an old database')
    a=p.parse_args()
    if a.cmd=='init':
        token(a.namespace)
        if len(a.namespace)>128 or not 10<=a.ttl<=600: p.error('invalid namespace/TTL')
        a.config.parent.mkdir(parents=True,exist_ok=True)
        c=validate_config({'version':'1.1.0','project_id':a.project_id,'title':a.title,'namespace':a.namespace,'ttl_seconds':a.ttl,'bindings':{},'roster':json.loads(a.roster.read_text())})
        with a.config.open('x') as f: json.dump(c,f,indent=2)
    elif a.cmd=='bind':
        c=load_config(a.config); token(a.node); enum(a.seat,roster_index(c['roster']))
        if a.node in c['bindings'] or a.seat in c['bindings'].values(): p.error('binding already exists; inspect rather than overwrite')
        c['bindings'][a.node]=a.seat; tmp=a.config.with_suffix(a.config.suffix+'.new')
        with tmp.open('x') as f: json.dump(c,f,indent=2)
        tmp.replace(a.config)
    elif a.cmd=='config-migration':
        try:
            if a.migration_action=='preview':
                bindings=json.loads(a.bindings.read_text(),object_pairs_hook=native_evidence.strict_object)
                result=config_epochs.preview(a.db,a.config,bindings,a.operation_dir)
            elif a.migration_action=='commit':
                plan=json.loads(a.plan.read_text(),object_pairs_hook=native_evidence.strict_object)
                result=config_epochs.commit(plan,offline=a.offline)
            elif a.migration_action=='reconcile':
                result=config_epochs.reconcile(a.db,a.operation_id,operation_dir=a.operation_dir)
            else:
                result=config_epochs.rollback(a.db,a.operation_id,a.config,a.operation_dir)
            print(canon(result))
        except (OSError,ValueError,TypeError,sqlite3.Error) as error:
            p.error(str(error))
    elif a.cmd=='materialize-entry':
        try: print(canon(entry_ui.materialize_entry(ROOT/'web/live.html',a.output)))
        except (OSError,ValueError) as error: p.error(str(error))
    elif a.cmd=='inspect-recovery':
        if __package__:
            from . import recovery_evidence
        else:
            import recovery_evidence
        try:
            recovery_config=recovery_evidence.load_config(a.recovery_config,a.project_id)
            print(canon(recovery_evidence.collect(recovery_config)))
        except recovery_evidence.RecoveryEvidenceError:
            p.error('invalid project-bound recovery configuration')
    elif a.cmd=='serve-namespaces':
        if __package__:
            from . import namespaces
        else:
            import namespaces
        try:
            registry=namespaces.Registry(a.data_dir,namespaces.load_registry(a.registry))
            namespaces.serve(registry,a.port)
        except (OSError,ValueError,TypeError):
            p.error('invalid explicit namespace registry or data directory')
    else:
        try: live_entry=entry_ui.load_entry(ROOT/'web/live.html',a.web_entry)
        except (OSError,ValueError) as error: p.error(str(error))
        config=load_config(a.config)
        try:
            evidence_config=evidence_sources.validate_config(json.loads(a.evidence_config.read_text(),object_pairs_hook=native_evidence.strict_object),config['project_id']) if a.evidence_config else None
        except (OSError,ValueError,TypeError):p.error('invalid project-bound evidence configuration')
        try:validate_hook_directory(a.hook_dir,config)
        except (OSError,ValueError,TypeError):p.error('invalid project-bound hook directory')
        task_config=task_evidence.validate_config(json.loads(a.task_config.read_text(),object_pairs_hook=native_evidence.strict_object)) if a.task_config else None
        recovery_config=recovery_store.source.load_config(a.recovery_config,config['project_id']) if a.recovery_config else None
        fleet_config=fleet_evidence.validate_config(json.loads(a.fleet_config.read_text(),object_pairs_hook=native_evidence.strict_object),config['project_id']) if a.fleet_config else None
        a.db.parent.mkdir(parents=True,exist_ok=True); server(make_store(a.db,config,evidence_config,task_config=task_config,metric_details=a.metric_details,recovery_config=recovery_config,recovery_interval=a.recovery_interval,fleet_config=fleet_config,archive_directory=a.archive_directory,archive_interval=a.archive_interval),a.port,unh_overlay=a.unh_overlay,public_origin=a.public_origin,live_entry=live_entry,hook_directory=a.hook_dir)
if __name__=='__main__': main()
