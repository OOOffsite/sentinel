import json, pathlib, sys, tempfile, time, unittest, subprocess, socket, urllib.request, urllib.error, sqlite3
from unittest.mock import patch
import json, pathlib, sys, tempfile, time, unittest, subprocess, socket, urllib.request, urllib.error, urllib.parse
from html.parser import HTMLParser
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'));import sentinel as s
from jsonschema import Draft202012Validator
ROOT=s.ROOT
NAMESPACE='atlas-test'; INSTANCE='test-instance'; NODE='test-node'; CFG={'version':'1.1.0','project_id':'test-project','title':'Test Project','roster':[{'seat':'platform.lead','team':'platform','runtime':'codex'}],'namespace':NAMESPACE,'ttl_seconds':90,'bindings':{NODE:'platform.lead'}}
def kv(k,v):return {'key':k,'value':{'stringValue':v}}
def envelope(signal,entries,instance=INSTANCE):
    metrics=signal=='metrics'; suffix='Metrics' if metrics else 'Logs'; scope={'name':'openrig.telemetry.metrics' if metrics else 'openrig.telemetry.queue_transitions','version':'1'}
    return {'resource'+suffix:[{'resource':{'attributes':[kv('service.name','openrig-telemetry-exporter'),kv('openrig.source.namespace',NAMESPACE),kv('service.instance.id',instance)]},'scope'+suffix:[{'scope':scope,'metrics' if metrics else 'logRecords':entries}]}]}
def sample(t,activity='working',presence='running',stale=False):
    ms=[]
    for n,k,states,val in [('activity','state',s.ACT,activity),('presence','status',s.PRES,presence)]:
        pts=[{'attributes':[kv('openrig.seat.node_id',NODE),kv('openrig.seat.'+k,st),kv('openrig.seat.runtime','codex'),kv('private.prompt','SHOULD_NOT_STORE')],'timeUnixNano':str(t),**({'flags':1} if stale else {'asInt':'1' if st==val else '0'})} for st in sorted(states)]
        ms.append({'name':'openrig.seat.'+n,'gauge':{'dataPoints':pts}})
    return envelope('metrics',ms)
def log(t):return envelope('logs',[{'body':{'stringValue':'openrig.queue.transition'},'observedTimeUnixNano':str(t),'attributes':[kv('openrig.transition.id','9223372036854775807'),kv('openrig.queue.state','pending'),kv('openrig.source.boot_epoch','test-boot')]}])
def validate(name,x):Draft202012Validator(json.loads((ROOT/'contracts'/f'{name}.schema.json').read_text())).validate(x)
class Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.tmp.name);self.db=s.Store(self.path/'db.sqlite',CFG)
    def tearDown(self):self.tmp.cleanup()
    def test_contracts(self):
        for p in (ROOT/'contracts').glob('*.schema.json'):Draft202012Validator.check_schema(json.loads(p.read_text()))
        validate('module-manifest',json.loads((ROOT/'module.json').read_text()));validate('module-config',CFG)
    def test_ingest_replay_ttl(self):
        t=time.time_ns()-1000000;rows=s.norm('metrics',sample(t),NAMESPACE)
        for r in rows:validate('observation',r)
        self.db.ingest(rows);self.db.ingest(rows);self.assertEqual(self.db.status()['record_count'],9)
        first=self.db.status()['cursor'];snap=self.db.snapshot();validate('snapshot',snap);self.assertEqual(snap['seats'][0]['activity'],'working');self.assertEqual(snap['seats'][0]['needs_input'],'unknown')
        self.db.ingest(s.norm('metrics',sample(time.time_ns()-1000000,activity='idle',presence='stopped'),NAMESPACE));self.assertEqual(self.db.snapshot()['seats'][0]['activity'],'unknown');self.assertEqual(self.db.snapshot(first)['seats'][0]['activity'],'working')
        self.db.ingest(s.norm('metrics',sample(time.time_ns()-1000000,stale=True),NAMESPACE));self.assertEqual(self.db.snapshot()['seats'][0]['presence'],'unknown')
        h=self.db.history(0,500);validate('history',h);self.assertNotIn('SHOULD_NOT_STORE',json.dumps(h));validate('status',self.db.status())
        self.assertEqual(s.Store(self.path/'db.sqlite',CFG).status()['record_count'],27)
    def test_late_and_ttl(self):
        t=time.time_ns()-100000000000;self.db.ingest(s.norm('metrics',sample(t),NAMESPACE));self.assertEqual(self.db.snapshot()['seats'][0]['presence'],'unknown')
        now=time.time_ns()-1000000;self.db.ingest(s.norm('metrics',sample(now,activity='idle'),NAMESPACE));self.db.ingest(s.norm('metrics',sample(now-1,activity='working'),NAMESPACE));self.assertEqual(self.db.snapshot()['seats'][0]['activity'],'idle')
    def test_logs_and_instance(self):
        rows=s.norm('logs',log(time.time_ns()),NAMESPACE);self.db.ingest(rows);self.assertEqual(self.db.snapshot()['recent'][0]['data']['transition_id'],'9223372036854775807');bad=[dict(rows[0],instance='different')];self.assertRaises(ValueError,self.db.ingest,bad);self.assertEqual(self.db.status()['record_count'],1)
        self.assertRaises(ValueError,s.Store,self.path/'db.sqlite',dict(CFG,ttl_seconds=100))
    def test_http(self):
        conf=self.path/'cfg.json';conf.write_text(json.dumps(CFG));sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();base=f'http://127.0.0.1:{port}'
        proc=subprocess.Popen([sys.executable,str(ROOT/'tools/sentinel.py'),'serve','--config',str(conf),'--db',str(self.path/'http.sqlite'),'--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            self.assertIn(b'Sentinel',proc.stdout.readline());
            def post(obj,headers={}):return urllib.request.urlopen(urllib.request.Request(base+'/v1/metrics',data=json.dumps(obj).encode(),headers={'Content-Type':'application/json',**headers}),timeout=5)
            with post(sample(time.time_ns()-1000000)) as r:self.assertEqual(r.status,200)
            with urllib.request.urlopen(base+'/api/v1/snapshot') as r:validate('snapshot',json.load(r))
            with self.assertRaises(urllib.error.HTTPError) as cm:post(sample(time.time_ns()),{'Origin':'https://other.example'})
            self.assertEqual(cm.exception.code,403)
            with self.assertRaises(urllib.error.HTTPError) as cm:post({'invalid':[]})
            self.assertEqual(cm.exception.code,400)
            class Assets(HTMLParser):
                def __init__(self):super().__init__();self.urls=[]
                def handle_starttag(self,tag,attrs):
                    a=dict(attrs)
                    if tag=='script' and a.get('src'):self.urls.append(a['src'])
                    if tag=='link' and a.get('rel')=='stylesheet':self.urls.append(a['href'])
            requested=set()
            for page in ['/', '/simulation.html']:
                with urllib.request.urlopen(base+page) as r:
                    self.assertEqual(r.headers.get_content_type(),'text/html')
                    self.assertIn("script-src 'self';",r.headers['Content-Security-Policy'])
                    self.assertEqual('ws://127.0.0.1:*' in r.headers['Content-Security-Policy'],page=='/simulation.html')
                    parser=Assets();parser.feed(r.read().decode())
                self.assertTrue(parser.urls,'Page must load its packaged component assets')
                for relative in parser.urls:
                    url=urllib.parse.urljoin(base+page,relative)
                    self.assertTrue(url.startswith(base+'/assets/'))
                    with urllib.request.urlopen(url) as r:
                        expected='text/css' if url.endswith('.css') else 'text/javascript'
                        self.assertEqual(r.headers.get_content_type(),expected)
                        self.assertEqual(r.headers['X-Content-Type-Options'],'nosniff')
                        self.assertGreater(len(r.read()),0)
                    requested.add(urllib.parse.urlsplit(url).path)
            self.assertIn('/assets/sentinel.css',requested)
            # ESM imports are not HTML tags; verify the shared renderer directly.
            with urllib.request.urlopen(base+'/assets/sentinel-elements.js') as r:
                self.assertEqual(r.headers.get_content_type(),'text/javascript')
                self.assertGreater(len(r.read()),0)
            with urllib.request.urlopen(base+'/assets/simulation-model.js') as r:
                self.assertEqual(r.headers.get_content_type(),'text/javascript')
                self.assertGreater(len(r.read()),0)
            # No directory browsing, generic source serving, or decoded traversal.
            for path in ['/assets/', '/assets/missing.js', '/tools/sentinel.py', '/module.json',
                         '/assets/../tools/sentinel.py', '/assets/%2e%2e/tools/sentinel.py',
                         '/assets%2fsentinel-elements.js', '/assets/sentinel-elements.js/extra']:
                with self.subTest(path=path),self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(base+path)
                self.assertEqual(cm.exception.code,404)
            for headers in [{'Origin':'https://other.example'}, {'Host':'other.example'}, {'Sec-Fetch-Site':'cross-site'}]:
                with self.subTest(headers=headers),self.assertRaises(urllib.error.HTTPError) as cm:
                    urllib.request.urlopen(urllib.request.Request(base+'/assets/sentinel-elements.js',headers=headers))
                self.assertEqual(cm.exception.code,403)
        finally:proc.terminate();proc.communicate(timeout=5)
    def point(self,observed,value='1',runtime='codex'):
        return dict(kind='metric',namespace=NAMESPACE,instance=INSTANCE,
                    observed_ns=str(observed),name='openrig.seat.needs_input',value=value,
                    data={'node_id':NODE,'runtime':runtime})
    def test_source_uint64_order_and_equal_timestamp_replacement(self):
        maximum=18446744073709551615
        entries=[(9,'1','codex'),(10,'0','pi'),(8,'1','terminal'),
                 (maximum,'1','codex'),(9223372036854775808,'0','pi'),
                 (maximum,'0','terminal'),(maximum,None,'omp')]
        expected=[('9','codex'),('10','pi'),('10','pi'),
                  (str(maximum),'codex'),(str(maximum),'codex'),
                  (str(maximum),'terminal'),(str(maximum),'omp')]
        cursors=[]
        for row,want in zip(entries,expected):
            with patch.object(s.time,'time_ns',return_value=maximum):
                self.db.ingest([self.point(*row)])
                snap=self.db.snapshot()
            self.assertEqual((snap['seats'][0]['sample_ns'],snap['seats'][0]['runtime']),want)
            cursors.append(snap['cursor'])
        self.assertEqual(snap['seats'][0]['needs_input'],'unknown')
        for cursor,want in zip(cursors,expected):
            replay=self.db.snapshot(cursor)
            self.assertEqual((replay['seats'][0]['sample_ns'],replay['seats'][0]['runtime']),want)
        self.assertEqual(self.db.snapshot(cursors[-2])['seats'][0]['needs_input'],'no')
    def test_receipt_text_max_clock_regression_and_dedupe_holes(self):
        for observed,received in [(0,9),(1,10),(2,8)]:
            with patch.object(s.time,'time_ns',return_value=received):self.db.ingest([self.point(observed)])
        with patch.object(s.time,'time_ns',return_value=100):self.db.ingest([self.point(2)])
        self.assertEqual(self.db.status()['record_count'],3)
        self.assertEqual(self.db.status()['cursor'],3)
        self.assertEqual(self.db.status()['last_received_ns'],'9')
        with patch.object(s.time,'time_ns',return_value=7):self.db.ingest([self.point(3)])
        self.assertEqual(self.db.status()['cursor'],5)
        self.assertEqual(self.db.status()['record_count'],4)
        for cursor in range(1,6):self.assertEqual(self.db.snapshot(cursor)['as_of_ns'],'9')
        self.assertEqual(self.db.snapshot(4)['seats'][0]['sample_ns'],'2')
        self.assertEqual(self.db.snapshot(0)['seats'],[])
        self.assertEqual(self.db.snapshot(0)['as_of_ns'],'0')
        self.assertRaises(ValueError,self.db.snapshot,6)
    def test_failed_batch_rolls_back_all_projections(self):
        self.db.ingest([self.point(1)])
        before=self.db.status();history=self.db.history(0,100)
        self.assertRaises(ValueError,self.db.ingest,[self.point(2),dict(self.point(3),instance='other')])
        self.assertEqual(self.db.status(),before)
        self.assertEqual(self.db.history(0,100),history)
        self.assertEqual(self.db.snapshot()['seats'][0]['sample_ns'],'1')
    def test_legacy_migration_preserves_records_and_accepts_old_writer(self):
        path=self.path/'legacy.sqlite'
        with sqlite3.connect(path) as c:
            c.executescript("""CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE records(seq INTEGER PRIMARY KEY AUTOINCREMENT,identity TEXT UNIQUE NOT NULL,
                    received_ns TEXT NOT NULL,record TEXT NOT NULL,kind TEXT NOT NULL,node TEXT,
                    name TEXT NOT NULL,label TEXT NOT NULL,observed_ns TEXT NOT NULL);""")
            c.executemany('INSERT INTO meta VALUES(?,?)',[('config',s.digest(CFG)),('instance',INSTANCE)])
            for i,t in enumerate([9,10,8,10]):
                row=self.point(t,str(i%2),'pi' if i==3 else 'codex');d=row['data']
                c.execute('INSERT INTO records(identity,received_ns,record,kind,node,name,label,observed_ns) VALUES(?,?,?,?,?,?,?,?)',
                          (s.digest(row),str(100+i),s.canon(row),row['kind'],d.get('node_id'),row['name'],d.get('label',''),row['observed_ns']))
            original=c.execute('SELECT * FROM records ORDER BY seq').fetchall()
        migrated=s.Store(path,CFG)
        with migrated.db() as c:self.assertEqual(c.execute('SELECT * FROM records ORDER BY seq').fetchall(),original)
        self.assertEqual(migrated.status()['record_count'],4)
        self.assertEqual(migrated.snapshot(3)['seats'][0]['sample_ns'],'10')
        self.assertEqual(migrated.snapshot()['seats'][0]['runtime'],'pi')
        # Simulate the original receiver's SQL, without calling the new ingest.
        row=self.point(11,None,'omp');d=row['data']
        with sqlite3.connect(path) as c:
            c.execute('INSERT OR IGNORE INTO records(identity,received_ns,record,kind,node,name,label,observed_ns) VALUES(?,?,?,?,?,?,?,?)',
                      (s.digest(row),'104',s.canon(row),row['kind'],d.get('node_id'),row['name'],d.get('label',''),row['observed_ns']))
        self.assertEqual(migrated.status()['record_count'],5)
        self.assertEqual(migrated.snapshot()['seats'][0]['runtime'],'omp')
        self.assertEqual(s.Store(path,CFG).history(0,100),migrated.history(0,100))
        self.assertRaises(ValueError,s.Store,path,dict(CFG,title='changed'))
    def test_non_seat_metric_advances_replay_receipt_without_a_seat(self):
        with patch.object(s.time,'time_ns',return_value=100):self.db.ingest([self.point(100)])
        payload=envelope('metrics',[{'name':'openrig.telemetry.failure','sum':{'dataPoints':[
            {'attributes':[kv('openrig.failure.stage','source')],
             'timeUnixNano':'200','startTimeUnixNano':'0','asInt':'1'}]}}])
        with patch.object(s.time,'time_ns',return_value=200000000000):
            self.db.ingest(s.norm('metrics',payload,NAMESPACE))
        self.assertEqual(self.db.status()['record_count'],2)
        self.assertEqual(self.db.snapshot(1)['seats'][0]['needs_input'],'yes')
        replay=self.db.snapshot(2)
        self.assertEqual(replay['as_of_ns'],'200000000000')
        self.assertEqual(len(replay['seats']),1)
        self.assertEqual(replay['seats'][0]['needs_input'],'unknown')
    def test_log_only_and_unmapped_metric_history(self):
        t=time.time_ns()-1000000
        self.db.ingest(s.norm('logs',log(t),NAMESPACE))
        self.assertEqual(self.db.snapshot()['seats'],[])
        self.assertEqual(len(self.db.snapshot()['recent']),1)
        row=self.point(t);row['data']['node_id']='unmapped-node';self.db.ingest([row])
        self.assertEqual(self.db.snapshot(1)['seats'],[])
        seat=self.db.snapshot()['seats'][0]
        self.assertIsNone(seat['seat']);self.assertEqual(seat['team'],'unmapped')
    def test_projection(self):
        for name in ['claude','codex']:
            f=self.path/'agents'/name/'agent.yaml';f.parent.mkdir(parents=True);f.write_text(json.dumps({'version':'1.0','profiles':{'default':{'uses':{}}}}))
        cmd=[sys.executable,str(ROOT/'tools/project_skill.py'),'--rig-dir',str(self.path)]
        subprocess.run(cmd,check=True,capture_output=True);self.assertFalse((self.path/'agents/claude/skills').exists())
        subprocess.run(cmd+['--apply'],check=True,capture_output=True);subprocess.run(cmd+['--apply'],check=True,capture_output=True)
        for f in self.path.glob('agents/*/agent.yaml'):self.assertEqual(json.loads(f.read_text())['profiles']['default']['uses']['skills'],['sentinel-monitor'])
if __name__=='__main__':unittest.main(verbosity=2)
