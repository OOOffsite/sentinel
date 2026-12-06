import test from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import https from 'node:https';
import {once} from 'node:events';
import {pathToFileURL} from 'node:url';
import {transportConfig,installTransport} from '../exporter/credential-transport.mjs';

test('pinned exporter carries separate source/destination credentials without modifying checkpoint identity', {skip:!process.env.SENTINEL_UPSTREAM_PATH},async()=>{
 const u=await import(pathToFileURL(process.env.SENTINEL_UPSTREAM_PATH).href),seen=[];
 const server=http.createServer((req,res)=>{seen.push({path:req.url,token:req.headers.authorization});res.setHeader('Content-Type','application/json');res.end('{}');});
 server.listen(0,'127.0.0.1');await once(server,'listening');
 const base=`http://127.0.0.1:${server.address().port}`;
 const cfg=u.normalizeConfig({sourceUrl:base,endpointUrl:base+'/namespaces/fixture/v1/logs',namespace:'fixture',checkpointPath:'/tmp/unused-credential-fixture',signals:['logs','metrics']});
 process.env.SENTINEL_TEST_SOURCE='synthetic-source';process.env.SENTINEL_TEST_DEST='synthetic-destination';
 const raw={schema_version:'sentinel.exporter-credentials/1',namespace:'fixture',source:{origin:base,credential:{token_env:'SENTINEL_TEST_SOURCE'}},destination:{logs_url:cfg.endpointUrl,credential:{token_env:'SENTINEL_TEST_DEST'}}};
 const before=JSON.stringify(cfg),restore=installTransport(transportConfig(raw,cfg));
 try{
  await u.httpRequestBounded(base+'/api/rigs',{method:'GET',timeoutMs:500,maxResponseBytes:1024});
  await u.sendOtlpSignalBatch(cfg,'logs',{resourceLogs:[]},0);
  await u.sendOtlpSignalBatch(cfg,'metrics',{resourceMetrics:[]},0);
  await u.httpRequestBounded(base+'/unrelated',{method:'GET',timeoutMs:500,maxResponseBytes:1024});
  assert.deepEqual(seen.map(x=>x.token),['Bearer synthetic-source','Bearer synthetic-destination','Bearer synthetic-destination',undefined]);
  assert.equal(JSON.stringify(cfg),before);
  await assert.rejects(u.httpRequestBounded(base+'/api/rigs',{method:'GET',headers:{authorization:'forged'},timeoutMs:500,maxResponseBytes:1024}));
 }finally{restore();delete process.env.SENTINEL_TEST_SOURCE;delete process.env.SENTINEL_TEST_DEST;server.close();}
});

test('credential bindings reject mismatched namespaces, remote cleartext, bad refs and missing secrets',()=>{
 const cfg={namespace:'fixture',sourceOrigin:'http://127.0.0.1:1',endpointUrl:'http://127.0.0.1:2/v1/logs',endpoints:{logs:'http://127.0.0.1:2/v1/logs'}};
 const raw={schema_version:'sentinel.exporter-credentials/1',namespace:'fixture',destination:{logs_url:cfg.endpointUrl,credential:{token_env:'SENTINEL_ABSENT_FIXTURE'}}};
 assert.throws(()=>transportConfig(raw,cfg));
 process.env.SENTINEL_TEST_TOKEN='synthetic';
 const valid={...raw,destination:{...raw.destination,credential:{token_env:'SENTINEL_TEST_TOKEN'}}};
 assert.throws(()=>transportConfig({...valid,namespace:'other'},cfg));
 assert.throws(()=>transportConfig({...valid,destination:{...valid.destination,logs_url:'http://remote.example/v1/logs'}},{...cfg,endpointUrl:'http://remote.example/v1/logs'}));
 assert.throws(()=>transportConfig({...valid,destination:{...valid.destination,credential:{token_env:'bad env'}}},cfg));
 process.env.SENTINEL_TEST_TOKEN='line\nbreak';assert.throws(()=>transportConfig(valid,cfg));delete process.env.SENTINEL_TEST_TOKEN;
});
test('process-local auth cannot be redirected with Node routing overrides',()=>{
 const restore=installTransport([{kind:'source',origin:'https://allowed.example',read:()=> 'synthetic'}]);
 try{
  for(const option of ['hostname','host','port','protocol','path','socketPath','agent','createConnection','lookup','servername','defaultPort','_defaultAgent'])assert.throws(()=>https.request('https://allowed.example/api/rigs',{method:'GET',[option]:'unapproved.example'}));
  assert.throws(()=>https.request('https://allowed.example/api/rigs',{method:'GET',headers:{Host:'unapproved.example'}}));
 }finally{restore();}
});
