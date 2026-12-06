import assert from 'node:assert/strict';
import test from 'node:test';
import {createHash} from 'node:crypto';
import {mkdtempSync,readFileSync,realpathSync,rmSync,writeFileSync} from 'node:fs';
import {createServer} from 'node:http';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {fleetConfig,projectGraph,projectCatalog,collectFleet,exportFleetOnce,FLEET_SCOPE} from '../exporter/fleet-evidence.mjs';

const INSTANCE='d2e4088e-8dad-4b38-80ce-4e314ae70953';
const SECRET='NEVER_EXPORT_PRIVATE_VALUE';
const declared=()=>fleetConfig({schema_version:'sentinel.fleet-config/1',project_id:'project-a',namespace:'alpha',instance_id:INSTANCE,rig_id:'rig-a',rig_name:'alpha-rig',
 native_origin:'http://127.0.0.1:43100',skill_ids:['openrig-managed:core/openrig-user'],plugin_ids:['openrig-core'],ttl_seconds:60,max_nodes:128,max_edges:512,max_catalog:256});
function graph(){
 const data={rigId:'rig-a',logicalId:'lead',podId:'pod-a',podNamespace:'team',role:'orchestrator',runtime:'codex',model:'gpt-6',effort:'high',resolvedSpecName:'lead',profile:'default',status:'running',startupStatus:'ready',restoreOutcome:'n-a',oriented:'verified',contextUsedPercentage:17.5,contextFresh:true,contextAvailability:'available',contextTotalInputTokens:123,contextTotalOutputTokens:45,needsAttention:false,
  binding:{path:SECRET},advisor:SECRET,resumeToken:SECRET,currentQitems:[{bodyExcerpt:SECRET}],heldReason:SECRET,error:SECRET};
 return {nodes:[{id:'pod-pod-a',type:'podGroup',position:{x:0,y:0},data:{...data,logicalId:'team',role:null,runtime:null,model:null}},
  {id:'seat-a',type:'rigNode',parentId:'pod-pod-a',position:{x:0,y:100},data},
  {id:'seat-b',type:'rigNode',parentId:'pod-pod-a',position:{x:0,y:200},data:{...data,logicalId:'worker'}}],edges:[{id:'edge-a',source:'seat-a',target:'seat-b',label:'delegates_to'}]};
}
const skills=()=>[{id:'openrig-managed:core/openrig-user',name:'openrig-user',source:'openrig-managed',absolutePath:SECRET,files:[{path:SECRET}]},
 {id:'foreign-skill',name:SECRET,source:SECRET,absolutePath:SECRET,files:[]}];
const plugins=()=>[{id:'openrig-core',name:'OpenRig core',version:'0.7.21',source:'vendored',sourceLabel:SECRET,path:SECRET,description:SECRET,runtimes:['claude','codex'],skillCount:8,lastSeenAt:'2026-01-01T00:00:00Z'},
 {id:'foreign-plugin',path:SECRET}];
function response(url){
 const path=new URL(url).pathname;
 if(path==='/api/health-summary/version')return {version:'0.7.21'};
 if(path==='/api/rigs')return [{id:'rig-a',name:'alpha-rig'}];
 if(path==='/api/telemetry/v1/events')return {schemaVersion:1,stream:'events',source:{bootEpoch:'boot-a',hostId:'host-a'}};
 if(path==='/api/rigs/rig-a/graph')return graph();
 if(path==='/api/skills/library')return skills();
 if(path==='/api/plugins')return plugins();
 assert.fail(path);
}
function fixture(t){
 const directory=mkdtempSync(join(realpathSync(tmpdir()),'sentinel-fleet-'));t.after(()=>rmSync(directory,{recursive:true,force:true}));
 const config={stream:'queue-transitions',namespace:'alpha',sourceUrl:'http://127.0.0.1:43100/api/telemetry/v1/queue-transitions',sourceOrigin:'http://127.0.0.1:43100',endpointUrl:'http://127.0.0.1:43101/v1/logs',
  start:'latest',qitemId:null,includeQitemId:false,signals:['logs','metrics'],rigs:['rig-a'],pseudonymizeSeats:true,checkpointPath:join(directory,'checkpoint.json'),configHash:'c'.repeat(64)};
 const checkpoint={schemaVersion:2,configHash:config.configHash,instanceId:INSTANCE,source:{hostId:'host-a',bootEpoch:'boot-a',sequenceSpaceId:null},hmacSalt:'a'.repeat(64),pending:null,
  config:Object.fromEntries(['stream','namespace','sourceUrl','endpointUrl','start','qitemId','includeQitemId','signals','rigs','pseudonymizeSeats'].map(key=>[key,config[key]]))};
 writeFileSync(config.checkpointPath,'{}',{mode:0o600});const calls=[];
 const upstream={readCheckpoint:()=>structuredClone(checkpoint),fetchSourceJson:async(url,cfg,max)=>{assert.equal(max,512*1024);calls.push(new URL(url).pathname+new URL(url).search);return response(url);},
  buildSignalResource:()=>({attributes:[]}),sendOtlpSignalBatch:async(_config,signal,batch)=>{assert.equal(signal,'logs');upstream.batch=batch;}};
 return {directory,config,checkpoint,calls,upstream};
}

test('graph projection drops private material and preserves explicit context/topology semantics',()=>{
 const value=projectGraph(graph(),declared().value),serialized=JSON.stringify(value);
 assert.equal(value.nodes.length,3);assert.equal(value.edges.length,1);assert.equal(value.edge_semantics,'declared_topology');
 assert.equal(value.nodes[1].context_used_percentage,17.5);assert.equal(value.nodes[1].context_source_ns,null);assert.equal(value.nodes[1].context_fresh,true);
 assert.ok(!serialized.includes(SECRET));for(const field of ['position','resumeToken','binding','currentQitems','heldReason','advisor','terminalActive'])assert.ok(!serialized.includes('"'+field+'"'));
});
test('graph rejects wrong rig, duplicates, unknown parent/edge endpoints and oversize',()=>{
 for(const mutate of [g=>g.nodes[1].data.rigId='other',g=>g.nodes.push(g.nodes[1]),g=>g.nodes[1].parentId='missing',g=>g.nodes[1].data.podNamespace='foreign',g=>g.edges[0].target='foreign',g=>g.nodes[1].data.contextUsedPercentage=NaN]){
  const g=graph();mutate(g);assert.throws(()=>projectGraph(g,declared().value));
 }
 assert.throws(()=>projectGraph(graph(),{...declared().value,max_nodes:2}));assert.throws(()=>projectGraph(graph(),{...declared().value,max_edges:0}));
});
test('catalog admission omits paths/descriptions/files and never infers load or use',()=>{
 const cfg=declared().value,a=projectCatalog(skills(),cfg,'skills'),b=projectCatalog(plugins(),cfg,'plugins');
 assert.equal(a.rows.length,1);assert.equal(a.rows[0].file_count,1);assert.equal(b.rows.length,1);assert.equal(b.rows[0].manifest_mtime_ns,'1767225600000000000');
 assert.ok(!JSON.stringify([a,b]).includes(SECRET));assert.deepEqual(projectCatalog([],cfg,'skills').missing_ids,cfg.skill_ids);
 assert.equal(projectCatalog([],cfg,'plugins').state,'partial');assert.throws(()=>projectCatalog([...plugins(),plugins()[0]],cfg,'plugins'));
});
test('closed config bounds catalog IDs and native origin',()=>{
 for(const patch of [{max_nodes:129},{max_edges:513},{max_catalog:257},{native_origin:'javascript:alert(1)'},{native_origin:'https://evil.example/path'},
  {native_origin:'http://lan.example'},{skill_ids:['../path']},{plugin_ids:['rig-cwd:/private/plugin']},{unexpected:true}])assert.throws(()=>fleetConfig({...declared().value,...patch}));
 assert.equal(fleetConfig({...declared().value,native_origin:null}).value.native_origin,null);
});
test('bounded collector reads only passive paths and keeps original checkpoint untouched',async t=>{
 const f=fixture(t),before=readFileSync(f.config.checkpointPath);const payload=await exportFleetOnce(f.upstream,f.config,declared());
 assert.equal(payload.state,'available');assert.equal(payload.graph.nodes.length,3);assert.equal(payload.skills.rows.length,1);
 assert.ok(f.calls.includes('/api/rigs/rig-a/graph'));assert.ok(f.calls.includes('/api/plugins'));
 assert.ok(f.calls.every(x=>!x.includes('full=')&&!x.includes('cwd=')&&!x.includes('spec-library')&&!x.includes('/files/')));
 assert.equal(f.calls.filter(x=>x==='/api/rigs').length,2);assert.deepEqual(readFileSync(f.config.checkpointPath),before);
 assert.equal(f.upstream.batch.resourceLogs[0].scopeLogs[0].scope.name,FLEET_SCOPE);assert.ok(!JSON.stringify(f.upstream.batch).includes(SECRET));
});
test('source and checkpoint changes invalidate every selected domain',async t=>{
 for(const kind of ['version','boot','host','rig','salt','instance','config']){
  const f=fixture(t),fetch=f.upstream.fetchSourceJson,counts={};let reads=0;
  f.upstream.fetchSourceJson=async(url,...args)=>{const raw=await fetch(url,...args),path=new URL(url).pathname;counts[path]=(counts[path]??0)+1;
   if(counts[path]>1){if(kind==='version'&&raw.version)raw.version='0.7.22';if(kind==='boot'&&raw.source)raw.source.bootEpoch='boot-b';if(kind==='host'&&raw.source)raw.source.hostId='host-b';if(kind==='rig'&&Array.isArray(raw)&&raw[0]?.name)raw[0].name='renamed';}return raw;};
  f.upstream.readCheckpoint=()=>{const cp=structuredClone(f.checkpoint);if(++reads>1){if(kind==='salt')cp.hmacSalt='b'.repeat(64);if(kind==='instance')cp.instanceId='c2e4088e-8dad-4b38-80ce-4e314ae70953';if(kind==='config')cp.configHash='d'.repeat(64);}return cp;};
  const payload=await exportFleetOnce(f.upstream,f.config,declared());assert.ok(['unavailable','unsupported'].includes(payload.state),kind);
  assert.deepEqual(payload.graph.nodes,[],kind);assert.deepEqual(payload.skills.rows,[],kind);assert.deepEqual(payload.plugins.rows,[],kind);
 }
});
test('domain failure stays explicit, no stale graph or freeform error body survives',async t=>{
 const f=fixture(t),fetch=f.upstream.fetchSourceJson;
 f.upstream.fetchSourceJson=async(url,...args)=>{if(new URL(url).pathname.endsWith('/graph'))throw Error(SECRET);return fetch(url,...args);};
 const payload=await exportFleetOnce(f.upstream,f.config,declared());assert.equal(payload.state,'partial');assert.equal(payload.graph.reason,'source_unavailable');assert.deepEqual(payload.graph.nodes,[]);assert.equal(payload.skills.state,'available');assert.ok(!JSON.stringify(payload).includes(SECRET));
});
test('unconfigured catalogs are never fetched and source mismatch blocks collection',async t=>{
 const f=fixture(t),cfg=fleetConfig({...declared().value,skill_ids:[],plugin_ids:[]});
 const payload=await exportFleetOnce(f.upstream,f.config,cfg);assert.equal(payload.state,'available');assert.equal(payload.skills.reason,'not_configured');
 assert.ok(!f.calls.includes('/api/plugins'));assert.ok(!f.calls.includes('/api/skills/library'));
 await assert.rejects(collectFleet(f.upstream,{...f.config,namespace:'wrong'},f.checkpoint,cfg));
});
test('deadline abort invalidates evidence before any successful publication',async t=>{
 const f=fixture(t),controller=new AbortController(),fetch=f.upstream.fetchSourceJson;
 f.upstream.fetchSourceJson=async(url,...args)=>{const raw=await fetch(url,...args);if(new URL(url).pathname.endsWith('/graph'))controller.abort();return raw;};
 const payload=await collectFleet(f.upstream,{...f.config,signal:controller.signal},f.checkpoint,declared());assert.equal(payload.state,'unavailable');assert.equal(payload.graph.reason,'deadline');
});
test('actual byte-pinned exporter sends the new scope to a throwaway receiver without checkpoint mutation',{skip:!process.env.SENTINEL_UPSTREAM_PATH},async t=>{
 const path=process.env.SENTINEL_UPSTREAM_PATH;assert.equal(createHash('sha256').update(readFileSync(path)).digest('hex'),'c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7');
 const upstream=await import(pathToFileURL(path).href),f=fixture(t);let batch=null;const paths=[];
 const server=createServer(async(req,res)=>{paths.push(req.method+' '+req.url);res.setHeader('Content-Type','application/json');
  if(req.method==='GET')res.end(JSON.stringify(response('http://fixture'+req.url)));
  else if(req.method==='POST'&&req.url==='/v1/logs'){let text='';for await(const chunk of req)text+=chunk;batch=JSON.parse(text);res.end('{}');}
  else{res.statusCode=404;res.end('{}');}});
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));t.after(()=>new Promise(resolve=>server.close(resolve)));
 const origin='http://127.0.0.1:'+server.address().port;
 const config=upstream.normalizeConfig({...f.config,sourceUrl:origin+'/api/telemetry/v1/queue-transitions',endpointUrl:origin+'/v1/logs',checkpointPath:join(f.directory,'real-checkpoint.json')});
 const cp=upstream.readCheckpoint(config);cp.source={hostId:'host-a',bootEpoch:'boot-a',sequenceSpaceId:null};upstream.writeCheckpointAtomically(config.checkpointPath,cp);
 const before=readFileSync(config.checkpointPath),cfg=fleetConfig({...declared().value,instance_id:cp.instanceId});
 const payload=await exportFleetOnce(upstream,config,cfg);assert.equal(payload.state,'available');assert.ok(batch);assert.deepEqual(readFileSync(config.checkpointPath),before);
 const resource=batch.resourceLogs[0].resource;assert.ok(resource.attributes.some(x=>x.key==='service.instance.id'&&x.value.stringValue===cp.instanceId));
 assert.equal(paths.filter(x=>x.startsWith('POST ')).length,1);assert.ok(!JSON.stringify(batch).includes(SECRET));
});
