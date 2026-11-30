"""Strict opt-in metadata snapshots from reviewed OpenRig native read APIs.

This is an additive projection. Original observations/configuration remain v1.
No native bodies, paths, explanations, owner joins or acceptance inference.
"""
import json, re

SCOPE='sentinel.openrig.native'
NAME='sentinel.native.snapshot'
MAX_NATIVE_BYTES=128*1024
TOKEN=re.compile(r'^[A-Za-z0-9._:-]{1,256}$')
DEC=re.compile(r'^(0|[1-9][0-9]{0,19})$')
HASH=re.compile(r'^[a-f0-9]{64}$')
ID_HASH=re.compile(r'^[a-f0-9]{32}$')
STATES={'available','partial','unavailable','unsupported'}
REASONS={'retained_outbox_window','native_health_coverage','native_mission_index','source_unavailable','source_invalid','response_too_large','unsupported_source_version','rig_scope_mismatch','source_boot_changed','mission_scope_unverified'}
DELIVERY={'pending','sending','delivered','failed','indeterminate','retained','retired'}

class Reject(ValueError):
    """A fixed, safe intake rejection reason. Never carries submitted values."""
    def __init__(self,code,stage='validate'):
        super().__init__(code);self.code=code;self.stage=stage

def obj(value,keys):
    if not isinstance(value,dict) or set(value)!=set(keys.split()): raise ValueError('invalid native object fields')
    return value

def text(value,pattern=TOKEN):
    if not isinstance(value,str) or not pattern.fullmatch(value): raise ValueError('invalid native metadata token')
    return value

def choice(value,choices):
    if not isinstance(value,str) or value not in choices: raise ValueError('invalid native enum')
    return value

def number(value,maximum=10000):
    if type(value) is not int or not 0<=value<=maximum: raise ValueError('invalid native count')
    return value

def boolean(value):
    if type(value) is not bool: raise ValueError('invalid native boolean')
    return value

def nano(value):
    if value is not None and (not isinstance(value,str) or not DEC.fullmatch(value) or int(value)>18446744073709551615): raise ValueError('invalid native timestamp')
    return value

def rows(value,maximum=100):
    if not isinstance(value,list) or len(value)>maximum: raise ValueError('invalid native list')
    return value

def domain(value,keys):
    obj(value,'state reason '+keys);choice(value['state'],STATES);choice(value['reason'],REASONS)
    return value

def validate_payload(p):
    obj(p,'schema_version config_digest source_version source_boot observed_ns transport health missions')
    choice(p['schema_version'],{'1.0.0'});text(p['config_digest'],HASH);text(p['source_version']);nano(p['observed_ns'])
    if p['observed_ns'] is None: raise ValueError('missing native observation time')
    if p['source_boot'] is not None:text(p['source_boot'])
    t=domain(p['transport'],'truncated rows');boolean(t['truncated']);ids=set()
    for r in rows(t['rows']):
        obj(r,'id from_address to_address recorded_ns delivery_ns state')
        for key in ['id','from_address','to_address']:text(r[key],ID_HASH)
        if r['id'] in ids:raise ValueError('duplicate native transport identity')
        ids.add(r['id']);nano(r['recorded_ns']);nano(r['delivery_ns']);choice(r['state'],DELIVERY)
        if r['delivery_ns'] is not None and r['recorded_ns'] is not None and int(r['delivery_ns'])<int(r['recorded_ns']):raise ValueError('invalid delivery time order')
    h=domain(p['health'],'scope coverage_scope evaluated_ns source_evaluated_ns truncated coverage rows');choice(h['scope'],{'rig'});choice(h['coverage_scope'],{'source_global'});nano(h['source_evaluated_ns']);boolean(h['truncated']);ids=set()
    if h['evaluated_ns'] is not None:raise ValueError('rig assessment is unavailable')
    for c in rows(h['coverage'],32):
        obj(c,'source evaluated_ns partial unavailable');text(c['source']);nano(c['evaluated_ns']);boolean(c['partial']);boolean(c['unavailable'])
    for r in rows(h['rows']):
        obj(r,'id detector category severity status started_ns last_ns freshness');text(r['id'],ID_HASH);text(r['detector'])
        if r['id'] in ids:raise ValueError('duplicate native health identity')
        ids.add(r['id']);choice(r['category'],{'behavioral','process','governance','epistemic','context'});choice(r['severity'],{'info','warning','critical'});choice(r['status'],{'active','cleared','indeterminate'});choice(r['freshness'],{'fresh','stale','unknown'});nano(r['started_ns']);nano(r['last_ns'])
        if r['started_ns'] is not None and r['last_ns'] is not None and int(r['started_ns'])>int(r['last_ns']):raise ValueError('invalid health time order')
    m=domain(p['missions'],'declared_total indexed_count rows');number(m['declared_total'],128);number(m['indexed_count'],128);ids=set()
    for r in rows(m['rows'],128):
        obj(r,'id authored_status readiness');text(r['id'])
        if r['id'] in ids:raise ValueError('duplicate native mission identity')
        ids.add(r['id'])
        if r['authored_status'] is not None:choice(r['authored_status'],{'active','complete','planned','blocked','unknown'})
        if r['readiness'] is not None:choice(r['readiness'],{'ready','not-ready','indeterminate','unknown'})
    if len(m['rows'])!=m['indexed_count'] or m['indexed_count']>m['declared_total']:raise ValueError('native mission count mismatch')
    for d in (t,h,m):
        if d['state'] in {'unavailable','unsupported'} and d['rows']:raise ValueError('unavailable source cannot claim native rows')
    return p

def strict_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('duplicate native JSON field')
        result[key]=value
    return result

def normalize_log(log,instance,namespace):
    obj(log,'body observedTimeUnixNano attributes')
    if log['body']!={'stringValue':NAME}:raise ValueError('unsupported native log')
    attrs=log['attributes']
    if not isinstance(attrs,list) or len(attrs)!=1:raise ValueError('invalid native attributes')
    a=attrs[0];obj(a,'key value');obj(a['value'],'stringValue')
    if a['key']!='sentinel.native.payload':raise ValueError('unsupported native attribute')
    raw=a['value']['stringValue']
    if not isinstance(raw,str) or len(raw.encode())>MAX_NATIVE_BYTES:raise ValueError('native payload too large')
    p=validate_payload(json.loads(raw,object_pairs_hook=strict_object));nano(log['observedTimeUnixNano'])
    if log['observedTimeUnixNano']!=p['observed_ns']:raise ValueError('native observation time mismatch')
    return {'kind':'native','namespace':namespace,'instance':instance,'observed_ns':p['observed_ns'],'name':NAME,'value':None,'data':p}

def initialize(c):
    c.execute('CREATE TABLE IF NOT EXISTS native_samples (id INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE NOT NULL, received_ns TEXT NOT NULL, observed_ns TEXT NOT NULL, after_observation_seq INTEGER NOT NULL, admission TEXT NOT NULL, record TEXT NOT NULL)')
    c.execute('CREATE INDEX IF NOT EXISTS native_sample_time ON native_samples(observed_ns,received_ns)')
    c.execute('CREATE TABLE IF NOT EXISTS native_epochs (boot TEXT PRIMARY KEY, highwater_ns TEXT)')

def ingest(c,row,received,digest,canon):
    p=validate_payload(row['data']);identity=digest(row)
    if c.execute('SELECT 1 FROM native_samples WHERE identity=?',(identity,)).fetchone():return
    prior=c.execute("SELECT value FROM meta WHERE key='native_config'").fetchone()
    if prior and prior[0]!=p['config_digest']:raise Reject('native_config_changed','commit')
    c.execute("INSERT OR IGNORE INTO meta VALUES('native_config',?)",(p['config_digest'],))
    anchor=c.execute('SELECT COALESCE(MAX(seq),0) FROM records').fetchone()[0]
    active=c.execute("SELECT value FROM meta WHERE key='native_boot'").fetchone()
    boot=p['source_boot'];observed=int(p['observed_ns']);admission='current'
    if boot is None:admission='unknown_boot'
    else:
        epoch=c.execute('SELECT highwater_ns FROM native_epochs WHERE boot=?',(boot,)).fetchone()
        retired=bool(epoch and active and active[0]!=boot)
        if retired:admission='retired_boot'
        else:
            if epoch is None:
                c.execute('INSERT INTO native_epochs VALUES(?,NULL)',(boot,))
                if active:admission='boot_changed'
                c.execute("INSERT OR REPLACE INTO meta VALUES('native_boot',?)",(boot,))
            high=epoch[0] if epoch else None
            if observed>int(received):admission='future_clock'
            elif high is not None and observed<int(high):admission='clock_regression'
            else:c.execute('UPDATE native_epochs SET highwater_ns=? WHERE boot=?',(p['observed_ns'],boot))
    c.execute('INSERT INTO native_samples(identity,received_ns,observed_ns,after_observation_seq,admission,record) VALUES(?,?,?,?,?,?)',(identity,received,row['observed_ns'],anchor,admission,canon(row)))

def snapshot(c,observation,live):
    when=observation['as_of_ns'];where='' if live else 'WHERE after_observation_seq<? AND (LENGTH(received_ns)<LENGTH(?) OR (LENGTH(received_ns)=LENGTH(?) AND received_ns<=?))'
    args=() if live else (observation['cursor'],when,when,when)
    row=c.execute('SELECT id,received_ns,observed_ns,admission,record FROM native_samples '+where+' ORDER BY id DESC LIMIT 1',args).fetchone()
    if row is None:return {'state':'waiting','sample_id':None,'received_ns':None,'admission':None,'payload':None}
    identity,received,observed,admission,raw=row;p=json.loads(raw)['data'];fresh=admission in {'current','boot_changed'} and 0<=int(when)-int(observed)<=observation['ttl_seconds']*10**9
    return {'state':'fresh' if fresh else 'stale','sample_id':identity,'received_ns':received,'admission':admission,'payload':p}
