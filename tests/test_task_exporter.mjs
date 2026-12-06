import assert from 'node:assert/strict';
import test from 'node:test';
import {createHash} from 'node:crypto';
import {mkdtempSync,chmodSync,readFileSync,realpathSync,writeFileSync,symlinkSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createServer} from 'node:http';
import {taskConfig,projectTasks,collectTasks,exportTasksOnce,cursorState,digest} from '../exporter/task-evidence.mjs';

const cfg={schema_version:'sentinel.task-evidence-config/1',project_id:'test-project',namespace:'atlas-test',instance_id:'test-instance',rig_id:'rig-one',rig_name:'test-rig',root_ids:['qitem-root'],max_nodes:16,max_depth:8,max_pages:2,ttl_seconds:30,collect_events:true,collect_tenures:true};
const declared=taskConfig(cfg),now='2026-12-06T03:00:00.000Z';
const hash=(domain,value)=>createHash('sha256').update(domain+value).digest('hex').slice(0,32);
const row=(id,parent=null)=>({qitemId:id,handedOffFrom:parent,state:'done',destinationSession:'worker@private-rig',tsCreated:now,tsUpdated:now,claimedAt:null,fieldsElided:['body','evidenceRef'],summary:'NEVER RETAIN',resolution:'NEVER RETAIN'});
const checkpoint={instanceId:cfg.instance_id,hmacSalt:'a'.repeat(64),source:{bootEpoch:'boot-a',hostId:'host-a'}};
const options={namespace:cfg.namespace,sourceOrigin:'http://127.0.0.1:7000',checkpointPath:'/tmp/not-the-task-file',configHash:'x'};

function finite(stream,rows=[],cursor='YWJj',hasMore=false){return {schemaVersion:1,stream,observedAt:now,source:{bootEpoch:'boot-a',hostId:'host-a',sequenceSpaceId:null},rows,page:{hasMore,nextCursor:cursor},coverage:{status:'retained_window',historyCompleteness:'unknown'}};}
function fixtures(path){
 const url=new URL(path,'http://127.0.0.1:7000');
 if(url.pathname==='/api/health-summary/version')return {version:'0.7.21'};
 if(url.pathname==='/api/rigs')return [{id:cfg.rig_id,name:cfg.rig_name}];
 if(url.pathname==='/api/queue/list')return [row('qitem-root'),row('qitem-child','qitem-root'),row('qitem-foreign')];
 if(url.pathname==='/api/rigs/rig-one/nodes')return [{nodeId:'node-one'}];
 if(url.pathname==='/api/telemetry/v1/events')return finite('events',url.searchParams.get('start')==='latest'?[]:[{seq:'1',rigId:cfg.rig_id,nodeId:'node-one',type:'node.started',createdAt:now}]);
 if(url.pathname==='/api/telemetry/v1/nodes/node-one/tenures')return finite('tenures',[{generationOrdinal:'1',nodeId:'node-one',generationUuid:'generation-one',kind:'launch',bootAt:now}],null);
 if(url.pathname==='/api/telemetry/v1/queue-transitions')return finite('queue-transitions',[{transitionId:url.searchParams.get('qitemId')==='qitem-root'?'1':'2',qitemId:url.searchParams.get('qitemId'),state:'done',actorSession:'worker@private-rig',identityProvenance:'transport:v1',closureReason:'no-follow-on',closureTarget:null,createdAt:now}]);
 throw new Error('unexpected route');
}
function upstream(override=()=>undefined){return {pseudonymize:(_,d,v)=>hash(d,v),fetchSourceJson:async url=>override(new URL(url))??fixtures(url),readCheckpoint:()=>checkpoint,buildSignalResource:()=>({attributes:[]}),sendOtlpSignalBatch:async()=>({outcome:'exported',rejectedCount:0,droppedCount:0})};}

test('root-only lineage does not admit unrelated rows or metadata content',()=>{
 const p=projectTasks([row('qitem-child','qitem-root'),row('qitem-root'),row('foreign')],cfg,hash);
 assert.deepEqual(p.tasks.map(x=>x.id),['qitem-root','qitem-child']);
 assert.equal(p.tasks[1].root_id,'qitem-root');assert.equal(p.state,'partial');
 assert(!JSON.stringify(p).includes('NEVER RETAIN'));assert(!JSON.stringify(p).includes('worker@'));
 assert.equal(p.tasks[0].proof_status,'unsupported_by_compact_source');
});
test('cycles, orphan descendants, missing roots and depth fail closed',()=>{
 const p=projectTasks([row('qitem-root','qitem-child'),row('qitem-child','qitem-root'),row('orphan','absent')],cfg,hash);
 assert.deepEqual(p.tasks,[]);assert(p.reasons.includes('cycle'));
 assert.deepEqual(projectTasks([row('qitem-child','qitem-root')],cfg,hash).tasks,[]);
 const deep=projectTasks([row('qitem-root'),row('one','qitem-root'),row('two','one')],{...cfg,max_depth:1},hash);
 assert.deepEqual(deep.tasks.map(x=>x.id),['qitem-root','one']);assert(deep.reasons.includes('depth_limit'));
});
test('duplicate IDs and non-compact responses reject',()=>{
 assert.throws(()=>projectTasks([row('qitem-root'),row('qitem-root')],cfg,hash));
 assert.throws(()=>projectTasks([{...row('qitem-root'),body:'private'}],cfg,hash));
 assert.throws(()=>projectTasks([{...row('qitem-root'),evidenceRef:'/private'}],cfg,hash));
});
test('multiple roots retain separate membership and no foreign parent',()=>{
 const p=projectTasks([row('qitem-root','foreign'),row('qitem-two'),row('c','qitem-two')],{...cfg,root_ids:['qitem-root','qitem-two']},hash);
 assert.equal(p.tasks.find(x=>x.id==='qitem-root').handed_off_from,null);
 assert.equal(p.tasks.find(x=>x.id==='c').root_id,'qitem-two');
});
test('row bound never retains descendant after an excluded parent',()=>{
 const p=projectTasks([row('qitem-root'),row('one','qitem-root'),row('two','one')],{...cfg,max_nodes:2},hash);
 assert.deepEqual(p.tasks.map(x=>x.id),['qitem-root','one']);assert(p.reasons.includes('row_limit'));
});
test('collector reads only approved routes and preserves finite rows',async()=>{
 const seen=[];const up=upstream(url=>{seen.push(url);});
 const r=await collectTasks(up,options,checkpoint,declared);
 assert.equal(r.payload.tasks.length,2);assert.equal(r.payload.events.rows.length,1);assert.equal(r.payload.tenures.rows.length,1);assert.equal(r.payload.transitions.rows.length,2);
 assert(seen.filter(x=>x.pathname.includes('queue-transitions')).every(x=>['qitem-root','qitem-child'].includes(x.searchParams.get('qitemId'))));
 assert(!seen.some(x=>x.pathname==='/api/queue/qitem-root'));
 assert.equal(r.next_state.events,'YWJj');
 const py=process.env.SENTINEL_PYTHON??'python3';
 const result=spawnSync(py,['-c',"import json,sys;sys.path.insert(0,'tools');import task_evidence as t;v=json.load(sys.stdin);t.validate_payload(v['payload'],v['config']);print(t.digest(t.validate_config(v['config'])))"],{cwd:fileURLToPath(new URL('../',import.meta.url)),input:JSON.stringify({payload:r.payload,config:cfg}),encoding:'utf8'});
 assert.equal(result.status,0,result.stderr);assert.equal(result.stdout.trim(),declared.digest);
});
test('changed source boot withdraws every collected row',async()=>{
 let calls=0;const up=upstream(url=>url.pathname==='/api/health-summary/version'&&++calls===2?{version:'0.7.26'}:undefined);
 const r=await collectTasks(up,options,checkpoint,declared);
 assert.equal(r.payload.state,'unsupported');assert.deepEqual(r.payload.tasks,[]);assert.deepEqual(r.payload.events.rows,[]);assert.deepEqual(r.next_state,{});
});
test('wrong qitem response and wrong rig event are not retained',async()=>{
 const up=upstream(url=>{
  if(url.pathname.endsWith('queue-transitions'))return finite('queue-transitions',[{transitionId:'1',qitemId:'foreign',state:'done',createdAt:now}]);
  if(url.pathname.endsWith('/events')&&url.searchParams.get('start')!=='latest')return finite('events',[{seq:'1',rigId:'foreign',nodeId:null,type:'test',createdAt:now}]);
 });
 const r=await collectTasks(up,options,checkpoint,declared);
 assert.equal(r.payload.events.state,'unavailable');assert.deepEqual(r.payload.events.rows,[]);
 assert.equal(r.payload.transitions.state,'unavailable');assert.deepEqual(r.payload.transitions.rows,[]);
});
test('unavailable newer attempt does not return the previous sample',async()=>{
 const good=await collectTasks(upstream(),options,checkpoint,declared);
 const bad=upstream();bad.fetchSourceJson=async()=>{throw Error('private path secret');};
 const r=await collectTasks(bad,options,checkpoint,declared,good.next_state);
 assert.equal(r.payload.state,'unavailable');assert.deepEqual(r.payload.tasks,[]);assert(!JSON.stringify(r).includes('private path'));
 assert.deepEqual(r.next_state,good.next_state);
});
test('finite pages have fixed budget and resume opaque source cursor',async()=>{
 let pages=0;const up=upstream(url=>{
  if(url.pathname.endsWith('/events')&&url.searchParams.get('start')!=='latest')return finite('events',[{seq:String(++pages),rigId:cfg.rig_id,nodeId:null,type:'node.changed',createdAt:now}],'Y3Vyc29y'+pages,true);
 });
 const r=await collectTasks(up,options,checkpoint,declared);
 assert.equal(pages,2);assert.equal(r.payload.events.has_more,true);assert.equal(r.payload.events.reason,'row_limit');
});
test('failed finite domain does not advance cursors for discarded rows',async()=>{
 const good=await collectTasks(upstream(),options,checkpoint,declared);
 const up=upstream(url=>{
  if(url.pathname==='/api/rigs/rig-one/nodes')return [{nodeId:'node-one'},{nodeId:'node-two'}];
  if(url.pathname==='/api/telemetry/v1/nodes/node-one/tenures')return finite('tenures',[],'bmV3');
  if(url.pathname==='/api/telemetry/v1/nodes/node-two/tenures')throw Error('source failed');
  if(url.pathname.endsWith('queue-transitions')){
   if(url.searchParams.get('qitemId')==='qitem-root')throw Error('source failed');
   return finite('queue-transitions',[],'bmV3');
  }
 });
 const r=await collectTasks(up,options,checkpoint,declared,good.next_state);
 for(const domain of ['tenures','transitions']){
  assert.equal(r.payload[domain].state,'unavailable');assert.deepEqual(r.payload[domain].rows,[]);
  assert.deepEqual(r.next_state[domain],good.next_state[domain]);
 }
 assert.equal(r.next_state.tenure_index,good.next_state.tenure_index);
 assert.equal(r.next_state.transition_index,good.next_state.transition_index);
});
test('send rejection never supplies advanced cursors',async()=>{
 const up=upstream();up.sendOtlpSignalBatch=async()=>({outcome:'partial_success',rejectedCount:1,droppedCount:0});
 await assert.rejects(exportTasksOnce(up,options,declared),/task_receipt_unconfirmed/);
});
test('private cursor sidecar has binding, permissions, CAS and collision guards',()=>{
 const dir=realpathSync(mkdtempSync(join(tmpdir(),'sentinel-task-cursors-')));chmodSync(dir,0o700);
 const path=join(dir,'tasks.json'),s=cursorState(path,declared,options,checkpoint);
 assert.deepEqual(s.read(),{});s.commit({source_boot:'boot-a'});
 assert.deepEqual(cursorState(path,declared,options,checkpoint).read(),{source_boot:'boot-a'});
 assert.throws(()=>cursorState(path,taskConfig({...cfg,root_ids:['other']}),options,checkpoint));
 writeFileSync(path,JSON.stringify({...JSON.parse(readFileSync(path)),state:{source_boot:'changed'}}));
 assert.throws(()=>s.commit({}));
 const link=join(dir,'link.json');symlinkSync(path,link);assert.throws(()=>cursorState(link,declared,options,checkpoint));
 assert.throws(()=>cursorState(path,declared,{...options,checkpointPath:path},checkpoint));
});

const exact=process.env.SENTINEL_UPSTREAM_PATH;
test('exact pinned exporter transport accepts new additive OTLP scope',{skip:!exact},async()=>{
 const bytes=readFileSync(exact);assert.equal(createHash('sha256').update(bytes).digest('hex'),'c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7');
 const pin=await import(pathToFileURL(exact).href);let received=null;
 const server=createServer((req,res)=>{
  if(req.method==='POST'){let body='';req.on('data',x=>body+=x);req.on('end',()=>{received=JSON.parse(body);res.writeHead(200,{'content-type':'application/json'});res.end('{}');});return;}
  try{const value=fixtures(req.url);res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify(value));}catch{res.writeHead(404);res.end();}
 });
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 try{
  const origin='http://127.0.0.1:'+server.address().port;
  const normalized=pin.normalizeConfig({sourceUrl:origin,endpointUrl:origin+'/v1/logs',namespace:cfg.namespace,checkpointPath:join(tmpdir(),'unused-task-checkpoint'),signals:['logs'],once:true});
  const active={...normalized,sourceOrigin:origin,endpoints:{logs:origin+'/v1/logs'},endpointUrl:origin+'/v1/logs',timeoutMs:500,maxRetries:0};
  await exportTasksOnce({...pin,readCheckpoint:()=>checkpoint},active,declared);
  assert.equal(received.resourceLogs[0].scopeLogs[0].scope.name,'sentinel.openrig.tasks');
  assert.equal(JSON.parse(received.resourceLogs[0].scopeLogs[0].logRecords[0].attributes[0].value.stringValue).tasks.length,2);
 }finally{await new Promise(r=>server.close(r));}
});
