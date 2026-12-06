/** Passive graph and explicitly admitted catalog metadata at OpenRig 0.7.21.
 * Called only by the existing exporter. No full graph capture, file content,
 * spec-library refresh, commands, lifecycle changes or checkpoint writes.
 */
import {createHash} from 'node:crypto';
import {checkpointIdentity,readEstablishedCheckpoint} from './identity-receipt.mjs';

export const CONFIG_VERSION='sentinel.fleet-config/1';
export const PAYLOAD_VERSION='sentinel.fleet-evidence/1';
export const FLEET_SCOPE='sentinel.openrig.fleet';
export const SOURCE_VERSION='0.7.21';
export const SOURCE_COMMIT='255fa70888fbcb8f62df3b31c7d3b5e81e2447dc';
const MAX_BYTES=512*1024;
const token=/^[A-Za-z0-9._:-]{1,256}$/;
const slug=/^[a-z][a-z0-9-]{0,62}$/;
const catalogId=/^[A-Za-z0-9][A-Za-z0-9._:@/-]{0,255}$/;
const invalid=()=>{throw new Error('source_invalid');};
const object=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:invalid();
const safe=(x,pattern=token)=>typeof x==='string'&&pattern.test(x)?x:invalid();
const list=(x,max)=>Array.isArray(x)&&x.length<=max?x:invalid();
const count=(x,lo,hi)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi?x:invalid();
const text=x=>typeof x==='string'&&x.length>=1&&x.length<=128&&!/[\x00-\x1f\x7f]/.test(x)?x:invalid();
const nullable=(x,f=safe)=>x===null||x===undefined?null:f(x);
const bool=x=>typeof x==='boolean'?x:invalid();
const stamp=x=>{if(x==null)return null;if(typeof x!=='string'||!/^\d{4}-\d\d-\d\dT.*Z$/.test(x))return null;const n=Date.parse(x);return Number.isFinite(n)&&n>=0?String(BigInt(n)*1000000n):null;};
const exact=(raw,fields)=>{object(raw);if(Object.keys(raw).sort().join()!==fields.split(' ').sort().join())invalid();};
export function canonical(x){if(Array.isArray(x))return '['+x.map(canonical).join(',')+']';if(x&&typeof x==='object')return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';return JSON.stringify(x);}
export const digest=x=>createHash('sha256').update(canonical(x)).digest('hex');
function origin(raw){
 if(raw===null)return null;
 if(typeof raw!=='string'||raw.length>2048)invalid();
 const url=new URL(raw);
 if(url.origin!==raw||url.username||url.password||url.search||url.hash||url.pathname!=='/'||
  !(url.protocol==='https:'||url.protocol==='http:'&&['127.0.0.1','[::1]','localhost'].includes(url.hostname)))invalid();
 return raw;
}
function admittedId(x){safe(x,catalogId);if(x.split('/').some(v=>v==='.'||v==='..')||x.includes('://')||x.startsWith('rig-cwd:'))invalid();return x;}
export function fleetConfig(raw){
 exact(raw,'schema_version project_id namespace instance_id rig_id rig_name native_origin skill_ids plugin_ids ttl_seconds max_nodes max_edges max_catalog');
 if(raw.schema_version!==CONFIG_VERSION)invalid();
 for(const key of ['project_id','namespace'])safe(raw[key],slug);
 for(const key of ['instance_id','rig_id','rig_name'])safe(raw[key]);
 origin(raw.native_origin);count(raw.ttl_seconds,5,600);count(raw.max_nodes,1,128);count(raw.max_edges,0,512);count(raw.max_catalog,1,256);
 const value={...raw};
 for(const key of ['skill_ids','plugin_ids']){value[key]=list(raw[key],raw.max_catalog).map(admittedId).sort();if(new Set(value[key]).size!==value[key].length)invalid();}
 return {value,digest:digest(value)};
}

export function projectGraph(raw,cfg){
 object(raw);
 const nodes=list(raw.nodes,cfg.max_nodes).map(node=>{
  object(node);const data=object(node.data);
  if(!['rigNode','podGroup'].includes(node.type)||data.rigId!==cfg.rig_id)invalid();
  const row={id:safe(node.id),type:node.type,parent_id:nullable(node.parentId),logical_id:safe(data.logicalId),pod_id:nullable(data.podId),pod_namespace:nullable(data.podNamespace),
   role:nullable(data.role,text),runtime:nullable(data.runtime),model:nullable(data.model,text),effort:nullable(data.effort),resolved_spec_name:nullable(data.resolvedSpecName,text),profile:nullable(data.profile,text),
   status:nullable(data.status),startup_status:nullable(data.startupStatus),restore_outcome:safe(data.restoreOutcome),oriented:safe(data.oriented),
   context_used_percentage:nullable(data.contextUsedPercentage,x=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=100?x:invalid()),
   context_fresh:bool(data.contextFresh),context_availability:safe(data.contextAvailability),
   context_total_input_tokens:nullable(data.contextTotalInputTokens,x=>count(x,0,Number.MAX_SAFE_INTEGER)),
   context_total_output_tokens:nullable(data.contextTotalOutputTokens,x=>count(x,0,Number.MAX_SAFE_INTEGER)),context_source_ns:null,needs_attention:nullable(data.needsAttention,bool)};
  if(!['pending','ready','attention_required','failed',null].includes(row.startup_status)||!['resumed','rebuilt','fresh','fresh-primed','awaiting-decision','failed','attention_required','operator_recovered','n-a'].includes(row.restore_outcome)||!['verified','missing','rejected','n-a'].includes(row.oriented))invalid();
  return row;
 });
 const index=new Map(nodes.map(row=>[row.id,row]));if(index.size!==nodes.length)invalid();
 const seats=new Set(),pods=new Set();
 for(const row of nodes){
  if(row.type==='podGroup'){
   if(row.parent_id!==null||!row.pod_id||!row.pod_namespace||pods.has(row.pod_namespace))invalid();pods.add(row.pod_namespace);
  }else{
   if(seats.has(row.logical_id))invalid();seats.add(row.logical_id);
   const parent=index.get(row.parent_id);
   if(row.parent_id!==null&&(!parent||parent.type!=='podGroup'||parent.pod_id!==row.pod_id||parent.pod_namespace!==row.pod_namespace)||row.parent_id===null&&(row.pod_id!==null||row.pod_namespace!==null))invalid();
  }
 }
 const edges=list(raw.edges,cfg.max_edges).map(edge=>{object(edge);const row={id:safe(edge.id),source:safe(edge.source),target:safe(edge.target),kind:safe(edge.label)};
  if(index.get(row.source)?.type!=='rigNode'||index.get(row.target)?.type!=='rigNode')invalid();return row;});
 if(new Set(edges.map(row=>row.id)).size!==edges.length)invalid();
 return {state:'available',reason:'sample',nodes,edges,edge_semantics:'declared_topology'};
}

export function projectCatalog(raw,cfg,kind){
 const allowed=new Set(cfg[kind==='skills'?'skill_ids':'plugin_ids']),seen=new Set(),rows=[];
 for(const item of list(raw,cfg.max_catalog)){
  object(item);
  // Unadmitted entries are dropped before any descriptive/path fields are read.
  if(!allowed.has(item.id))continue;
  if(seen.has(item.id))invalid();seen.add(item.id);
  const row={id:admittedId(item.id),name:text(item.name),source:safe(item.source)};
  if(kind==='skills'){
   if(!['workspace','openrig-managed'].includes(row.source))invalid();
   row.file_count=list(item.files,4096).length;
  }else{
   if(!['vendored','claude-cache','codex-cache'].includes(row.source))invalid();
   row.version=text(item.version);row.runtimes=list(item.runtimes,2).map(x=>['claude','codex'].includes(x)?x:invalid());
   if(new Set(row.runtimes).size!==row.runtimes.length)invalid();
   row.skill_count=count(item.skillCount,0,4096);row.manifest_mtime_ns=stamp(item.lastSeenAt);
  }
  rows.push(row);
 }
 const missing_ids=[...allowed].filter(id=>!seen.has(id)).sort();
 return {state:missing_ids.length?'partial':'available',reason:missing_ids.length?'approved_resource_missing':'sample',rows:rows.sort((a,b)=>a.id.localeCompare(b.id,'en')),missing_ids};
}
function unavailable(kind,reason){
 const state=reason==='unsupported_source_version'?'unsupported':'unavailable';
 return kind==='graph'?{state,reason,nodes:[],edges:[],edge_semantics:'declared_topology'}:{state,reason,rows:[],missing_ids:[]};
}

export async function collectFleet(upstream,config,checkpoint,declared){
 const signal=AbortSignal.any([...(config.signal?[config.signal]:[]),AbortSignal.timeout(2000)]);
 config={...config,signal,timeoutMs:500,maxRetries:0};
 const cfg=declared.value,identity=checkpointIdentity(config,checkpoint);
 if(config.namespace!==cfg.namespace||checkpoint.instanceId!==cfg.instance_id||config.rigs?.length!==1||config.rigs[0]!==cfg.rig_id||!config.signals?.includes('logs'))throw new Error('fleet_binding_mismatch');
 const payload={schema_version:PAYLOAD_VERSION,project_id:cfg.project_id,namespace:cfg.namespace,instance_id:cfg.instance_id,rig_id:cfg.rig_id,rig_name:cfg.rig_name,
  native_origin:cfg.native_origin,scope_revision:declared.digest,source_version:'unknown',source_boot:null,observed_ns:'0',state:'unavailable',reasons:['source_unavailable'],
  graph:unavailable('graph','source_unavailable'),skills:unavailable('skills','not_configured'),plugins:unavailable('plugins','not_configured')};
 const read=path=>upstream.fetchSourceJson(config.sourceOrigin+path,config,MAX_BYTES);
 const boundary=async()=>{
  const [version,rigs,envelope]=await Promise.all([read('/api/health-summary/version'),read('/api/rigs'),read('/api/telemetry/v1/events?start=latest&rigId='+encodeURIComponent(cfg.rig_id))]);
  if(envelope?.schemaVersion!==1||envelope.stream!=='events')invalid();
  const inventory=list(rigs,128);
  return {version:safe(version.version),boot:safe(envelope.source?.bootEpoch),host:safe(envelope.source?.hostId),
   scope:inventory.filter(row=>row.id===cfg.rig_id).length===1&&inventory.filter(row=>row.name===cfg.rig_name).length===1&&inventory.some(row=>row.id===cfg.rig_id&&row.name===cfg.rig_name)};
 };
 let before,reason=null;
 try{before=await boundary();payload.source_version=before.version;payload.source_boot=before.boot;
  reason=before.version!==SOURCE_VERSION?'unsupported_source_version':!before.scope?'rig_scope_mismatch':before.boot!==identity.source_boot_epoch?'source_boot_changed':before.host!==identity.source_host_id?'source_host_changed':null;
 }catch{reason=config.signal?.aborted?'deadline':'source_unavailable';}
 const selected=[['graph','/api/rigs/'+encodeURIComponent(cfg.rig_id)+'/graph',raw=>projectGraph(raw,cfg)],
  ...(cfg.skill_ids.length?[['skills','/api/skills/library',raw=>projectCatalog(raw,cfg,'skills')]]:[]),
  ...(cfg.plugin_ids.length?[['plugins','/api/plugins',raw=>projectCatalog(raw,cfg,'plugins')]]:[])];
 if(!reason){
  await Promise.all(selected.map(async([domain,path,project])=>{
   try{payload[domain]=project(await read(path));}
   catch(error){payload[domain]=unavailable(domain,config.signal?.aborted?'deadline':error?.message==='source_invalid'?'source_invalid':error?.code==='source_response_too_large'?'response_too_large':'source_unavailable');}
  }));
  try{const after=await boundary();payload.source_version=after.version;payload.source_boot=after.boot;
   reason=after.version!==before.version?'unsupported_source_version':!after.scope?'rig_scope_mismatch':after.boot!==before.boot?'source_boot_changed':after.host!==before.host?'source_host_changed':null;
  }catch{reason=config.signal?.aborted?'deadline':'source_unavailable';}
 }
 try{if(canonical(checkpointIdentity(config,readEstablishedCheckpoint(upstream,config)))!==canonical(identity))reason='checkpoint_changed';}
 catch{reason='checkpoint_unavailable';}
 if(config.signal?.aborted)reason='deadline';
 if(reason)for(const [domain] of selected)payload[domain]=unavailable(domain,reason);
 payload.reasons=[...new Set(selected.map(([domain])=>payload[domain].reason).filter(x=>x!=='sample'))].sort();
 const available=selected.filter(([domain])=>['available','partial'].includes(payload[domain].state));
 payload.state=available.length===selected.length&&!payload.reasons.length?'available':available.length?'partial':reason==='unsupported_source_version'?'unsupported':'unavailable';
 payload.observed_ns=String(BigInt(Date.now())*1000000n);
 if(Buffer.byteLength(canonical(payload))>MAX_BYTES)throw new Error('fleet_payload_too_large');
 return payload;
}

export function fleetPayloadLog(payload){return {body:{stringValue:'sentinel.fleet.snapshot'},observedTimeUnixNano:payload.observed_ns,
 attributes:[{key:'sentinel.fleet.payload',value:{stringValue:JSON.stringify(payload)}}]};}
export async function exportFleetOnce(upstream,config,declared){
 const signal=AbortSignal.any([...(config.signal?[config.signal]:[]),AbortSignal.timeout(2000)]);
 const bounded={...config,signal,timeoutMs:500,maxRetries:0};
 const checkpoint=readEstablishedCheckpoint(upstream,config);
 const payload=await collectFleet(upstream,bounded,checkpoint,declared);
 const resource=upstream.buildSignalResource(config,checkpoint.instanceId,checkpoint.source?.hostId??null);
 const batch={resourceLogs:[{resource,scopeLogs:[{scope:{name:FLEET_SCOPE,version:'1'},logRecords:[fleetPayloadLog(payload)]}]}]};
 await upstream.sendOtlpSignalBatch(bounded,'logs',batch,1);
 return payload;
}
