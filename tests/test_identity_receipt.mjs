import assert from 'node:assert/strict';
import test from 'node:test';
import {createHash} from 'node:crypto';
import {chmodSync,linkSync,lstatSync,mkdtempSync,readFileSync,readdirSync,realpathSync,rmSync,symlinkSync,unlinkSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {collectNative,evidenceConfig,exportNativeOnce,main,run,UPSTREAM_SHA256} from '../exporter/native-evidence.mjs';
import {INVENTORY_SOURCE,checkpointIdentity,createReceiptWriter,makeReceipt,mappingProjection,producerIdentity,readEstablishedCheckpoint,receiptBinding,receiptNow,RECEIPT_TTL_NS,unavailableMapping,validateReceipt} from '../exporter/identity-receipt.mjs';

const evidence=evidenceConfig({schema_version:'1.0.0',rig_id:'rig-fixture',rig_name:'fixture',mission_ids:[]});
const producer=producerIdentity(fileURLToPath(new URL('../exporter/native-evidence.mjs',import.meta.url)),UPSTREAM_SHA256);
const hash=(salt,domain,value)=>createHash('sha256').update(salt+'\0'+domain+'\0'+value).digest('hex').slice(0,32);
const inventorySource=count=>({...INVENTORY_SOURCE,response_count:count});
function fixture(t,{pseudonymize=true}={}){
 const directory=mkdtempSync(join(realpathSync(tmpdir()),'sentinel-identity-'));chmodSync(directory,0o700);t.after(()=>rmSync(directory,{recursive:true,force:true}));
 const config={stream:'queue-transitions',namespace:'fixture',sourceUrl:'http://127.0.0.1:43100/api/telemetry/v1/queue-transitions',sourceOrigin:'http://127.0.0.1:43100',endpointUrl:'http://127.0.0.1:43101/v1/logs',start:'latest',qitemId:null,includeQitemId:false,signals:['logs','metrics'],rigs:['rig-fixture'],pseudonymizeSeats:pseudonymize,checkpointPath:join(directory,'checkpoint.json'),configHash:'c'.repeat(64),sampleSeats:true,seatPollMs:5000,pollMs:2000,once:true};
 const checkpoint={schemaVersion:2,configHash:config.configHash,instanceId:'d2e4088e-8dad-4b38-80ce-4e314ae70953',source:{hostId:'host-a',bootEpoch:'boot-a',sequenceSpaceId:null},hmacSalt:'a'.repeat(64),pending:null,config:Object.fromEntries(['stream','namespace','sourceUrl','endpointUrl','start','qitemId','includeQitemId','signals','rigs','pseudonymizeSeats'].map(key=>[key,config[key]]))};
 writeFileSync(config.checkpointPath,'{}',{mode:0o600});
 const path=join(directory,'identity.json'),calls=[];
 let reads=0;
 const upstream={normalizeConfig:value=>value,pseudonymize:hash,readCheckpoint:()=>{reads++;return structuredClone(checkpoint);},async exportQueueTransitionsOnce(){return {hasMore:false,replayedPending:false};},
  async fetchSourceJson(url){const parsed=new URL(url),route=parsed.pathname;calls.push(route);
   if(route==='/api/health-summary/version')return {version:'0.7.21'};
   if(route==='/api/rigs')return [{id:'rig-fixture',name:'fixture'}];
   if(route==='/api/telemetry/v1/events')return {schemaVersion:1,stream:'events',source:{bootEpoch:'boot-a',hostId:'host-a'}};
   if(route==='/api/rigs/rig-fixture/nodes')return [{nodeId:'native-seat',rigId:'rig-fixture',privateBody:'NEVER_INCLUDE'}];
   if(route==='/api/queue/outbox/list')return [];
   if(route==='/api/health')return {schema:'openrig.health-list/v0alpha1',truncated:false,total:0,records:[],coverage:[]};
   assert.fail(route);
  },buildSignalResource:()=>({attributes:[]}),async sendOtlpSignalBatch(_config,_signal,batch){this.batch=batch;}
 };
 const writer=()=>createReceiptWriter(path,{producer,config,evidence,forbiddenPaths:[]});
 return {directory,path,config,checkpoint,upstream,calls,writer,read:()=>JSON.parse(readFileSync(path,'utf8')),reads:()=>reads};
}

test('opt-in receipt is separate from OTLP, has exact bindings and contains no checkpoint secrets',async t=>{
 const f=fixture(t);await exportNativeOnce(f.upstream,f.config,evidence,f.writer());const receipt=f.read();
 assert.equal(receipt.schema_version,'1.1.0');assert.equal(receipt.state,'available');assert.equal(receipt.kind,'derived_identity_mapping');assert.equal(receipt.mappings[0].exported_node_id,hash(f.checkpoint.hmacSalt,'seat-node','native-seat'));assert.equal(receipt.binding.instance_id,f.checkpoint.instanceId);
 assert.equal(receipt.completeness,'complete_inventory_response');assert.deepEqual(receipt.inventory_source,inventorySource(1));
 assert.equal(receipt.producer.upstream_sha256,UPSTREAM_SHA256);assert.equal(receipt.binding.source_endpoint,f.config.sourceUrl);assert.equal(BigInt(receipt.valid_until_ns)-BigInt(receipt.completed_ns),RECEIPT_TTL_NS);
 const artifact=JSON.stringify(receipt),otlp=JSON.stringify(f.upstream.batch);
 for(const secret of ['hmacSalt',f.checkpoint.hmacSalt,'NEVER_INCLUDE',f.config.checkpointPath])assert.ok(!artifact.includes(secret));
 for(const raw of ['native-seat','raw_node_id','derived_identity_mapping'])assert.ok(!otlp.includes(raw));
 assert.equal(lstatSync(f.path).mode&0o777,0o600);assert.equal(f.reads(),2);assert.deepEqual(readdirSync(f.directory).sort(),['checkpoint.json','identity.json']);
});

test('actual pinned pseudonym helper and explicit non-pseudonymous mode give exact exported IDs',{skip:!process.env.SENTINEL_UPSTREAM_PATH},async t=>{
 const path=process.env.SENTINEL_UPSTREAM_PATH;assert.equal(createHash('sha256').update(readFileSync(path)).digest('hex'),UPSTREAM_SHA256);const upstream=await import(pathToFileURL(path).href);
 for(const pseudonymize of [false,true]){const f=fixture(t,{pseudonymize});const result=mappingProjection([{nodeId:'node-exact',rigId:'rig-fixture'}],upstream,f.config,f.checkpoint,'rig-fixture',inventorySource(1));assert.equal(result.mappings[0].exported_node_id,pseudonymize?upstream.pseudonymize(f.checkpoint.hmacSalt,'seat-node','node-exact'):'node-exact');}
});

test('source boundaries and post-read checkpoint identity changes invalidate all mappings',async t=>{
 for(const change of ['boot','host','rig','version','salt','instance','config']){
  const f=fixture(t),fetch=f.upstream.fetchSourceJson,counts={};let checkpointReads=0;
  f.upstream.fetchSourceJson=async function(url,...args){const data=await fetch.call(this,url,...args),route=new URL(url).pathname;counts[route]=(counts[route]??0)+1;
   if(counts[route]>1){if(change==='rig'&&Array.isArray(data)&&data[0]?.id)data[0].name='renamed';if(change==='boot'&&data.source)data.source.bootEpoch='boot-b';if(change==='host'&&data.source)data.source.hostId='host-b';if(change==='version'&&data.version)data.version='0.7.22';}return data;};
  f.upstream.readCheckpoint=()=>{const cp=structuredClone(f.checkpoint);if(++checkpointReads>1){if(change==='salt')cp.hmacSalt='b'.repeat(64);if(change==='instance')cp.instanceId='c2e4088e-8dad-4b38-80ce-4e314ae70953';if(change==='config')cp.configHash='d'.repeat(64);}return cp;};
  await exportNativeOnce(f.upstream,f.config,evidence,f.writer());const result=f.read();assert.equal(result.state,'unavailable',change);assert.deepEqual(result.mappings,[],change);
 }
});

test('inventory rejects wrong rig, invalid IDs, duplicate IDs, collisions and excess rows',t=>{
 const f=fixture(t),node={nodeId:'node-a',rigId:'rig-fixture'};
 for(const nodes of [[{...node,rigId:'other'}],[{...node,nodeId:'x'.repeat(129)}],[{...node,nodeId:'bad/value'}],[node,node],Array.from({length:65},(_,i)=>({...node,nodeId:'n'+i}))])assert.throws(()=>mappingProjection(nodes,f.upstream,f.config,f.checkpoint,'rig-fixture',inventorySource(nodes.length)));
 assert.throws(()=>mappingProjection([node,{...node,nodeId:'node-b'}],{pseudonymize:()=> 'collision'},f.config,f.checkpoint,'rig-fixture',inventorySource(2)));
});

test('verified whole-array responses with 0, 63 or 64 seats are complete; 65 fails closed',async t=>{
 for(const count of [0,63,64,65]){
  const f=fixture(t),fetch=f.upstream.fetchSourceJson;
  f.upstream.fetchSourceJson=async function(url,...args){if(new URL(url).pathname.endsWith('/nodes'))return Array.from({length:count},(_,i)=>({nodeId:'node-'+i,rigId:'rig-fixture'}));return fetch.call(this,url,...args);};
  await exportNativeOnce(f.upstream,f.config,evidence,f.writer());const receipt=f.read();
  assert.equal(receipt.schema_version,'1.1.0');
  if(count<=64){assert.equal(receipt.state,'available');assert.equal(receipt.completeness,'complete_inventory_response');assert.equal(receipt.inventory_source.response_count,count);assert.equal(receipt.mappings.length,count);}
  else{assert.equal(receipt.state,'unavailable');assert.equal(receipt.reason,'source_invalid');assert.equal(receipt.inventory_source.response_count,null);assert.deepEqual(receipt.mappings,[]);}
 }
});

test('count alone cannot assert completeness and unknown source-contract provenance is refused',t=>{
 const f=fixture(t),nodes=Array.from({length:64},(_,i)=>({nodeId:'node-'+i,rigId:'rig-fixture'}));
 for(const source of [undefined,{},inventorySource(63),inventorySource(null),{...inventorySource(64),contract:'unknown/1'},{...inventorySource(64),reviewed_source_commit:'0'.repeat(40)},{...inventorySource(64),extra:true}])assert.throws(()=>mappingProjection(nodes,f.upstream,f.config,f.checkpoint,'rig-fixture',source));
 const projected=mappingProjection(nodes,f.upstream,f.config,f.checkpoint,'rig-fixture',inventorySource(64)),receipt=makeReceipt(producer,receiptBinding(f.config,f.checkpoint,evidence),receiptNow(),'0.7.21',projected);
 for(const source of [undefined,inventorySource(63),{...inventorySource(64),contract:'unknown/1'}])assert.throws(()=>validateReceipt({...receipt,inventory_source:source}));
 assert.throws(()=>validateReceipt({...receipt,schema_version:'1.2.0'}));
 assert.throws(()=>validateReceipt({...receipt,state:'partial',reason:'inventory_limit',completeness:'limit_reached'}));
});

test('legacy 1.0 interpretation is preserved and its output cannot be upgraded in place',async t=>{
 const f=fixture(t),nodes=Array.from({length:64},(_,i)=>({nodeId:'node-'+i,rigId:'rig-fixture'})),projected=mappingProjection(nodes,f.upstream,f.config,f.checkpoint,'rig-fixture',inventorySource(64));
 const current=makeReceipt(producer,receiptBinding(f.config,f.checkpoint,evidence),receiptNow(),'0.7.21',projected);
 const {inventory_source:_source,...base}=current;
 const legacy={...base,schema_version:'1.0.0',state:'partial',reason:'inventory_limit',completeness:'limit_reached'};
 assert.equal(validateReceipt(legacy).state,'partial');assert.equal(validateReceipt({...legacy,state:'available',reason:'inventory_sample',completeness:'bounded_inventory',mappings:legacy.mappings.slice(0,63)}).state,'available');
 assert.throws(()=>validateReceipt({...legacy,state:'available',reason:'inventory_sample',completeness:'complete_inventory_response'}));
 assert.throws(()=>validateReceipt({...legacy,state:'available',reason:'inventory_sample',completeness:'bounded_inventory'}));
 assert.throws(()=>validateReceipt({...legacy,inventory_source:inventorySource(64)}));
 writeFileSync(f.path,JSON.stringify(legacy,null,2)+'\n',{mode:0o600});assert.throws(()=>f.writer());assert.equal(JSON.parse(readFileSync(f.path)).schema_version,'1.0.0');
});

test('disabled or pending sampling does not read inventory or write a receipt',async t=>{
 const f=fixture(t);await exportNativeOnce(f.upstream,f.config,evidence);assert.ok(!f.calls.includes('/api/rigs/rig-fixture/nodes'));
 const writer={invalidate:()=>assert.fail('disabled'),write:()=>assert.fail('disabled')};
 await run(f.upstream,{...f.config,sampleSeats:false},evidence,writer);
 f.upstream.exportQueueTransitionsOnce=async()=>({replayedPending:true,hasMore:false});await run(f.upstream,f.config,evidence,writer);assert.equal(readdirSync(f.directory).length,1);
});

test('missing checkpoint never creates a receipt from upstream ephemeral identity',t=>{
 const f=fixture(t);unlinkSync(f.config.checkpointPath);assert.throws(()=>readEstablishedCheckpoint(f.upstream,f.config));assert.equal(f.reads(),0);
});

test('private writer refuses unsafe paths, symlinks, hardlinks, unrelated files and changed scope',async t=>{
 const f=fixture(t),make=()=>f.writer();
 assert.throws(()=>createReceiptWriter('relative.json',{producer,config:f.config,evidence}));
 assert.throws(()=>createReceiptWriter(f.config.checkpointPath,{producer,config:f.config,evidence}));
 symlinkSync(join(f.directory,'absent'),f.path);assert.throws(make);unlinkSync(f.path);
 writeFileSync(f.path,'{}',{mode:0o600});assert.throws(make);unlinkSync(f.path);
 await exportNativeOnce(f.upstream,f.config,evidence,make());
 chmodSync(f.path,0o644);assert.throws(make);chmodSync(f.path,0o600);
 linkSync(f.path,join(f.directory,'alias'));assert.throws(make);unlinkSync(join(f.directory,'alias'));
 chmodSync(f.directory,0o750);assert.throws(make);chmodSync(f.directory,0o700);
 assert.throws(()=>createReceiptWriter(f.path,{producer,config:{...f.config,namespace:'other'},evidence}));
});

test('old success is invalidated before failed or changed-identity capture, without stale mappings',async t=>{
 const f=fixture(t),writer=f.writer();await exportNativeOnce(f.upstream,f.config,evidence,writer);assert.equal(f.read().state,'available');
 const fetch=f.upstream.fetchSourceJson;f.upstream.fetchSourceJson=async function(url,...args){if(new URL(url).pathname.endsWith('/nodes'))throw Error('SECRET_FAILURE');return fetch.call(this,url,...args);};
 await exportNativeOnce(f.upstream,f.config,evidence,writer);assert.equal(f.read().state,'unavailable');assert.deepEqual(f.read().mappings,[]);assert.ok(!readFileSync(f.path,'utf8').includes('SECRET_FAILURE'));
 f.checkpoint.instanceId='c2e4088e-8dad-4b38-80ce-4e314ae70953';await assert.rejects(exportNativeOnce(f.upstream,f.config,evidence,writer));assert.equal(f.read().state,'unavailable');assert.equal(f.read().binding.instance_id,'d2e4088e-8dad-4b38-80ce-4e314ae70953');
});

test('writer detects intervening replacement and never overwrites a new unrelated file',async t=>{
 const f=fixture(t),writer=f.writer();await exportNativeOnce(f.upstream,f.config,evidence,writer);writeFileSync(f.path,'{"foreign":true}\n');assert.throws(()=>writer.invalidate());assert.equal(readFileSync(f.path,'utf8'),'{"foreign":true}\n');
});

test('closed receipt validates semantic bounds and rejects extra secret fields',t=>{
 const f=fixture(t),binding=receiptBinding(f.config,f.checkpoint,evidence),receipt=makeReceipt(producer,binding,receiptNow(),'unknown',unavailableMapping('awaiting_sample'));
 assert.equal(validateReceipt(receipt),receipt);assert.throws(()=>validateReceipt({...receipt,token:'secret'}));assert.throws(()=>validateReceipt({...receipt,binding:{...binding,hmacSalt:'secret'}}));assert.throws(()=>validateReceipt({...receipt,valid_until_ns:receipt.completed_ns}));
 assert.throws(()=>receiptBinding({...f.config,sourceUrl:'http://token@127.0.0.1:43100/path'},f.checkpoint,evidence));
 const reordered={...f.checkpoint,config:Object.fromEntries(Object.entries(f.checkpoint.config).reverse())};assert.deepEqual(checkpointIdentity(f.config,reordered),checkpointIdentity(f.config,f.checkpoint));
 const reversed={...receipt,started_ns:String(BigInt(receipt.completed_ns)+1n)};assert.throws(()=>validateReceipt(reversed));assert.equal(validateReceipt({...reversed,reason:'clock_regression'}).state,'unavailable');
});

test('cancellation or elapsed deadline after source reads cannot publish successful mappings',async t=>{
 for(const kind of ['cancel','elapsed']){
  const f=fixture(t),controller=new AbortController();let reads=0;
  f.upstream.readCheckpoint=()=>{if(++reads===2){if(kind==='cancel')controller.abort();else Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,1550);}return structuredClone(f.checkpoint);};
  await exportNativeOnce(f.upstream,{...f.config,signal:controller.signal},evidence,f.writer());assert.equal(f.read().state,'unavailable');assert.equal(f.read().reason,'collection_unavailable');assert.deepEqual(f.read().mappings,[]);
 }
});

test('identity sampling obeys existing total abort budget without retaining success',async t=>{
 const f=fixture(t),fetch=f.upstream.fetchSourceJson;f.upstream.fetchSourceJson=async function(url,cfg,...args){if(new URL(url).pathname.endsWith('/nodes'))return new Promise((_,reject)=>cfg.signal.addEventListener('abort',()=>reject(Error('PRIVATE_ABORT')),{once:true}));return fetch.call(this,url,cfg,...args);};
 const started=Date.now(),keepAlive=setTimeout(()=>{},2500);try{await exportNativeOnce(f.upstream,f.config,evidence,f.writer());assert.ok(Date.now()-started<2200);assert.equal(f.read().state,'unavailable');}finally{clearTimeout(keepAlive);}
});

test('wrapper rejects duplicate or missing receipt arguments before any source call',async()=>{
 await assert.rejects(main(['--identity-receipt','--upstream','unused']));await assert.rejects(main(['--identity-receipt','/a','--identity-receipt','/b']));
});
