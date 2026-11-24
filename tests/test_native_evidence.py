import copy,json,pathlib,sqlite3,sys,tempfile,unittest,os,subprocess,socket,urllib.request,urllib.error,time
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
import sentinel as s
import native_evidence as n
from jsonschema import Draft202012Validator
from referencing import Registry,Resource

CFG={'version':'1.1.0','project_id':'fixture','title':'Fixture','roster':[{'seat':'foundation.lead','team':'foundation','runtime':'codex'}],'namespace':'fixture','ttl_seconds':90,'bindings':{}}
def payload(observed=100,boot='boot-a',state='available'):
 return {'schema_version':'1.0.0','config_digest':'a'*64,'source_version':'0.7.21','source_boot':boot,'observed_ns':str(observed),'transport':{'state':state,'reason':'retained_outbox_window' if state=='available' else 'source_unavailable','truncated':False,'rows':[]},'health':{'state':'partial','reason':'native_health_coverage','scope':'rig','coverage_scope':'source_global','evaluated_ns':None,'source_evaluated_ns':None,'truncated':False,'coverage':[],'rows':[]},'missions':{'state':'partial','reason':'native_mission_index','declared_total':38,'indexed_count':0,'rows':[]}}
def envelope(p,instance='fixture-instance',namespace='fixture'):
 kv=lambda k,v:{'key':k,'value':{'stringValue':v}}
 return {'resourceLogs':[{'resource':{'attributes':[kv('service.name','openrig-telemetry-exporter'),kv('openrig.source.namespace',namespace),kv('service.instance.id',instance)]},'scopeLogs':[{'scope':{'name':n.SCOPE,'version':'1'},'logRecords':[{'body':{'stringValue':n.NAME},'observedTimeUnixNano':p['observed_ns'],'attributes':[kv('sentinel.native.payload',json.dumps(p))]}]}]}]}
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.tmp.name)/'journal.sqlite';self.store=s.Store(self.path,CFG)
 def tearDown(self):self.tmp.cleanup()
 def native(self,p,received=1000,instance='fixture-instance'):
  rows=s.norm('logs',envelope(p,instance),CFG['namespace'])
  with patch.object(s.time,'time_ns',return_value=received):self.store.ingest(rows)
  return self.store.snapshot_v2()['native']
 def observation(self,received):
  row={'kind':'log','namespace':'fixture','instance':'fixture-instance','observed_ns':str(received),'name':'openrig.telemetry.gap','value':None,'data':{'label':'boot_boundary_history_unverified'}}
  with patch.object(s.time,'time_ns',return_value=received):self.store.ingest([row])
  return self.store.status()['cursor']
 def view(self,when=1000,at=None):
  with patch.object(s.time,'time_ns',return_value=when):return self.store.snapshot_v2(at)
 def test_legacy_reopen_and_v1_records_stay_identical(self):
  self.observation(50);before=self.store.history(0,100);config=s.digest(CFG)
  self.native(payload());self.assertEqual(before,self.store.history(0,100));self.assertEqual(self.store.snapshot()['communication_available'],False)
  self.store=s.Store(self.path,CFG);self.assertEqual(before,self.store.history(0,100))
  with self.store.db() as c:self.assertEqual(c.execute("SELECT value FROM meta WHERE key='config'").fetchone()[0],config)
 def test_retry_is_immutable_but_new_poll_is_new_sample(self):
  p=payload();self.native(p,200);a=self.view()['native'];self.native(p,300);b=self.view()['native'];self.assertEqual(a,b)
  self.native(payload(101),400);self.assertGreater(self.view()['native']['sample_id'],a['sample_id'])
 def test_replay_anchor_survives_clock_rollback_and_equal_receipt(self):
  self.observation(100);self.native(payload(150),200);cursor=self.observation(300);before=self.view(at=cursor)
  self.native(payload(240),250);self.assertEqual(before,self.view(at=cursor))
  self.native(payload(250),300);self.assertEqual(before,self.view(at=cursor));self.assertIsNone(self.view(at=0)['native']['payload'])
 def test_no_legacy_progress_does_not_invent_replay_position(self):
  cursor=self.observation(100);self.native(payload(110),120)
  self.assertIsNone(self.view(at=cursor)['native']['payload']);self.assertIsNotNone(self.view()['native']['payload'])
  self.observation(100) # exact legacy retry adds no row
  self.assertIsNone(self.view(at=cursor)['native']['payload'])
 def test_failure_replaces_success_despite_clock_regression(self):
  self.native(payload(100),1000);self.native(payload(90,state='unavailable'),1001)
  v=self.view()['native'];self.assertEqual(v['payload']['transport']['state'],'unavailable');self.assertEqual(v['admission'],'clock_regression');self.assertEqual(v['state'],'stale')
  self.native(payload(95),1002);self.assertEqual(self.view()['native']['admission'],'clock_regression')
  self.native(payload(101),1003);self.assertEqual(self.view()['native']['state'],'fresh')
 def test_future_clock_does_not_poison_highwater(self):
  self.native(payload(2000),1000);self.assertEqual(self.view(when=3000)['native']['admission'],'future_clock');self.assertEqual(self.view(when=3000)['native']['state'],'stale')
  self.native(payload(100),1001);self.assertEqual(self.view()['native']['state'],'fresh')
 def test_equal_time_failure_and_null_boot_do_not_fall_back(self):
  self.native(payload(100),1000);self.native(payload(100,state='unavailable'),1001);self.assertEqual(self.view()['native']['payload']['transport']['state'],'unavailable')
  self.native(payload(90,None,'unavailable'),1002);v=self.view()['native'];self.assertEqual(v['admission'],'unknown_boot');self.assertEqual(v['payload']['transport']['state'],'unavailable')
  self.native(payload(95),1003);self.assertEqual(self.view()['native']['admission'],'clock_regression')
 def test_known_retired_epoch_never_reactivates_and_replay_flags_persist(self):
  self.observation(20);self.native(payload(100),200);cursor=self.observation(300);before=self.view(at=cursor)
  self.native(payload(90,'boot-b'),301);self.assertEqual(self.view()['native']['admission'],'boot_changed')
  self.native(payload(110,'boot-a'),302);self.assertEqual(self.view()['native']['admission'],'retired_boot');self.assertEqual(self.view()['native']['state'],'stale');self.assertEqual(before,self.view(at=cursor))
 def test_identity_scope_config_and_unknown_fields_fail_atomically(self):
  self.native(payload());before=self.view()['native']
  for field,value in [('private_body','NEVER_STORE'),('observed_ns','-1'),('config_digest','bad')]:
   p=payload(101);p[field]=value
   with self.assertRaises(ValueError):self.native(p)
  with self.assertRaises(ValueError):s.norm('logs',envelope(payload(),namespace='other'),'fixture')
  with self.assertRaises(ValueError):self.native(payload(102),instance='other')
  p=payload(103);p['config_digest']='b'*64
  with self.assertRaises(ValueError):self.native(p)
  self.assertEqual(before,self.view()['native'])
  with self.store.db() as c:self.assertNotIn('NEVER_STORE',str(c.execute('SELECT record FROM native_samples').fetchall()))
 def test_duplicate_json_and_invalid_last_batch_row_rejected(self):
  p=payload();e=envelope(p);a=e['resourceLogs'][0]['scopeLogs'][0]['logRecords'][0]['attributes'][0]['value'];a['stringValue']=a['stringValue'].replace('"schema_version": "1.0.0"','"schema_version": "1.0.0", "schema_version": "1.0.0"')
  with self.assertRaises(ValueError):s.norm('logs',e,'fixture')
  e=envelope(p);bad=copy.deepcopy(e['resourceLogs'][0]);bad['scopeLogs'][0]['scope']['version']='999';e['resourceLogs'].append(bad)
  with self.assertRaises(ValueError):self.store.ingest(s.norm('logs',e,'fixture'))
  self.assertIsNone(self.view()['native']['payload'])
 @unittest.skipUnless(os.environ.get('SENTINEL_UPSTREAM_PATH'),'exact pinned exporter path must be explicitly supplied')
 def test_populated_pinned_projection_enters_receiver_and_schema(self):
  code="""import {readFileSync} from 'node:fs';import {createHash} from 'node:crypto';import {pathToFileURL} from 'node:url';
const m=await import(pathToFileURL(process.argv[1]+'/exporter/native-evidence.mjs').href),path=process.env.SENTINEL_UPSTREAM_PATH;
if(createHash('sha256').update(readFileSync(path)).digest('hex')!==m.UPSTREAM_SHA256)throw Error('pin mismatch');
const u=await import(pathToFileURL(path).href),p=JSON.parse(readFileSync(0,'utf8')),hash=(d,v)=>u.pseudonymize('fixture-salt',d,v);
p.transport=m.transportProjection([{outboxId:'one',senderSession:'private-sender@rig',destinationSession:'private-destination@rig',body:'DO_NOT_PERSIST',tsDispatched:'2026-11-24T20:00:00Z',deliveredAt:null,deliveryState:'pending'}],hash);
p.health=m.healthProjection({schema:'openrig.health-list/v0alpha1',total:1,truncated:false,evaluatedAt:null,coverage:[],records:[{schema:'openrig.health/v0alpha1',id:'health1',detector:'fixture',scope:{type:'rig',rigId:'rig'},category:'process',severity:'warning',status:'active',startedAt:null,lastObservedAt:null,freshness:{state:'unknown'},summary:'DO_NOT_PERSIST'}]},hash,{rig_id:'rig'});
process.stdout.write(JSON.stringify(p));"""
  out=subprocess.run([os.environ.get('SENTINEL_TEST_NODE','node'),'--input-type=module','-e',code,str(s.ROOT)],input=json.dumps(payload()),capture_output=True,text=True,check=True)
  p=json.loads(out.stdout);self.assertEqual(len(p['transport']['rows'][0]['id']),32);self.assertEqual(len(p['health']['rows'][0]['id']),32)
  self.native(p);v=self.view()['native'];self.assertEqual(v['payload'],p)
  Draft202012Validator(json.loads((s.ROOT/'contracts/native-evidence.schema.json').read_text())).validate(p)
  with self.store.db() as c:
   stored=c.execute('SELECT record FROM native_samples').fetchone()[0]
   for private in ['DO_NOT_PERSIST','private-sender','private-destination']:self.assertNotIn(private,stored)
 def test_http_v2_native_ingest_and_existing_v1_guards(self):
  folder=pathlib.Path(self.tmp.name);conf=folder/'cfg.json';conf.write_text(json.dumps(CFG));sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close();base=f'http://127.0.0.1:{port}'
  proc=subprocess.Popen([sys.executable,str(s.ROOT/'tools/sentinel.py'),'serve','--config',str(conf),'--db',str(folder/'http.sqlite'),'--port',str(port)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   self.assertIn(b'Sentinel',proc.stdout.readline())
   p=payload(time.time_ns()-1000000)
   request=urllib.request.Request(base+'/v1/logs',data=json.dumps(envelope(p)).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(request,timeout=5) as r:self.assertEqual(r.status,200)
   with urllib.request.urlopen(base+'/api/v2/snapshot') as r:v=json.load(r)
   self.assertEqual(v['native']['payload'],p);self.assertEqual(v['observation']['cursor'],0)
   with urllib.request.urlopen(base+'/api/v1/snapshot') as r:self.assertNotIn('native',json.load(r))
   with urllib.request.urlopen(base+'/api/v2/snapshot?at=0') as r:self.assertIsNone(json.load(r)['native']['payload'])
   for suffix in ['?at=-1','?at=bad']:
    with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(base+'/api/v2/snapshot'+suffix)
    self.assertEqual(cm.exception.code,400)
   with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(urllib.request.Request(base+'/api/v2/snapshot',headers={'Origin':'https://other.example'}))
   self.assertEqual(cm.exception.code,403)
  finally:proc.terminate();proc.communicate(timeout=5)
 def test_array_bounds_and_schema_parity(self):
  p=payload();p['health']['coverage']=[{'source':'live-context','evaluated_ns':None,'partial':True,'unavailable':False}]*33
  with self.assertRaises(ValueError):self.native(p)
  p=payload();self.native(p)
  resources=[(x.name,Resource.from_contents(json.loads(x.read_text()))) for x in (s.ROOT/'contracts').glob('*.schema.json')]
  registry=Registry().with_resources(resources)
  Draft202012Validator(json.loads((s.ROOT/'contracts/native-evidence.schema.json').read_text()),registry=registry).validate(p)
  Draft202012Validator(json.loads((s.ROOT/'contracts/snapshot-v2.schema.json').read_text()),registry=registry).validate(self.view())
if __name__=='__main__':unittest.main(verbosity=2)
