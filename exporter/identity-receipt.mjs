/** Opt-in local review artifact; never an OTLP observation or an authenticated import. */
import {constants as fsConstants,closeSync,existsSync,fstatSync,fsyncSync,lstatSync,openSync,readFileSync,realpathSync,renameSync,unlinkSync,writeFileSync} from 'node:fs';
import {createHash,randomUUID} from 'node:crypto';
import {dirname,isAbsolute,join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

export const UPSTREAM_COMMIT='1beecce96befec880a93f60b11d83b44d7347620';
export const INVENTORY_SOURCE=Object.freeze({contract:'openrig.rig-nodes.unpaginated-array/1',reviewed_source_commit:'255fa70888fbcb8f62df3b31c7d3b5e81e2447dc'});
const UPSTREAM_SHA='c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7';
export const RECEIPT_TTL_NS=30_000_000_000n;
const MAX_BYTES=64*1024,MAX_NODES=64;
const token=/^[A-Za-z0-9._:-]{1,256}$/,hex=/^[0-9a-f]{64}$/,uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const reasons=new Set(['awaiting_sample','inventory_sample','inventory_limit','source_unavailable','source_invalid','checkpoint_changed','checkpoint_unavailable','source_boot_changed','source_host_changed','rig_scope_mismatch','unsupported_source_version','clock_regression','collection_unavailable']);
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const now=()=>String(BigInt(Date.now())*1_000_000n);
const canonical=value=>JSON.stringify(value,(_key,item)=>item&&typeof item==='object'&&!Array.isArray(item)?Object.fromEntries(Object.entries(item).sort(([a],[b])=>a.localeCompare(b))):item);
const same=(a,b)=>canonical(a)===canonical(b);
const fail=()=>{throw new IdentityReceiptError();};
const safe=value=>typeof value==='string'&&token.test(value)?value:fail();
const object=value=>value&&typeof value==='object'&&!Array.isArray(value)?value:fail();
const exact=(value,keys)=>{object(value);if(Object.keys(value).sort().join()!==keys.split(',').sort().join())fail();};
const stamp=value=>typeof value==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(value)&&BigInt(value)<=18446744073709551615n?value:fail();
const endpoint=value=>{let url;try{url=new URL(value);}catch{fail();}if(typeof value!=='string'||value.length>2048||!['http:','https:'].includes(url.protocol)||url.username||url.password||url.search||url.hash||url.href!==value)fail();return value;};

export class IdentityReceiptError extends Error {constructor(){super('identity_receipt_unavailable');}}

export function producerIdentity(wrapperPath,upstreamSha){
 const helperPath=fileURLToPath(import.meta.url),root=dirname(dirname(helperPath));
 const version=JSON.parse(readFileSync(join(root,'module.json'),'utf8')).version;
 if(typeof version!=='string'||!token.test(version)||upstreamSha!==UPSTREAM_SHA)fail();
 return {version,wrapper_sha256:sha(readFileSync(wrapperPath)),helper_sha256:sha(readFileSync(helperPath)),upstream_commit:UPSTREAM_COMMIT,upstream_sha256:upstreamSha};
}

export function readEstablishedCheckpoint(upstream,config){
 let stat;try{stat=lstatSync(config.checkpointPath);}catch{fail();}
 if(!stat.isFile()||stat.isSymbolicLink()||stat.nlink!==1||stat.uid!==process.getuid())fail();
 return upstream.readCheckpoint(config);
}

export function checkpointIdentity(config,checkpoint){
 object(checkpoint);object(checkpoint.config);object(checkpoint.source);
 if(checkpoint.configHash!==config.configHash||!hex.test(checkpoint.configHash)||!uuid.test(checkpoint.instanceId)||!hex.test(checkpoint.hmacSalt)||checkpoint.pending)fail();
 const expected={stream:config.stream,namespace:config.namespace,sourceUrl:config.sourceUrl,endpointUrl:config.endpointUrl,start:config.start,qitemId:config.qitemId,includeQitemId:config.includeQitemId,signals:config.signals,rigs:config.rigs,pseudonymizeSeats:Boolean(config.pseudonymizeSeats)};
 if(!same(checkpoint.config,expected))fail();
 return {config_sha256:checkpoint.configHash,instance_id:checkpoint.instanceId,source_host_id:safe(checkpoint.source.hostId),source_boot_epoch:safe(checkpoint.source.bootEpoch),salt:checkpoint.hmacSalt};
}

export function receiptBinding(config,checkpoint,evidence){
 const identity=checkpointIdentity(config,checkpoint);
 if(config.rigs?.length!==1||config.rigs[0]!==evidence.value.rig_id)fail();
 return {config_sha256:identity.config_sha256,source_endpoint:endpoint(config.sourceUrl),rig_id:safe(evidence.value.rig_id),instance_id:identity.instance_id,namespace:safe(config.namespace),pseudonymize_seats:Boolean(config.pseudonymizeSeats),source_host_id:identity.source_host_id,source_boot_epoch:identity.source_boot_epoch};
}

function validateInventorySource(value){
 exact(value,'contract,reviewed_source_commit,response_count');
 if(value.contract!==INVENTORY_SOURCE.contract||value.reviewed_source_commit!==INVENTORY_SOURCE.reviewed_source_commit||value.response_count!==null&&(!Number.isInteger(value.response_count)||value.response_count<0||value.response_count>MAX_NODES))fail();
 return value;
}

export function mappingProjection(nodes,upstream,config,checkpoint,rigId,inventorySource){
 if(!Array.isArray(nodes)||nodes.length>MAX_NODES)fail();
 validateInventorySource(inventorySource);if(inventorySource.response_count!==nodes.length)fail();
 const rawIds=new Set(),exportedIds=new Set(),mappings=[];
 for(const node of nodes){
  object(node);const raw=safe(node.nodeId);
  if(raw.length>128||node.rigId!==rigId||rawIds.has(raw))fail();
  const exported=config.pseudonymizeSeats?safe(upstream.pseudonymize(checkpoint.hmacSalt,'seat-node',raw)):raw;
  if(exportedIds.has(exported))fail();rawIds.add(raw);exportedIds.add(exported);
  mappings.push({raw_node_id:raw,exported_node_id:exported});
 }
 mappings.sort((a,b)=>a.raw_node_id.localeCompare(b.raw_node_id,'en'));
 return {state:'available',reason:'inventory_sample',completeness:'complete_inventory_response',inventory_source:{...inventorySource},mappings};
}

export function makeReceipt(producer,binding,started,sourceVersion,result){
 const completed=now(),clockRegressed=BigInt(completed)<BigInt(started);
 return validateReceipt({schema_version:'1.1.0',kind:'derived_identity_mapping',receipt_id:randomUUID(),state:clockRegressed?'unavailable':result.state,reason:clockRegressed?'clock_regression':result.reason,started_ns:started,completed_ns:completed,valid_until_ns:String(BigInt(completed)+RECEIPT_TTL_NS),producer,binding,source_version:sourceVersion,completeness:clockRegressed?'unavailable':result.completeness,inventory_source:clockRegressed?{...INVENTORY_SOURCE,response_count:null}:result.inventory_source,mappings:clockRegressed?[]:result.mappings});
}

export const unavailableMapping=reason=>({state:'unavailable',reason,completeness:'unavailable',inventory_source:{...INVENTORY_SOURCE,response_count:null},mappings:[]});
export const receiptNow=now;

export function validateReceipt(value){
 const legacy=value?.schema_version==='1.0.0';
 exact(value,'schema_version,kind,receipt_id,state,reason,started_ns,completed_ns,valid_until_ns,producer,binding,source_version,completeness,mappings'+(legacy?'':',inventory_source'));
 if(!['1.0.0','1.1.0'].includes(value.schema_version)||value.kind!=='derived_identity_mapping'||!uuid.test(value.receipt_id)||!(legacy?['available','partial','unavailable']:['available','unavailable']).includes(value.state)||!reasons.has(value.reason))fail();
 stamp(value.started_ns);stamp(value.completed_ns);stamp(value.valid_until_ns);
 if(BigInt(value.valid_until_ns)!==BigInt(value.completed_ns)+RECEIPT_TTL_NS||(BigInt(value.completed_ns)<BigInt(value.started_ns)&&(value.state!=='unavailable'||value.reason!=='clock_regression')))fail();
 exact(value.producer,'version,wrapper_sha256,helper_sha256,upstream_commit,upstream_sha256');safe(value.producer.version);
 for(const key of ['wrapper_sha256','helper_sha256','upstream_sha256'])if(!hex.test(value.producer[key]))fail();
 if(value.producer.upstream_commit!==UPSTREAM_COMMIT||value.producer.upstream_sha256!==UPSTREAM_SHA)fail();
 exact(value.binding,'config_sha256,source_endpoint,rig_id,instance_id,namespace,pseudonymize_seats,source_host_id,source_boot_epoch');
 const b=value.binding;if(!hex.test(b.config_sha256)||!uuid.test(b.instance_id)||typeof b.pseudonymize_seats!=='boolean')fail();
 endpoint(b.source_endpoint);for(const key of ['rig_id','namespace','source_host_id','source_boot_epoch'])safe(b[key]);safe(value.source_version);
 if(!Array.isArray(value.mappings)||value.mappings.length>MAX_NODES)fail();
 const raw=new Set(),exported=new Set();for(const row of value.mappings){exact(row,'raw_node_id,exported_node_id');safe(row.raw_node_id);safe(row.exported_node_id);if(row.raw_node_id.length>128||raw.has(row.raw_node_id)||exported.has(row.exported_node_id)||(!b.pseudonymize_seats&&row.raw_node_id!==row.exported_node_id)||(b.pseudonymize_seats&&!/^[0-9a-f]{32}$/.test(row.exported_node_id)))fail();raw.add(row.raw_node_id);exported.add(row.exported_node_id);}
 if(value.state==='unavailable'&&(value.completeness!=='unavailable'||value.mappings.length||['inventory_sample','inventory_limit'].includes(value.reason))||value.state!=='unavailable'&&value.source_version!=='0.7.21')fail();
 if(legacy){
  if(value.state==='partial'&&(value.completeness!=='limit_reached'||value.mappings.length!==MAX_NODES||value.reason!=='inventory_limit')||value.state==='available'&&(value.completeness!=='bounded_inventory'||value.mappings.length>=MAX_NODES||value.reason!=='inventory_sample'))fail();
 }else{
  validateInventorySource(value.inventory_source);
  if(value.state==='available'&&(value.completeness!=='complete_inventory_response'||value.reason!=='inventory_sample'||value.inventory_source.response_count!==value.mappings.length)||value.state==='unavailable'&&value.inventory_source.response_count!==null)fail();
 }
 return value;
}

function privateDirectory(path){const stat=lstatSync(path);if(!stat.isDirectory()||stat.isSymbolicLink()||stat.uid!==process.getuid()||(stat.mode&0o777)!==0o700||realpathSync(path)!==path)fail();return stat;}
function pathExists(path){try{lstatSync(path);return true;}catch(error){if(error.code==='ENOENT')return false;throw error;}}
function privateFile(path){const stat=lstatSync(path);if(!stat.isFile()||stat.isSymbolicLink()||stat.nlink!==1||stat.uid!==process.getuid()||(stat.mode&0o777)!==0o600||stat.size>MAX_BYTES)fail();return stat;}
function readPrivate(path){
 const stat=privateFile(path),fd=openSync(path,fsConstants.O_RDONLY|fsConstants.O_NOFOLLOW);
 try{const opened=fstatSync(fd);if(opened.dev!==stat.dev||opened.ino!==stat.ino)fail();const bytes=readFileSync(fd);if(bytes.length>MAX_BYTES)fail();const value=validateReceipt(JSON.parse(bytes));if(JSON.stringify(value,null,2)+'\n'!==bytes.toString())fail();return {value,digest:sha(bytes)};}finally{closeSync(fd);}
}

/** Local-account custody only. Other processes running as the owner remain trusted. */
export function createReceiptWriter(path,{producer,config,evidence,forbiddenPaths=[]}){
 if(typeof path!=='string'||!isAbsolute(path)||resolve(path)!==path)fail();
 const directory=dirname(path),parent=privateDirectory(directory);
 const forbidden=[config.checkpointPath,...forbiddenPaths].filter(Boolean).map(p=>existsSync(p)?realpathSync(p):resolve(p));
 if(forbidden.includes(path))fail();
 let previous=pathExists(path)?readPrivate(path):null;
 const sameScope=receipt=>receipt.schema_version==='1.1.0'&&same(receipt.producer,producer)&&receipt.binding.config_sha256===config.configHash&&receipt.binding.source_endpoint===config.sourceUrl&&receipt.binding.rig_id===evidence.value.rig_id&&receipt.binding.namespace===config.namespace&&receipt.binding.pseudonymize_seats===Boolean(config.pseudonymizeSeats);
 if(previous&&!sameScope(previous.value))fail();
 function write(receipt,canPublish=()=>true){
  validateReceipt(receipt);if(!sameScope(receipt))fail();
  if(previous&&!same(previous.value.binding,receipt.binding))fail();
  const currentParent=privateDirectory(directory);if(currentParent.dev!==parent.dev||currentParent.ino!==parent.ino)fail();
  const current=pathExists(path)?readPrivate(path):null;
  if(current?.digest!==previous?.digest)fail();
  if(receipt.state!=='unavailable'&&!canPublish())receipt=makeReceipt(producer,receipt.binding,receipt.started_ns,receipt.source_version,unavailableMapping('collection_unavailable'));
  let bytes=JSON.stringify(receipt,null,2)+'\n';if(Buffer.byteLength(bytes)>MAX_BYTES)fail();
  const temporary=join(directory,'.sentinel-identity-'+randomUUID()+'.tmp');let fd;
  try{
   fd=openSync(temporary,fsConstants.O_WRONLY|fsConstants.O_CREAT|fsConstants.O_EXCL|fsConstants.O_NOFOLLOW,0o600);writeFileSync(fd,bytes);fsyncSync(fd);closeSync(fd);fd=undefined;
   const check=pathExists(path)?readPrivate(path):null;if(check?.digest!==previous?.digest)fail();
   if(receipt.state!=='unavailable'&&!canPublish()){
    receipt=makeReceipt(producer,receipt.binding,receipt.started_ns,receipt.source_version,unavailableMapping('collection_unavailable'));bytes=JSON.stringify(receipt,null,2)+'\n';
    fd=openSync(temporary,fsConstants.O_WRONLY|fsConstants.O_TRUNC|fsConstants.O_NOFOLLOW);writeFileSync(fd,bytes);fsyncSync(fd);closeSync(fd);fd=undefined;
   }
   renameSync(temporary,path);const dirFd=openSync(directory,fsConstants.O_RDONLY);try{fsyncSync(dirFd);}finally{closeSync(dirFd);}
   previous={value:receipt,digest:sha(bytes)};
  }finally{if(fd!==undefined)closeSync(fd);if(existsSync(temporary))unlinkSync(temporary);}
  return previous.digest;
 }
 return {
  write,
  invalidate(reason='awaiting_sample'){
   if(previous)write(makeReceipt(producer,previous.value.binding,now(),previous.value.source_version,unavailableMapping(reason)));
  },
  producer,
 };
}
