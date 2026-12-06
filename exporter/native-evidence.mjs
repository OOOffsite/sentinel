/** Optional native metadata projection in the existing pinned exporter process.
 * Upstream source remains external and byte-pinned. No bodies, owner joins or
 * harness hooks are emitted. Native source snapshots are bounded, not event feeds.
 */
import {readFileSync,realpathSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';
import {IdentityReceiptError,INVENTORY_SOURCE,checkpointIdentity,createReceiptWriter,makeReceipt,mappingProjection,producerIdentity,readEstablishedCheckpoint,receiptBinding,receiptNow,unavailableMapping} from './identity-receipt.mjs';
import {taskConfig,exportTasksOnce,cursorState} from './task-evidence.mjs';
import {fleetConfig,exportFleetOnce} from './fleet-evidence.mjs';
export const UPSTREAM_SHA256='c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7';
export const SCOPE='sentinel.openrig.native';
const token=/^[A-Za-z0-9._:-]{1,256}$/;
const states=new Set(['pending','sending','delivered','failed','indeterminate','retained','retired']);
const choose=(x,values,fallback='unknown')=>values.includes(x)?x:fallback;
const fail=()=>{throw Error('source_invalid');};
const safe=x=>typeof x==='string'&&token.test(x)?x:fail();
const stamp=x=>{if(x==null)return null;if(typeof x!=='string'||!/^\d{4}-\d\d-\d\dT/.test(x)||!/(Z|[+-]\d\d:\d\d)$/.test(x))return null;const t=Date.parse(x);return Number.isFinite(t)&&t>=0?String(BigInt(t)*1000000n):null;};
const list=(x,max)=>Array.isArray(x)&&x.length<=max?x:fail();
const object=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:fail();
export function evidenceConfig(raw){
 object(raw);if(Object.keys(raw).sort().join()!=='mission_ids,rig_id,rig_name,schema_version'||raw.schema_version!=='1.0.0')fail();
 const result={schema_version:'1.0.0',rig_id:safe(raw.rig_id),rig_name:safe(raw.rig_name),mission_ids:list(raw.mission_ids,128).map(safe).sort()};
 if(new Set(result.mission_ids).size!==result.mission_ids.length)fail();
 return {value:result,digest:createHash('sha256').update(JSON.stringify(result)).digest('hex')};
}
export function transportProjection(raw,hash){
 const ids=new Map();for(const r of list(raw,100)){
  object(r);if(!states.has(r.deliveryState)||typeof r.senderSession!=='string'||typeof r.destinationSession!=='string'||r.senderSession.length>256||r.destinationSession.length>256||!r.senderSession||!r.destinationSession)fail();
  const id=hash('native-outbox',safe(r.outboxId));const row={id,from_address:hash('native-address',r.senderSession),to_address:hash('native-address',r.destinationSession),recorded_ns:stamp(r.tsDispatched),delivery_ns:stamp(r.deliveredAt),state:r.deliveryState};
  if(row.recorded_ns&&row.delivery_ns&&BigInt(row.delivery_ns)<BigInt(row.recorded_ns))fail();
  if(ids.has(id)&&JSON.stringify(ids.get(id))!==JSON.stringify(row))fail();ids.set(id,row);
 }
 return {state:raw.length>=100?'partial':'available',reason:'retained_outbox_window',truncated:raw.length>=100,rows:[...ids.values()]};
}
export function healthProjection(raw,hash,cfg){
 object(raw);if(raw.schema!=='openrig.health-list/v0alpha1'||typeof raw.truncated!=='boolean'||!Number.isSafeInteger(raw.total)||raw.total<0)fail();
 const coverage=list(raw.coverage??[],32).map(c=>{object(c);return {source:safe(c.source),evaluated_ns:stamp(c.evaluatedAt),partial:c.partial===true,unavailable:c.status==='unavailable'};});
 const rows=list(raw.records,100).map(r=>{object(r);if(r.schema!=='openrig.health/v0alpha1'||r.scope?.type!=='rig'||r.scope.rigId!==cfg.rig_id)fail();return {id:hash('native-health',safe(r.id)),detector:safe(r.detector),category:choose(r.category,['behavioral','process','governance','epistemic','context'],null)??fail(),severity:choose(r.severity,['info','warning','critical'],null)??fail(),status:choose(r.status,['active','cleared','indeterminate'],null)??fail(),started_ns:stamp(r.startedAt),last_ns:stamp(r.lastObservedAt),freshness:choose(r.freshness?.state,['fresh','stale'])};});
 if(new Set(rows.map(r=>r.id)).size!==rows.length)fail();
 return {state:'partial',reason:'native_health_coverage',scope:'rig',coverage_scope:'source_global',evaluated_ns:null,source_evaluated_ns:stamp(raw.evaluatedAt),truncated:raw.truncated,coverage,rows};
}
function unavailable(domain,reason,declared=0,unsupported=false){
 const base={state:unsupported?'unsupported':'unavailable',reason};
 if(domain==='transport')return {...base,truncated:false,rows:[]};
 if(domain==='health')return {...base,scope:'rig',coverage_scope:'source_global',evaluated_ns:null,source_evaluated_ns:null,truncated:false,coverage:[],rows:[]};
 return {...base,declared_total:declared,indexed_count:0,rows:[]};
}
export function payloadLog(payload){return {body:{stringValue:'sentinel.native.snapshot'},observedTimeUnixNano:payload.observed_ns,attributes:[{key:'sentinel.native.payload',value:{stringValue:JSON.stringify(payload)}}]};}
export async function collectNative(upstream,config,checkpoint,evidence,identityAttempt=null){
 const cfg=evidence.value,hash=(domain,value)=>upstream.pseudonymize(checkpoint.hmacSalt,domain,value);
 const payload={schema_version:'1.0.0',config_digest:evidence.digest,source_version:'unknown',source_boot:null,observed_ns:'0'};
 const read=path=>upstream.fetchSourceJson(config.sourceOrigin+path,config,512*1024);
 const boundary=async()=>{
  const [version,rigs,events]=await Promise.all([read('/api/health-summary/version'),read('/api/rigs'),read('/api/telemetry/v1/events?start=latest&rigId='+encodeURIComponent(cfg.rig_id))]);
  const listRigs=list(rigs,32);safe(version.version);
  if(events?.schemaVersion!==1||events?.stream!=='events'||!events.source?.bootEpoch)fail();
  return {version:version.version,boot:safe(events.source.bootEpoch),host:events.source.hostId,scope:listRigs.filter(r=>r.id===cfg.rig_id).length===1&&listRigs.filter(r=>r.name===cfg.rig_name).length===1&&listRigs.some(r=>r.id===cfg.rig_id&&r.name===cfg.rig_name)};
 };
 let before,reason=null;
 try{before=await boundary();payload.source_version=before.version;payload.source_boot=before.boot;
  reason=before.version!=='0.7.21'?'unsupported_source_version':!before.scope?'rig_scope_mismatch':before.boot!==checkpoint.source?.bootEpoch?'source_boot_changed':null;
 }catch{reason='source_unavailable';}
 const definitions=[
  ['transport','/api/queue/outbox/list?rig='+encodeURIComponent(cfg.rig_name)+'&limit=100',r=>transportProjection(r,hash)],
  ['health','/api/health?limit=100&scope_type=rig&scope_id='+encodeURIComponent(cfg.rig_id),r=>healthProjection(r,hash,cfg)],
  ['missions',null,null]];
 let identityReason=identityAttempt?(reason??(before?.host!==checkpoint.source?.hostId?'source_host_changed':null)):null;
 const identityRead=async()=>{
  if(!identityAttempt)return;
  if(identityReason){identityAttempt.result=unavailableMapping(identityReason);return;}
  try{
   // The reviewed 0.7.21 route returns the whole rig array, without pagination or
   // truncation. The surrounding source/checkpoint checks qualify this response;
   // row count alone does not establish that source contract.
   const nodes=await read('/api/rigs/'+encodeURIComponent(cfg.rig_id)+'/nodes');
   identityAttempt.result=mappingProjection(nodes,upstream,config,checkpoint,cfg.rig_id,{...INVENTORY_SOURCE,response_count:Array.isArray(nodes)?nodes.length:null});
  }
  catch(error){identityAttempt.result=unavailableMapping(error instanceof IdentityReceiptError?'source_invalid':'source_unavailable');}
 };
 await Promise.all([identityRead(),...definitions.map(async([domain,path,project])=>{
  if(reason){payload[domain]=unavailable(domain,reason,cfg.mission_ids.length,reason==='unsupported_source_version');return;}
  if(domain==='missions'){payload[domain]=unavailable(domain,'mission_scope_unverified',cfg.mission_ids.length,true);return;}
  try{payload[domain]=project(await read(path));}
  catch(error){const why=error?.message==='source_invalid'?'source_invalid':error?.code==='source_response_too_large'?'response_too_large':'source_unavailable';payload[domain]=unavailable(domain,why,cfg.mission_ids.length);}
 })]);
 if(!reason){
  try{const after=await boundary();
   reason=after.version!==before.version?'unsupported_source_version':!after.scope?'rig_scope_mismatch':after.boot!==before.boot?'source_boot_changed':null;
   payload.source_version=after.version;payload.source_boot=after.boot;
   if(identityAttempt&&after.host!==before.host)identityReason='source_host_changed';
  }catch{reason='source_unavailable';}
  if(reason)for(const [domain] of definitions)payload[domain]=unavailable(domain,reason,cfg.mission_ids.length,reason==='unsupported_source_version');
 }
 if(identityAttempt){
  if(reason||identityReason)identityAttempt.result=unavailableMapping(reason??identityReason);
  try{const after=checkpointIdentity(config,readEstablishedCheckpoint(upstream,config));
   if(JSON.stringify(after)!==JSON.stringify(identityAttempt.checkpoint_identity))identityAttempt.result=unavailableMapping('checkpoint_changed');
  }catch{identityAttempt.result=unavailableMapping('checkpoint_unavailable');}
 }
 payload.observed_ns=String(BigInt(Date.now())*1000000n);return payload;
}
export async function exportNativeOnce(upstream,config,evidence,identityWriter=null){
 const deadline=performance.now()+1500;
 const signal=AbortSignal.any([...(config.signal?[config.signal]:[]),AbortSignal.timeout(1500)]);
 identityWriter?.invalidate();
 const checkpoint=identityWriter?readEstablishedCheckpoint(upstream,config):upstream.readCheckpoint(config);
 const identityAttempt=identityWriter?{checkpoint_identity:checkpointIdentity(config,checkpoint),started_ns:receiptNow(),binding:receiptBinding(config,checkpoint,evidence),result:unavailableMapping('awaiting_sample')}:null;
 if(identityAttempt)identityWriter.write(makeReceipt(identityWriter.producer,identityAttempt.binding,identityAttempt.started_ns,'unknown',identityAttempt.result));
 const bounded={...config,signal,timeoutMs:500,maxRetries:0};
 const payload=await collectNative(upstream,bounded,checkpoint,evidence,identityAttempt);
 if(identityAttempt)identityWriter.write(makeReceipt(identityWriter.producer,identityAttempt.binding,identityAttempt.started_ns,payload.source_version,identityAttempt.result),()=>!signal.aborted&&performance.now()<deadline);
 const resource=upstream.buildSignalResource(config,checkpoint.instanceId,checkpoint.source?.hostId??null);
 const batch={resourceLogs:[{resource,scopeLogs:[{scope:{name:SCOPE,version:'1'},logRecords:[payloadLog(payload)]}]}]};
 // One immutable envelope per collection attempt; uncertain delivery is best effort.
 await upstream.sendOtlpSignalBatch(bounded,'logs',batch,1);return payload;
}
export async function run(upstream,options,evidence,identityWriter=null,tasks=null,taskCursor=null,fleet=null){
 const config=upstream.normalizeConfig(options);
 if(config.rigs?.length!==1||config.rigs[0]!==evidence.value.rig_id||!config.signals.includes('logs'))throw Error('Native evidence must match the original single-rig logs scope');
 if(fleet&&(!config.sampleSeats||fleet.value.rig_id!==evidence.value.rig_id||fleet.value.rig_name!==evidence.value.rig_name||fleet.value.namespace!==config.namespace))throw Error('Fleet evidence requires matching source scope and existing sample cadence');
 if(tasks&&(!taskCursor||!config.sampleSeats||tasks.value.rig_id!==evidence.value.rig_id||tasks.value.rig_name!==evidence.value.rig_name||tasks.value.namespace!==config.namespace))throw Error('Task evidence requires matching source scope and existing sample cadence');
 let sampledAt=0;
 do{
  const now=Date.now(),sampleSeats=config.sampleSeats&&(sampledAt===0||now-sampledAt>=config.seatPollMs);
  const result=await upstream.exportQueueTransitionsOnce({...config,sampleSeats});
  if(sampleSeats&&!result.replayedPending){sampledAt=now;try{await exportNativeOnce(upstream,config,evidence,identityWriter);}catch(error){if(config.signal?.aborted||error instanceof IdentityReceiptError)throw error;process.stderr.write('[sentinel-native] projection export unavailable; original checkpoint preserved\n');}}
  if(tasks&&sampleSeats&&!result.replayedPending&&!config.signal?.aborted){
   try{const taskResult=await exportTasksOnce(upstream,config,tasks,taskCursor.read());taskCursor.commit(taskResult.next_state);}
   catch(error){if(config.signal?.aborted)throw error;process.stderr.write('[sentinel-tasks] task sample unavailable; domain cursor preserved\n');}
  }
  if(fleet&&sampleSeats&&!result.replayedPending&&!config.signal?.aborted){
   try{await exportFleetOnce(upstream,config,fleet);}
   catch(error){if(config.signal?.aborted)throw error;process.stderr.write('[sentinel-fleet] fleet sample unavailable; original checkpoint preserved\n');}
  }
  if(config.once||config.signal?.aborted)break;
  if(!result.hasMore&&!result.replayedPending)await sleep(Math.max(0,config.pollMs-(Date.now()-now)),undefined,{signal:config.signal??undefined});
 }while(!config.signal?.aborted);
}
export async function main(args=process.argv.slice(2)){
 const extra={},native=[];
 for(let i=0;i<args.length;i++){if(['--upstream','--evidence-config','--identity-receipt','--task-config','--task-state','--fleet-config'].includes(args[i])){const key=args[i],value=args[++i];if(extra[key]||!value||value.startsWith('--'))throw Error('Invalid wrapper option');extra[key]=value;}else native.push(args[i]);}
 if(!extra['--upstream']||!extra['--evidence-config'])throw Error('Require --upstream <pinned telemetry-otlp.mjs> and --evidence-config <reviewed JSON>; remaining arguments are the unchanged upstream flags');
 const path=realpathSync(extra['--upstream']);if(createHash('sha256').update(readFileSync(path)).digest('hex')!==UPSTREAM_SHA256)throw Error('Pinned upstream SHA256 mismatch');
 const upstream=await import(pathToFileURL(path).href),evidence=evidenceConfig(JSON.parse(readFileSync(extra['--evidence-config'],'utf8'))),controller=new AbortController();
 const stop=()=>controller.abort();process.once('SIGINT',stop);process.once('SIGTERM',stop);
 try{const options=upstream.parseExporterArgs(native);if(options.help){process.stdout.write(options.usage+'\n  --identity-receipt <absolute-file>  optional private mapping review artifact; not observed telemetry\n');return;}
  const identityWriter=extra['--identity-receipt']?createReceiptWriter(extra['--identity-receipt'],{producer:producerIdentity(fileURLToPath(import.meta.url),UPSTREAM_SHA256),config:upstream.normalizeConfig(options),evidence,forbiddenPaths:[path,realpathSync(extra['--evidence-config']),fileURLToPath(import.meta.url)]}):null;
  if(Boolean(extra['--task-config'])!==Boolean(extra['--task-state']))throw Error('Task config and private cursor state must be supplied together');
  const tasks=extra['--task-config']?taskConfig(JSON.parse(readFileSync(extra['--task-config'],'utf8'))):null;
  const taskCursor=tasks?cursorState(resolve(extra['--task-state']),tasks,upstream.normalizeConfig(options),readEstablishedCheckpoint(upstream,upstream.normalizeConfig(options))):null;
  const fleet=extra['--fleet-config']?fleetConfig(JSON.parse(readFileSync(extra['--fleet-config'],'utf8'))):null;
  await run(upstream,{...options,signal:controller.signal},evidence,identityWriter,tasks,taskCursor,fleet);
 }
 catch(error){if(!controller.signal.aborted)throw error;}
 finally{process.removeListener('SIGINT',stop);process.removeListener('SIGTERM',stop);}
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(()=>{process.stderr.write('[sentinel-native] exporter stopped; inspect preserved checkpoint and source availability\n');process.exitCode=1;});
