/** Metadata-only work projection using reviewed OpenRig 0.7.21 public reads.
 * Called by the existing pinned exporter process. It never launches a daemon,
 * scans a database, follows freeform tags, or turns a queue close into proof.
 */
import {createHash,randomUUID} from 'node:crypto';
import {constants,closeSync,existsSync,fsyncSync,fstatSync,lstatSync,openSync,readFileSync,realpathSync,renameSync,unlinkSync,writeFileSync} from 'node:fs';
import {dirname,isAbsolute,join,resolve} from 'node:path';

export const CONFIG_VERSION='sentinel.task-evidence-config/1';
export const PAYLOAD_VERSION='sentinel.task-evidence/1';
export const TASK_SCOPE='sentinel.openrig.tasks';
const token=/^[A-Za-z0-9._:-]{1,256}$/;
const slug=/^[a-z][a-z0-9-]{0,62}$/;
const states=new Set(['pending','in-progress','done','blocked','failed','denied','canceled','handed-off']);
const object=x=>x&&typeof x==='object'&&!Array.isArray(x)?x:invalid();
const invalid=()=>{throw new Error('source_invalid');};
const safe=(x,pattern=token)=>typeof x==='string'&&pattern.test(x)?x:invalid();
const list=(x,max)=>Array.isArray(x)&&x.length<=max?x:invalid();
const count=(x,lo,hi)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi?x:invalid();
const stamp=x=>{if(x==null)return null;if(typeof x!=='string'||!/^\d{4}-\d\d-\d\d[T ]/.test(x))return null;const explicit=/[Zz]|[+-]\d\d:\d\d$/.test(x)?x:x.replace(' ','T')+'Z';const n=Date.parse(explicit);return Number.isFinite(n)&&n>=0?String(BigInt(n)*1000000n):null;};
export function canonical(x){if(Array.isArray(x))return '['+x.map(canonical).join(',')+']';if(x&&typeof x==='object')return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';return JSON.stringify(x);}
export const digest=x=>createHash('sha256').update(canonical(x)).digest('hex');

export function taskConfig(raw){
 object(raw);
 const fields='schema_version project_id namespace instance_id rig_id rig_name root_ids max_nodes max_depth max_pages ttl_seconds collect_events collect_tenures'.split(' ').sort();
 if(Object.keys(raw).sort().join()!==fields.join()||raw.schema_version!==CONFIG_VERSION)invalid();
 for(const k of ['project_id','namespace'])safe(raw[k],slug);
 for(const k of ['instance_id','rig_id','rig_name'])safe(raw[k]);
 const roots=list(raw.root_ids,32).map(x=>safe(x)).sort();
 if(!roots.length||new Set(roots).size!==roots.length)invalid();
 count(raw.max_nodes,roots.length,256);count(raw.max_depth,1,32);count(raw.max_pages,1,4);count(raw.ttl_seconds,5,600);
 if(typeof raw.collect_events!=='boolean'||typeof raw.collect_tenures!=='boolean')invalid();
 const value={...raw,root_ids:roots};return {value,digest:digest(value)};
}

/** A root authorizes itself; every additional row needs a retained native link.
 * No qitem body, summary, evidenceRef, title, path or native address is emitted.
 */
export function projectTasks(raw,cfg,hash){
 const rows=list(raw,cfg.max_nodes+1),index=new Map(),reasons=new Set(['bounded_source_window']);
 for(const r of rows){object(r);safe(r.qitemId);if(index.has(r.qitemId))invalid();
  if(!states.has(r.state)||!Array.isArray(r.fieldsElided)||!r.fieldsElided.includes('body')||Object.hasOwn(r,'body')||Object.hasOwn(r,'evidenceRef'))invalid();
  if(r.handedOffFrom!==null&&r.handedOffFrom!==undefined)safe(r.handedOffFrom);
  index.set(r.qitemId,r);
 }
 if(rows.length>cfg.max_nodes)reasons.add('row_limit');
 const roots=new Set(cfg.root_ids),admitted=new Map();
 for(const root of roots)if(!index.has(root))reasons.add('root_missing');
 for(const id of index.keys()){
  let current=id,depth=0,root=null;const seen=new Set();
  // Check the complete available chain for cycles even if a configured root is
  // encountered; a corrupted cycle must not become an authorized anchor.
  while(current!=null&&index.has(current)){
   if(seen.has(current)){root=null;reasons.add('cycle');break;}
   seen.add(current);if(root===null&&roots.has(current))root=current;
   current=index.get(current).handedOffFrom??null;
   if(++depth>cfg.max_nodes+1){root=null;reasons.add('cycle');break;}
  }
  if(root===null){reasons.add('unproven_membership');continue;}
  current=id;depth=0;while(current!==root){current=index.get(current)?.handedOffFrom;if(++depth>cfg.max_depth)break;}
  if(depth>cfg.max_depth){reasons.add('depth_limit');continue;}
  admitted.set(id,{root,depth});
 }
 const selected=[...admitted].sort((a,b)=>a[1].depth-b[1].depth||a[0].localeCompare(b[0]));
 const kept=new Set(),out=[];
 for(const [id,{root}] of selected){
  if(out.length===cfg.max_nodes){reasons.add('row_limit');break;}
  const r=index.get(id),parent=roots.has(id)?null:r.handedOffFrom;
  if(parent!==null&&!kept.has(parent)){reasons.add('unproven_membership');continue;}
  if(r.destinationSession!=null&&(typeof r.destinationSession!=='string'||!r.destinationSession.length||r.destinationSession.length>512))invalid();
  out.push({id,root_id:root,handed_off_from:parent,owner_address:r.destinationSession?hash('task-owner-address',r.destinationSession):null,
   state:r.state,created_ns:stamp(r.tsCreated),updated_ns:stamp(r.tsUpdated),claimed_ns:stamp(r.claimedAt),proof_status:'unsupported_by_compact_source'});
  kept.add(id);
 }
 return {tasks:out,state:reasons.size>1?'partial':'available',reasons:[...reasons].sort()};
}

function unavailable(reason='not_configured',unsupported=false){return {state:unsupported?'unsupported':'unavailable',reason,pages:0,has_more:false,rows:[]};}

function finitePage(raw,stream,boot,cfg,hash,nodeId=null,taskId=null,taskIds=new Set()){
 object(raw);if(raw.schemaVersion!==1||raw.stream!==stream||raw.source?.bootEpoch!==boot||raw.coverage?.historyCompleteness!=='unknown')invalid();
 object(raw.page);object(raw.coverage);
 if(!['retained_window','partial','unavailable'].includes(raw.coverage.status)||typeof raw.page.hasMore!=='boolean')invalid();
 const input=list(raw.rows,128),seen=new Set(),rows=[];
 if(raw.coverage.status==='unavailable'&&input.length)invalid();
 for(const r of input){
  object(r);const id=safe(stream==='events'?r.seq:stream==='tenures'?r.generationOrdinal:r.transitionId);
  if(!/^[1-9][0-9]{0,18}$/.test(id))invalid();
  if(seen.has(id))invalid();seen.add(id);
  if(stream==='events'){
   if(r.rigId!==cfg.rig_id)invalid();
   rows.push({id,node_id:r.nodeId==null?null:hash('task-node',safe(r.nodeId)),type:r.type==null?null:safe(r.type),recorded_ns:stamp(r.createdAt)});
  }else if(stream==='tenures'){
   if(r.nodeId!==nodeId)invalid();
   rows.push({id,node_id:hash('task-node',safe(r.nodeId)),generation_id:r.generationUuid==null?null:hash('task-generation',safe(r.generationUuid)),kind:r.kind==null?null:safe(r.kind),recorded_ns:stamp(r.bootAt)});
  }else{
   if(r.qitemId!==taskId||!taskIds.has(r.qitemId)||!states.has(r.state))invalid();
   const provenances=new Set(['transport:v1','relay:v1','claimed:v1','origin-unknown:v1','principal:v1']);
   const closures=new Set(['handed_off_to','blocked_on','denied','canceled','no-follow-on','escalation','superseded']);
   if(r.actorSession!=null&&(typeof r.actorSession!=='string'||r.actorSession.length>512||!r.actorSession.length))invalid();
   rows.push({id,qitem_id:r.qitemId,state:r.state,actor_address:r.actorSession==null?null:hash('task-owner-address',r.actorSession),
    identity_provenance:provenances.has(r.identityProvenance)?r.identityProvenance:null,closure_reason:closures.has(r.closureReason)?r.closureReason:null,
    closure_target_id:taskIds.has(r.closureTarget)?r.closureTarget:null,recorded_ns:stamp(r.createdAt)});
  }
 }
 const cursor=raw.page.nextCursor;
 if(cursor!==null&&(typeof cursor!=='string'||cursor.length>2048||!/^[A-Za-z0-9_-]+$/.test(cursor)))invalid();
 if(raw.page.hasMore&&!cursor)invalid();
 return {rows,cursor,hasMore:raw.page.hasMore,partial:raw.coverage.status!=='retained_window'};
}

/** One bounded attempt. Progress is returned separately and committed by the
 * caller only after receiver acknowledgment; the upstream checkpoint is intact.
 */
export async function collectTasks(upstream,config,checkpoint,declared,previous={}){
 const cfg=declared.value;
 if(config.namespace!==cfg.namespace||checkpoint.instanceId!==cfg.instance_id)throw new Error('task_binding_mismatch');
 const hash=(domain,value)=>upstream.pseudonymize(checkpoint.hmacSalt,domain,value);
 const read=path=>upstream.fetchSourceJson(config.sourceOrigin+path,config,512*1024);
 const payload={schema_version:PAYLOAD_VERSION,project_id:cfg.project_id,namespace:cfg.namespace,instance_id:cfg.instance_id,
  scope_revision:declared.digest,source_version:'unknown',source_boot:null,observed_ns:'0',state:'unavailable',reasons:['source_unavailable'],
  roots:cfg.root_ids,tasks:[],events:unavailable(),tenures:unavailable(),transitions:unavailable()};
 let next={schema_version:'sentinel.task-cursors/1',scope_revision:declared.digest,source_boot:null,events:null,tenures:{},tenure_index:0,transitions:{},transition_index:0};
 const boundary=async()=>{
  const [version,rigs,envelope]=await Promise.all([read('/api/health-summary/version'),read('/api/rigs'),read('/api/telemetry/v1/events?start=latest&rigId='+encodeURIComponent(cfg.rig_id))]);
  if(envelope?.schemaVersion!==1||envelope.stream!=='events'||!envelope.source?.bootEpoch)invalid();
  return {version:safe(version.version),boot:safe(envelope.source.bootEpoch),host:envelope.source.hostId,
   scope:list(rigs,128).filter(r=>r.id===cfg.rig_id&&r.name===cfg.rig_name).length===1};
 };
 let before,reason=null;
 try{
  before=await boundary();payload.source_version=before.version;payload.source_boot=before.boot;
  reason=before.version!=='0.7.21'?'unsupported_source_version':!before.scope?'rig_scope_mismatch':
   checkpoint.source?.bootEpoch!==before.boot||checkpoint.source?.hostId!==before.host?'source_boot_changed':null;
  if(reason)throw new Error(reason);
  next.source_boot=before.boot;
  if(previous.scope_revision===declared.digest&&previous.source_boot===before.boot){
   if(previous.events!==null&&previous.events!==undefined&&(typeof previous.events!=='string'||previous.events.length>2048||!/^[A-Za-z0-9_-]+$/.test(previous.events)))invalid();
   next.events=previous.events??null;
   object(previous.tenures??{});for(const [id,cursor]of Object.entries(previous.tenures??{})){
    safe(id);if(cursor!==null&&(typeof cursor!=='string'||cursor.length>2048||!/^[A-Za-z0-9_-]+$/.test(cursor)))invalid();
   }
   if(Object.keys(previous.tenures??{}).length>64)invalid();
   next.tenures={...(previous.tenures??{})};next.tenure_index=count(previous.tenure_index??0,0,63);
   object(previous.transitions??{});for(const [id,cursor]of Object.entries(previous.transitions??{})){
    safe(id);if(cursor!==null&&(typeof cursor!=='string'||cursor.length>2048||!/^[A-Za-z0-9_-]+$/.test(cursor)))invalid();
   }
   if(Object.keys(previous.transitions??{}).length>cfg.max_nodes)invalid();
   next.transitions={...(previous.transitions??{})};next.transition_index=count(previous.transition_index??0,0,255);
  }
  const queue=await read('/api/queue/list?compact=1&limit='+String(cfg.max_nodes+1));
  Object.assign(payload,projectTasks(queue,cfg,hash));
  if(cfg.collect_events){
   const domain={state:'available',reason:'history_unknown',pages:0,has_more:false,rows:[]};
   let cursor=next.events;
   try{
    for(let i=0;i<cfg.max_pages;i++){
     const url='/api/telemetry/v1/events?rigId='+encodeURIComponent(cfg.rig_id)+'&limit=128&'+(cursor?'cursor='+encodeURIComponent(cursor):'start=retained');
     const page=finitePage(await read(url),'events',before.boot,cfg,hash);domain.pages++;domain.rows.push(...page.rows);domain.has_more=page.hasMore;cursor=page.cursor;
     if(page.partial)domain.state='partial';if(!page.hasMore)break;
    }
    if(domain.has_more){domain.state='partial';domain.reason='row_limit';}
    next.events=cursor;payload.events=domain;
   }catch{payload.events=unavailable('source_unavailable');}
  }
  if(cfg.collect_tenures){
   const savedTenures={...next.tenures},savedIndex=next.tenure_index;
   try{
    const inventory=list(await read('/api/rigs/'+encodeURIComponent(cfg.rig_id)+'/nodes'),64);
    const ids=inventory.map(r=>safe(r.nodeId)).sort();if(new Set(ids).size!==ids.length)invalid();
    const domain={state:'available',reason:'history_unknown',pages:0,has_more:false,rows:[]};
    if(ids.length){
     const start=next.tenure_index%ids.length;
     for(let i=0;i<Math.min(ids.length,cfg.max_pages);i++){
      const id=ids[(start+i)%ids.length],cursor=next.tenures[id]??null;
      const page=finitePage(await read('/api/telemetry/v1/nodes/'+encodeURIComponent(id)+'/tenures?limit=128'+(cursor?'&cursor='+encodeURIComponent(cursor):'')),'tenures',before.boot,cfg,hash,id);
      domain.pages++;domain.rows.push(...page.rows);domain.has_more ||= page.hasMore;if(page.partial)domain.state='partial';next.tenures[id]=page.cursor;
     }
     next.tenure_index=(start+domain.pages)%ids.length;
     next.tenures=Object.fromEntries(Object.entries(next.tenures).filter(([id])=>ids.includes(id)));
     if(ids.length>domain.pages||domain.has_more){domain.state='partial';domain.reason='row_limit';domain.has_more=true;}
    }
    payload.tenures=domain;
   }catch{next.tenures=savedTenures;next.tenure_index=savedIndex;payload.tenures=unavailable('source_unavailable');}
  }
  const savedTransitions={...next.transitions},savedIndex=next.transition_index;
  try{
   const ids=payload.tasks.map(r=>r.id).sort(),taskIds=new Set(ids),domain={state:'available',reason:'history_unknown',pages:0,has_more:false,rows:[]};
   if(ids.length){
    const start=next.transition_index%ids.length;
    const pages=cfg.max_pages;
    for(let i=0;i<Math.min(ids.length,pages);i++){
     const id=ids[(start+i)%ids.length],cursor=next.transitions[id]??null;
     const page=finitePage(await read('/api/telemetry/v1/queue-transitions?qitemId='+encodeURIComponent(id)+'&limit=128&'+(cursor?'cursor='+encodeURIComponent(cursor):'start=retained')),'queue-transitions',before.boot,cfg,hash,null,id,taskIds);
     domain.pages++;domain.rows.push(...page.rows);domain.has_more ||=page.hasMore;if(page.partial)domain.state='partial';next.transitions[id]=page.cursor;
    }
    next.transition_index=(start+domain.pages)%ids.length;next.transitions=Object.fromEntries(Object.entries(next.transitions).filter(([id])=>taskIds.has(id)));
    if(ids.length>domain.pages||domain.has_more){domain.state='partial';domain.reason='row_limit';domain.has_more=true;}
   }
   payload.transitions=domain;
  }catch{next.transitions=savedTransitions;next.transition_index=savedIndex;payload.transitions=unavailable('source_unavailable');}
  const after=await boundary();
  reason=after.version!==before.version?'unsupported_source_version':!after.scope?'rig_scope_mismatch':
   after.boot!==before.boot||after.host!==before.host?'source_boot_changed':null;
  if(reason)throw new Error(reason);
 }catch(error){
  reason??=error?.message==='source_invalid'?'source_invalid':'source_unavailable';
  payload.state=reason==='unsupported_source_version'?'unsupported':'unavailable';payload.reasons=[reason];payload.tasks=[];
  payload.events=unavailable(reason,payload.state==='unsupported');payload.tenures=unavailable(reason,payload.state==='unsupported');payload.transitions=unavailable(reason,payload.state==='unsupported');
  next=previous;
 }
 payload.observed_ns=String(BigInt(Date.now())*1000000n);
 if(Buffer.byteLength(canonical(payload))>512*1024)throw new Error('task_payload_too_large');
 return {payload,next_state:next};
}

export function taskPayloadLog(payload){return {body:{stringValue:'sentinel.task.snapshot'},observedTimeUnixNano:payload.observed_ns,
 attributes:[{key:'sentinel.task.payload',value:{stringValue:canonical(payload)}}]};}

export async function exportTasksOnce(upstream,config,declared,previous={}){
 const signal=AbortSignal.any([...(config.signal?[config.signal]:[]),AbortSignal.timeout(5000)]);
 const bounded={...config,signal,timeoutMs:500,maxRetries:0};
 const checkpoint=upstream.readCheckpoint(config);
 const result=await collectTasks(upstream,bounded,checkpoint,declared,previous);
 const resource=upstream.buildSignalResource(config,checkpoint.instanceId,checkpoint.source?.hostId??null);
 const receipt=await upstream.sendOtlpSignalBatch(bounded,'logs',{resourceLogs:[{resource,scopeLogs:[{scope:{name:TASK_SCOPE,version:'1'},logRecords:[taskPayloadLog(result.payload)]}]}]},1);
 if(receipt?.outcome!=='exported'||receipt.rejectedCount!==0||receipt.droppedCount!==0)throw new Error('task_receipt_unconfirmed');
 return result;
}

/** Private sidecar for this optional domain, never the upstream checkpoint.
 * CAS and same-owner/private path checks prevent overwriting a changed file.
 * One producer owns it. Changing source/config binding requires a new sidecar.
 */
export function cursorState(path,declared,config,checkpoint){
 if(typeof path!=='string'||!isAbsolute(path)||resolve(path)!==path||path===resolve(config.checkpointPath))invalid();
 const parent=dirname(path),parentStat=lstatSync(parent);
 if(!parentStat.isDirectory()||parentStat.isSymbolicLink()||realpathSync(parent)!==parent||parentStat.uid!==process.getuid()||(parentStat.mode&0o777)!==0o700)invalid();
 const binding=digest({scope:declared.digest,source:config.sourceOrigin,upstream_config:config.configHash,instance:checkpoint.instanceId,salt_sha256:digest(checkpoint.hmacSalt)});
 const read=()=>{
  if(!existsSync(path))return null;
  const st=lstatSync(path);if(st.isSymbolicLink()||!st.isFile()||st.nlink!==1||st.uid!==process.getuid()||(st.mode&0o777)!==0o600||st.size>768*1024)invalid();
  const fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW);
  try{const f=fstatSync(fd);if(f.ino!==st.ino||f.dev!==st.dev)invalid();const bytes=readFileSync(fd);if(bytes.length>768*1024)invalid();const body=JSON.parse(bytes);
   if(body.schema_version!=='sentinel.task-cursor-file/1'||body.binding!==binding||Object.keys(body).sort().join()!=='binding,schema_version,state')invalid();object(body.state);
   return {body,digest:digest(body)};
  }finally{closeSync(fd);}
 };
 let previous=read();
 return {read:()=>previous?.body.state??{},commit(state){
  object(state);const now=lstatSync(parent);if(now.ino!==parentStat.ino||now.dev!==parentStat.dev||realpathSync(parent)!==parent)invalid();
  if(read()?.digest!==previous?.digest)invalid();
  const body={schema_version:'sentinel.task-cursor-file/1',binding,state},bytes=canonical(body)+'\n';if(Buffer.byteLength(bytes)>768*1024)invalid();
  const temporary=join(parent,'.sentinel-task-'+randomUUID()+'.tmp');let fd;
  try{fd=openSync(temporary,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL|constants.O_NOFOLLOW,0o600);writeFileSync(fd,bytes);fsyncSync(fd);closeSync(fd);fd=undefined;
   if(read()?.digest!==previous?.digest)invalid();renameSync(temporary,path);const directoryFd=openSync(parent,constants.O_RDONLY);try{fsyncSync(directoryFd);}finally{closeSync(directoryFd);}
   previous={body,digest:digest(body)};
  }finally{if(fd!==undefined)closeSync(fd);if(existsSync(temporary))unlinkSync(temporary);}
 }};
}
