"""Opt-in synthetic journal benchmark; never opens a production journal.

Run with --baseline pointing to the preserved pre-change sentinel.py and
--work-dir pointing to a NEW directory on a volume with at least 2 GiB free.
Default workload: 780,000 normalized metadata records, 64 observed nodes.
No provider, exporter, global configuration or live receiver actions occur.
"""
import argparse, hashlib, importlib.util, json, os, pathlib, socket, sqlite3
import statistics, subprocess, sys, time, urllib.request
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import sentinel as candidate

def load(path):
    spec=importlib.util.spec_from_file_location('sentinel_legacy_benchmark',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def config():
    roster=[{'seat':f'team{i//16}.seat{i}','team':f'team{i//16}','runtime':'codex'} for i in range(64)]
    return dict(version='1.1.0',project_id='synthetic-performance',title='Synthetic performance fixture',
                namespace='synthetic-performance',ttl_seconds=90,roster=roster,
                bindings={f'perf-node-{i:03}':row['seat'] for i,row in enumerate(roster)})

def row(i,base):
    frame=i//640;observed=base+frame*1000000
    if frame>1 and frame%13==0:observed=base+(frame-2)*1000000+17
    out=dict(namespace='synthetic-performance',instance='synthetic-instance',observed_ns=str(observed))
    if i%997==0:
        return dict(out,kind='log',name='openrig.queue.transition',value=None,
                    data={'transition_id':str(i),'label':'pending','boot_epoch':'synthetic-boot'})
    slot=i%10;data={'node_id':f'perf-node-{(i//10)%64:03}','runtime':'codex'}
    if slot<4:
        labels=sorted(candidate.ACT);name='openrig.seat.activity';data['label']=labels[slot]
        value='1' if data['label']==('idle' if frame%7==0 else 'working') else '0'
    elif slot<9:
        labels=sorted(candidate.PRES);name='openrig.seat.presence';data['label']=labels[slot-4]
        value='1' if data['label']==('stopped' if frame%11==0 else 'running') else '0'
    else:name='openrig.seat.needs_input';value='1' if frame%7==0 else '0'
    return dict(out,kind='metric',name=name,value=None if frame%19==0 else value,data=data)

def timings(fn,n=5):
    fn() # Warm each query independently; no cold-cache or sustained-load claim.
    elapsed=[]
    for _ in range(n):
        start=time.perf_counter();fn();elapsed.append(time.perf_counter()-start)
    return dict(samples_seconds=elapsed,median_seconds=statistics.median(elapsed),max_seconds=max(elapsed))

def file_digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def status_observations(status):
    # Package markers may change across releases; every observation field must match.
    values=dict(status);version=values.pop('version')
    assert isinstance(version,str) and version,'Missing package version'
    return values

def journal_digest(c):
    digest=hashlib.sha256()
    for values in c.execute('SELECT * FROM records ORDER BY seq'):
        digest.update(candidate.canon(values).encode());digest.update(b'\n')
    return digest.hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--baseline',type=pathlib.Path,required=True)
    parser.add_argument('--work-dir',type=pathlib.Path,required=True);parser.add_argument('--rows',type=int,default=780000)
    args=parser.parse_args();assert args.rows>=1000 and args.rows<=2000000
    args.work_dir.mkdir(parents=True,exist_ok=False);os.environ['TMPDIR']=os.environ['SQLITE_TMPDIR']=str(args.work_dir)
    old=load(args.baseline);cfg=config();path=args.work_dir/'synthetic.sqlite';legacy=old.Store(path,cfg)
    base=1700000000000000000;now=base+(args.rows//640+1)*1000000+3000000000
    report={'scope':'Synthetic64-node metadata only; warm sequential queries, baseline first; no production query or runtime activity proof',
            'rows':args.rows,'nodes':64,'baseline_sha256':file_digest(args.baseline),
            'candidate_sha256':file_digest(ROOT/'tools/sentinel.py'),'python':sys.version,'sqlite':sqlite3.sqlite_version}
    start=time.perf_counter();c=sqlite3.connect(path)
    c.execute("INSERT INTO meta VALUES('instance','synthetic-instance')")
    for offset in range(0,args.rows,10000):
        batch=[]
        for i in range(offset,min(offset+10000,args.rows)):
            r=row(i,base);d=r['data'];frame=i//640;received=base+(frame-2 if frame>1 and frame%17==0 else frame)*1000000
            batch.append((candidate.digest(r),str(received),candidate.canon(r),r['kind'],d.get('node_id'),r['name'],d.get('label',''),r['observed_ns']))
        c.executemany('INSERT INTO records(identity,received_ns,record,kind,node,name,label,observed_ns) VALUES(?,?,?,?,?,?,?,?)',batch);c.commit()
        if offset%200000==0:print(json.dumps({'phase':'generate','rows':min(offset+10000,args.rows)}),flush=True)
    c.execute('PRAGMA wal_checkpoint(TRUNCATE)');report['generation_seconds']=time.perf_counter()-start
    report['legacy_db_bytes']=path.stat().st_size;report['journal_digest_before']=journal_digest(c);c.close()
    cursors=[0,1,args.rows//2,args.rows-1,args.rows]
    with patch.object(old.time,'time_ns',return_value=now):
        expected={at:legacy.snapshot(at) for at in cursors};expected_live=legacy.snapshot();expected_status=legacy.status()
        report['baseline_version']=expected_status['version']
        report['baseline_status']=timings(legacy.status,3)
        report['baseline_snapshot']=timings(legacy.snapshot,3)
        report['baseline_replay']=timings(lambda:legacy.snapshot(args.rows//2),3)
    print(json.dumps({'phase':'baseline_complete','status':report['baseline_status']['median_seconds'],'snapshot':report['baseline_snapshot']['median_seconds']}),flush=True)
    start=time.perf_counter();store=candidate.Store(path,cfg);report['migration_seconds']=time.perf_counter()-start
    with store.db() as c:report['journal_digest_after']=journal_digest(c)
    assert report['journal_digest_before']==report['journal_digest_after'],'Migration changed journal rows'
    with patch.object(candidate.time,'time_ns',return_value=now):
        current_status=store.status();report['candidate_version']=current_status['version']
        assert status_observations(current_status)==status_observations(expected_status) and store.snapshot()==expected_live
        for at in cursors:assert store.snapshot(at)==expected[at],f'Replay mismatch at {at}'
        report['candidate_status']=timings(store.status)
        report['candidate_snapshot']=timings(store.snapshot)
        report['candidate_replay']=timings(lambda:store.snapshot(args.rows//2))
        report['candidate_early_replay']=timings(lambda:store.snapshot(1))
        batch=[row(i,base) for i in range(args.rows,args.rows+640)]
        start=time.perf_counter();store.ingest(batch);report['ingest_640_seconds']=time.perf_counter()-start
        assert status_observations(store.status())==status_observations(legacy.status()) and store.snapshot()==legacy.snapshot()
    with store.db() as c:
        report['projection_rows']={name:c.execute('SELECT COUNT(*) FROM '+name).fetchone()[0] for name in ['sentinel_metric_heads','sentinel_metric_winners','sentinel_receipt_highs']}
        report['log_query_plan']=c.execute("EXPLAIN QUERY PLAN SELECT seq,record FROM records INDEXED BY record_log_seq WHERE seq<=? AND kind='log' ORDER BY seq DESC LIMIT 40",(args.rows,)).fetchall()
        report['replay_query_plan']=c.execute('''EXPLAIN QUERY PLAN SELECT r.seq,r.record FROM sentinel_metric_heads h
            JOIN records r ON r.seq=(SELECT w.seq FROM sentinel_metric_winners w
                WHERE w.node=h.node AND w.name=h.name AND w.label=h.label AND w.seq<=? ORDER BY w.seq DESC LIMIT 1)
            WHERE h.first_seq<=? ORDER BY h.node,h.name,h.label''',(args.rows//2,args.rows//2)).fetchall()
        c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    report['migrated_db_bytes']=path.stat().st_size
    conf=args.work_dir/'config.json';conf.write_text(json.dumps(cfg));sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
    proc=subprocess.Popen([sys.executable,str(ROOT/'tools/sentinel.py'),'serve','--config',str(conf),'--db',str(path),'--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        assert b'Sentinel' in proc.stdout.readline()
        def get(route):
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/'+route,timeout=3) as response:return json.load(response)
        report['http_status']=timings(lambda:get('status'))
        report['http_snapshot']=timings(lambda:get('snapshot'))
    finally:proc.terminate();proc.communicate(timeout=5)
    report['parity_cursors']=cursors;report['all_parity_checks_passed']=True
    report['within_one_second_budget']=all(report[k]['max_seconds']<1 for k in ['candidate_status','candidate_snapshot','candidate_replay','candidate_early_replay','http_status','http_snapshot'])
    report['representative_row_count']=args.rows>=780000
    report['source_unchanged']=report['candidate_sha256']==file_digest(ROOT/'tools/sentinel.py')
    assert report['within_one_second_budget'] and report['source_unchanged']
    out=args.work_dir/'performance.json';out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'phase':'complete','report':str(out),'status_median':report['candidate_status']['median_seconds'],'snapshot_median':report['candidate_snapshot']['median_seconds'],'replay_median':report['candidate_replay']['median_seconds'],'migration_seconds':report['migration_seconds'],'http_status_max':report['http_status']['max_seconds'],'http_snapshot_max':report['http_snapshot']['max_seconds'],'db_bytes':report['migrated_db_bytes']}),flush=True)
if __name__=='__main__':main()
