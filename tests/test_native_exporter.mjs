import assert from 'node:assert/strict';
import test from 'node:test';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {evidenceConfig,transportProjection,healthProjection,collectNative,exportNativeOnce,run,UPSTREAM_SHA256} from '../exporter/native-evidence.mjs';
const hash=(domain,value)=>createHash('sha256').update(domain+'\0'+value).digest('hex').slice(0,32);
const evidence=evidenceConfig({schema_version:'1.0.0',rig_id:'immutable-rig',rig_name:'atlas',mission_ids:['M00','M01']});
const row={outboxId:'receipt-1',senderSession:'sender@atlas',destinationSession:'recipient@atlas',tsDispatched:'2026-11-24T20:00:00Z',deliveredAt:'2026-11-24T20:00:01Z',deliveryState:'delivered',body:'PRIVATE_MESSAGE_NEVER_EXPORT',auditPointer:'/private/path',identityPrincipal:{secret:'NEVER'}};
const health={schema:'openrig.health-list/v0alpha1',evaluatedAt:null,total:0,limit:100,truncated:false,records:[],coverage:[{source:'passive-ceremony',evaluatedAt:'2026-11-24T20:00:00Z',partial:false}]};
const checkpoint={instanceId:'instance',hmacSalt:'test-only-salt',source:{bootEpoch:'boot-a',hostId:'host'}};
const config={sourceOrigin:'http://127.0.0.1:1',namespace:'fixture',rigs:['immutable-rig'],signals:['logs','metrics'],sampleSeats:true,seatPollMs:5000,pollMs:2000,once:true};
function upstream({rename=false,duplicate=false,upgrade=false,changedBoot=false,failure=false}={}){
 let rigReads=0,bootReads=0;const paths=[];
 return {paths,pseudonymize:(_salt,d,v)=>hash(d,v),readCheckpoint:()=>structuredClone(checkpoint),
  async fetchSourceJson(url){const path=new URL(url).pathname;paths.push(path);
   if(path==='/api/health-summary/version')return {version:upgrade?'0.7.22':'0.7.21'};
   if(path==='/api/rigs'){rigReads++;const r={id:'immutable-rig',name:rename&&rigReads>1?'renamed':'atlas'};return duplicate?[r,{id:'another-rig',name:'atlas'}]:[r];}
   if(path==='/api/telemetry/v1/events'){bootReads++;return {schemaVersion:1,stream:'events',source:{bootEpoch:changedBoot&&bootReads>1?'boot-b':'boot-a'}};}
   if(path==='/api/queue/outbox/list'){if(failure)throw {code:'source_http_error',message:'PRIVATE_ERROR'};return [structuredClone(row)];}
   if(path==='/api/health'){const params=new URL(url).searchParams;assert.equal(params.get('scope_type'),'rig');assert.equal(params.get('scope_id'),'immutable-rig');return structuredClone(health);}
   if(path==='/api/slices')return {slices:[],missions:{M00:{authoredStatus:'complete',readiness:{state:'ready',proof:'PRIVATE_PROOF'}}}};
   throw Error('unexpected route');
  },buildSignalResource:()=>({attributes:[]}),async sendOtlpSignalBatch(_config,_signal,batch){this.sent=structuredClone(batch);}
 };
}
test('config binds immutable rig/name and declared missions without private fields',()=>{
 assert.equal(evidence.value.mission_ids.join(),'M00,M01');
 assert.throws(()=>evidenceConfig({...evidence.value,private:'x'}));assert.throws(()=>evidenceConfig({...evidence.value,mission_ids:['M00','M00']}));
});
test('outbox records expose pseudonyms and recorded/delivery stages, no private payload or graph identity',()=>{
 const p=transportProjection([row],hash),r=p.rows[0];assert.equal(r.recorded_ns,'1795550400000000000');assert.equal(r.delivery_ns,'1795550401000000000');assert.equal(r.state,'delivered');
 const serialized=JSON.stringify(p);for(const secret of ['PRIVATE','/private','sender@','recipient@','node_id','dispatch_ns'])assert.ok(!serialized.includes(secret));
 const pending=transportProjection([{...row,deliveryState:'pending',deliveredAt:null}],hash);assert.equal(pending.rows[0].delivery_ns,null);
});
test('conflicting retained identities fail closed; exact duplicates do not inflate counts',()=>{
 assert.equal(transportProjection([row,{...row}],hash).rows.length,1);
 assert.throws(()=>transportProjection([row,{...row,deliveryState:'failed'}],hash));
 assert.throws(()=>transportProjection([{...row,deliveryState:'future-state'}],hash));
});
test('empty unassessed native health never becomes fresh healthy zero',()=>{
 const p=healthProjection(health,hash,evidence.value);assert.equal(p.evaluated_ns,null);assert.equal(p.state,'partial');assert.deepEqual(p.rows,[]);assert.equal(p.coverage[0].source,'passive-ceremony');
 assert.throws(()=>healthProjection({...health,schema:'future/v9'},hash,evidence.value));
});
test('collection verifies native source version, rig identity/name and boot around all domains',async()=>{
 const u=upstream(),p=await collectNative(u,config,checkpoint,evidence);assert.equal(p.transport.rows.length,1);assert.equal(p.health.evaluated_ns,null);assert.equal(p.source_boot,'boot-a');assert.equal(u.paths.filter(x=>x==='/api/rigs').length,2);
 assert.ok(!JSON.stringify(p).includes('PRIVATE'));assert.ok(!JSON.stringify(p).includes('/private'));
 for(const [option,reason] of [['rename','rig_scope_mismatch'],['duplicate','rig_scope_mismatch'],['upgrade','unsupported_source_version'],['changedBoot','source_boot_changed']]){
  const p=await collectNative(upstream({[option]:true}),config,checkpoint,evidence);assert.equal(p.transport.reason,reason,option);assert.deepEqual(p.transport.rows,[]);assert.deepEqual(p.health.rows,[]);
 }
});
test('one failed domain is explicit and source diagnostics never enter metadata',async()=>{
 const p=await collectNative(upstream({failure:true}),config,checkpoint,evidence);assert.equal(p.transport.state,'unavailable');assert.equal(p.transport.reason,'source_unavailable');assert.equal(p.missions.state,'unsupported');assert.equal(p.missions.reason,'mission_scope_unverified');assert.equal(p.missions.declared_total,2);assert.ok(!JSON.stringify(p).includes('PRIVATE'));
});
test('optional export uses immutable one-attempt OTLP and bounded no-retry config',async()=>{
 const u=upstream();let used;
 u.sendOtlpSignalBatch=async(cfg,sig,batch,count)=>{used=cfg;assert.equal(sig,'logs');assert.equal(count,1);assert.equal(batch.resourceLogs[0].scopeLogs[0].scope.name,'sentinel.openrig.native');};
 const before=JSON.stringify(checkpoint);await exportNativeOnce(u,config,evidence);assert.equal(used.maxRetries,0);assert.equal(used.timeoutMs,500);assert.ok(used.signal);assert.equal(JSON.stringify(checkpoint),before);
});
test('hanging optional source is aborted within total budget without checkpoint writes',async()=>{
 const u=upstream();let writes=0;u.writeCheckpointAtomically=()=>writes++;
 u.fetchSourceJson=(_url,cfg)=>new Promise((_,reject)=>{cfg.signal.addEventListener('abort',()=>reject({code:'exporter_aborted'}),{once:true});});
 u.sendOtlpSignalBatch=async cfg=>{if(cfg.signal.aborted)throw Error('bounded');};
 const started=Date.now(),keepAlive=setTimeout(()=>{},2500);
 try{await assert.rejects(exportNativeOnce(u,config,evidence));assert.ok(Date.now()-started<2200);assert.equal(writes,0);}finally{clearTimeout(keepAlive);}
});
test('existing pending upstream transaction takes priority over native collection',async()=>{
 let nativeReads=0,core=0;const u=upstream();u.normalizeConfig=x=>x;u.exportQueueTransitionsOnce=async()=>{core++;return {replayedPending:true,hasMore:false};};u.readCheckpoint=()=>{nativeReads++;return checkpoint;};
 await run(u,config,evidence);assert.equal(core,1);assert.equal(nativeReads,0);
});
test('exact pinned upstream public builders interoperate when explicitly supplied', {skip:!process.env.SENTINEL_UPSTREAM_PATH},async()=>{
 const path=process.env.SENTINEL_UPSTREAM_PATH;assert.equal(createHash('sha256').update(readFileSync(path)).digest('hex'),UPSTREAM_SHA256);
 const u=await import(pathToFileURL(path).href);assert.equal(u.pseudonymize('test-salt','native-address','address').length,32);
 const resource=u.buildSignalResource({namespace:'fixture'},'instance','host');assert.ok(resource.attributes.some(x=>x.key==='service.instance.id'&&x.value.stringValue==='instance'));
});

test('health scopes exclude other rigs and preserve source-global evaluation provenance',()=>{
 const native={schema:'openrig.health/v0alpha1',id:'h1',detector:'fixture',scope:{type:'rig',rigId:'immutable-rig'},category:'process',severity:'warning',status:'active',startedAt:'2026-11-24T20:00:00Z',lastObservedAt:'2026-11-24T20:00:01Z',freshness:{state:'stale'},summary:'PRIVATE'};
 const raw={...health,total:1,evaluatedAt:'2026-11-24T20:00:01Z',records:[native]};
 const p=healthProjection(raw,hash,evidence.value);assert.equal(p.rows.length,1);assert.equal(p.rows[0].freshness,'stale');assert.equal(p.evaluated_ns,null);assert.equal(p.source_evaluated_ns,'1795550401000000000');assert.equal(p.coverage_scope,'source_global');assert.equal(p.scope,'rig');
 for(const scope of [{type:'rig',rigId:'another-rig'},{type:'instance',instanceId:'shared'},{type:'seat',rigId:'immutable-rig',seatId:'seat'}])assert.throws(()=>healthProjection({...raw,records:[native,{...native,id:'h2',scope}]},hash,evidence.value));
 assert.ok(!JSON.stringify(p).includes('PRIVATE'));
});

test('global mission IDs never establish target project binding',async()=>{
 const u=upstream(),p=await collectNative(u,config,checkpoint,evidence);assert.equal(p.missions.state,'unsupported');assert.equal(p.missions.reason,'mission_scope_unverified');assert.equal(p.missions.indexed_count,0);assert.deepEqual(p.missions.rows,[]);assert.ok(!u.paths.includes('/api/slices'));
});

test('explicit upstream sampleSeats false disables optional native sampling',async()=>{
 let reads=0;const u=upstream();u.normalizeConfig=x=>x;u.exportQueueTransitionsOnce=async cfg=>{assert.equal(cfg.sampleSeats,false);return {replayedPending:false,hasMore:false};};u.readCheckpoint=()=>{reads++;return checkpoint;};
 await run(u,{...config,sampleSeats:false},evidence);assert.equal(reads,0);
});

test('evidence scope must match unchanged upstream single rig and log signal before collection',async()=>{
 const u=upstream();u.normalizeConfig=x=>x;u.exportQueueTransitionsOnce=async()=>assert.fail('must reject before transaction');
 for(const changed of [{rigs:['other-rig']},{rigs:null},{rigs:['immutable-rig','another']},{signals:['metrics']}])await assert.rejects(run(u,{...config,...changed},evidence));
});
