import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

// Execute the real adapter with a boundary-only UI/fetch/clock harness. These
// deterministic tests make no claim about browser rendering or live telemetry.
const source=(await readFile(new URL('../web/assets/live-adapter.js',import.meta.url),'utf8'))
  .replace(/^import \{components\} from '\.\/sentinel-elements\.js';\s*$/m,'')
  .replace('export function mountLiveAdapter','function mountLiveAdapter');
const settle=async()=>{for(let i=0;i<16;i++)await Promise.resolve();};
function harness({cooperativeAbort=true,stream=false,managed=false}={}){
 let clock=0;const sources=[],pageListeners=new Map(),page={title:'',hidden:false,addEventListener:(type,fn)=>pageListeners.set(type,fn),removeEventListener:(type,fn)=>{if(pageListeners.get(type)===fn)pageListeners.delete(type);},querySelector:()=>managed?{}:null};
 class FakeEventSource {
  constructor(url){this.url=url;this.closed=false;this.handlers={};sources.push(this);}
  addEventListener(type,fn){this.handlers[type]=fn;}
  close(){this.closed=true;}
 }
 const listeners=new Map(),calls=[],intakeCalls=[],evidenceCalls=[],hookCalls=[],timers=new Map();let nextTimer=1;
 const summary={textContent:''},pre={textContent:''};
 const detail={hidden:true,open:false,querySelector:s=>s==='summary'?summary:pre};
 const ui=Object.fromEntries(['shell','kpis','pods','scope','mesh','inspector','events','incidents','timeline','traffic','activity','comparison','matrix','missions','coverage','legend'].map(name=>[name,{}]));
 ui.shell.addEventListener=(type,listener)=>listeners.set(type,listener);
 ui.shell.removeEventListener=(type,listener)=>{if(listeners.get(type)===listener)listeners.delete(type);};
 ui.events.querySelector=()=>detail;
 ui.events.inspect=(record,label)=>{detail.hidden=false;detail.open=true;summary.textContent=label;pre.textContent=JSON.stringify(record,null,2);};
 const setTimer=(callback,delay,repeat=false)=>{const id=nextTimer++;timers.set(id,{callback,delay,repeat});return id;};
 const context=vm.createContext({
  components:()=>ui,AbortController,console,
  document:page,
  performance:{now:()=>clock},
  addEventListener:(type,fn)=>pageListeners.set(type,fn),
  removeEventListener:(type,fn)=>{if(pageListeners.get(type)===fn)pageListeners.delete(type);},
  ...(stream?{EventSource:FakeEventSource}:{}),
  matchMedia:()=>({matches:true,addEventListener(){}}),
  setTimeout:(fn,delay)=>setTimer(fn,delay),
  clearTimeout:id=>timers.delete(id),
  clearInterval:id=>timers.delete(id),
  setInterval:(fn,delay)=>setTimer(fn,delay,true),
  fetch:(url,{signal})=>new Promise((resolve,reject)=>{
   (/\/intake$/.test(url)?intakeCalls:/\/evidence$/.test(url)?evidenceCalls:/\/hooks$/.test(url)?hookCalls:calls).push({url,signal,resolve,reject});
   if(cooperativeAbort)signal.addEventListener('abort',()=>reject(Object.assign(new Error('Cancelled'),{name:'AbortError'})),{once:true});
  })
 });
 vm.runInContext(source,context,{filename:'live-adapter.js'});
 const emit=(type,data)=>listeners.get(type)({detail:data});
 const reply=(index,value,status=200)=>calls[index].resolve({ok:status>=200&&status<300,status,json:async()=>value});
 const respond=(start,snapshot,native={state:'waiting',sample_id:null,received_ns:null,payload:null})=>{const evidence=snapshot?.schema_version?snapshot:{schema_version:'2.0.0',observation:snapshot,native};[fixtureStatus,fixtureRoster,evidence].forEach((value,i)=>reply(start+i,value));};
 const timeoutIds=()=>[...timers].filter(([,t])=>t.delay===8000).map(([id])=>id);
 return {ui,calls,timers,detail,summary,pre,emit,respond,reply,timeoutIds,sources,intakeCalls,evidenceCalls,hookCalls,
  mount:options=>context.mountLiveAdapter({...options,ui}),
  async hooks(value,status=200){hookCalls.at(-1).resolve({ok:status>=200&&status<300,status,json:async()=>value});await settle();},
  async evidence(value,status=200){evidenceCalls.at(-1).resolve({ok:status>=200&&status<300,status,json:async()=>value});await settle();},
  async evidenceTick(){[...timers.values()].filter(t=>t.repeat&&t.delay===10000)[1].callback();await settle();},
  async intake(value,status=200){intakeCalls.at(-1).resolve({ok:status>=200&&status<300,status,json:async()=>value});await settle();},
  async intakeTick(){[...timers.values()].find(t=>t.repeat&&t.delay===10000).callback();await settle();},
  advance:ms=>{clock+=ms;},
  notify(fields={},source=sources.at(-1)){source.handlers.snapshot({data:JSON.stringify({schema_version:'1.0.0',epoch:'a1',observation_cursor:100,native_sample_id:null,...fields})});},
  visibility(hidden){page.hidden=hidden;pageListeners.get('visibilitychange')();},
  page:type=>pageListeners.get(type)(),
  async throttled(){const entry=[...timers].find(([,t])=>!t.repeat&&t.delay<=1000);assert.ok(entry,'a throttled read is scheduled');clock+=entry[1].delay;timers.delete(entry[0]);entry[1].callback();await settle();},
  async fire(id){const timer=timers.get(id);assert.ok(timer,'timer must still be scheduled');if(!timer.repeat)timers.delete(id);timer.callback();await settle();},
  async poll(){const timer=[...timers.values()].find(t=>t.repeat);timer.callback();await settle();}
 };
}
const fixtureStatus={version:'0.5.0',title:'Adapter fixture',project_id:'fixture',namespace:'test-only',bindings:1,last_received_ns:'1000000000000'};
const fixtureRoster=[{seat:'foundation.lead',team:'foundation',runtime:'codex'}];
const log=seq=>({seq,kind:'log',name:'openrig.seat.state',observed_ns:'1000000000000',data:{node_id:'test-node',label:'Fixture #'+seq}});
const snapshot=(cursor=100,recent=[log(cursor)])=>({
 cursor,high_watermark:120,as_of_ns:'1000000000000',mode:'observed',history_completeness:'unknown',ttl_seconds:30,recent,
 seats:[{seat:'foundation.lead',node_id:'test-node',team:'foundation',runtime:'codex',activity:'unknown',presence:'unknown',needs_input:'unknown',sample_ns:'999000000000'}]
});
async function initialized(options){const h=harness(options);h.respond(0,snapshot());await settle();assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');return h;}

test('a hung refresh is bounded, marks retained data unavailable, and retries',async()=>{
 const h=await initialized({cooperativeAbort:false});
 await h.poll();assert.equal(h.calls.length,6);
 assert.equal(h.timeoutIds().length,1);
 await h.fire(h.timeoutIds()[0]);
 assert.equal(h.ui.shell.data.source,'UNAVAILABLE · LAST VIEW');
 assert.equal(h.ui.shell.data.available,false);
 assert.match(h.ui.shell.data.notice,/not a current activity claim/);
 assert.equal(h.ui.timeline.data.value,100);
 assert.ok(h.calls.slice(3).every(call=>call.signal.aborted));
 await h.poll();assert.equal(h.calls.length,9,'deadline must release the polling guard');
 h.respond(6,snapshot(101));await settle();
 assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');
 assert.equal(h.ui.timeline.data.value,101);
 assert.equal(h.timeoutIds().length,0);
});

test('timeout before the first snapshot reports unavailable and can recover',async()=>{
 const h=harness();
 await h.fire(h.timeoutIds()[0]);
 assert.equal(h.ui.shell.data.source,'UNAVAILABLE');
 await h.poll();assert.equal(h.calls.length,6);
 h.respond(3,snapshot(40));await settle();
 assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');
});

test('a stalled JSON response body is bounded by the same request deadline',async()=>{
 const h=harness({cooperativeAbort:false});
 for(const call of h.calls)call.resolve({ok:true,json:()=>new Promise(()=>{})});
 await settle();
 await h.fire(h.timeoutIds()[0]);
 assert.equal(h.ui.shell.data.source,'UNAVAILABLE');
 await h.poll();assert.equal(h.calls.length,6);
});

test('intentional pause cancels the prior request without marking unavailable',async()=>{
 const h=await initialized();
 await h.poll();const oldDeadline=h.timeoutIds()[0];
 h.emit('sentinel-control',{action:'pause'});
 const replayDeadline=h.timeoutIds().find(id=>id!==oldDeadline);
 await settle();
 assert.equal(h.ui.shell.data.available,true);
 assert.equal(h.ui.shell.data.source,'OBSERVED · REPLAY');
 assert.ok(h.calls.slice(3,6).every(call=>call.signal.aborted));
 assert.ok(h.timers.has(replayDeadline),'old finalizer must not clear replay deadline');
 assert.equal(h.calls[8].url,'/api/v2/snapshot?at=100');
 h.respond(6,snapshot());await settle();
 await h.poll();assert.equal(h.calls.length,9,'paused mode must not resume polling');
});

test('an older completion cannot replace the current view or clear its deadline',async()=>{
 const h=harness({cooperativeAbort:false}),oldDeadline=h.timeoutIds()[0];
 h.emit('sentinel-control',{action:'live'});
 const currentDeadline=h.timeoutIds().find(id=>id!==oldDeadline);
 h.respond(0,snapshot(30));await settle();
 assert.equal(h.ui.shell.data.source,'CONNECTING','obsolete response must be ignored');
 assert.ok(!h.timers.has(oldDeadline));
 assert.ok(h.timers.has(currentDeadline));
 await h.fire(currentDeadline);
 assert.equal(h.ui.shell.data.source,'UNAVAILABLE','current request still times out');
 await h.poll();h.respond(6,snapshot(105));await settle();
 h.respond(3,snapshot(50));await settle();
 assert.equal(h.ui.timeline.data.value,105,'late obsolete response must remain ignored');
});

test('replay hides and clears selected event details absent from the accepted snapshot',async()=>{
 const h=await initialized();
 h.emit('event-select',{id:'100'});assert.equal(h.detail.hidden,false);
 assert.match(h.pre.textContent,/"seq": 100/);
 h.emit('comparison-control',{action:'seek',value:50});
 assert.equal(h.calls[5].url,'/api/v2/snapshot?at=50');
 h.respond(3,snapshot(50));await settle();
 assert.equal(h.ui.timeline.data.value,50);
 assert.equal(h.ui.events.data.selected,undefined);
 assert.equal(h.detail.hidden,true);assert.equal(h.detail.open,false);
 assert.equal(h.summary.textContent,'');assert.equal(h.pre.textContent,'');
});

test('replay rejects a selected future event even if present in recent rows',async()=>{
 const h=await initialized();
 h.emit('event-select',{id:'100'});
 h.emit('comparison-control',{action:'seek',value:50});
 h.respond(3,snapshot(50,[log(50),log(100)]));await settle();
 assert.equal(h.detail.hidden,true);assert.equal(h.pre.textContent,'');
 assert.equal(h.ui.events.data.selected,undefined);
});

test('a still-present selected event is refreshed and preserves collapsed state',async()=>{
 const h=await initialized();
 h.emit('event-select',{id:'100'});h.detail.open=false;
 await h.poll();
 const retained={...log(100),data:{node_id:'test-node',label:'Updated retained metadata'}};
 h.respond(3,snapshot(110,[retained,log(110)]));await settle();
 assert.equal(h.ui.events.data.selected,100);
 assert.equal(h.detail.hidden,false);assert.equal(h.detail.open,false);
 assert.match(h.pre.textContent,/Updated retained metadata/);
 await h.poll();h.respond(6,snapshot(120));await settle();
 assert.equal(h.detail.hidden,true,'evicted records must no longer remain in details');
 assert.equal(h.pre.textContent,'');
});

test('the inspector distinguishes newest sample age from projection freshness',async()=>{
 const h=await initialized();
 assert.ok(h.ui.inspector.data.fields.some(row=>row.label==='Newest sample age'));
 assert.ok(!h.ui.inspector.data.fields.some(row=>row.label==='Sample age'));
});

const elementSource=(await readFile(new URL('../web/assets/sentinel-elements.js',import.meta.url),'utf8')).replace(/^export /gm,'');
function componentHarness(){
 const registry=new Map(),containers=[],document={activeElement:null};
 class Node {
  constructor(){this.textContent='';this.nodes=[];this.attributes={};this.style={};containers.push(this);}
  get innerHTML(){return this.html||'';}
  set innerHTML(value){
   this.html=value;
   if(this.nodes.includes(document.activeElement))document.activeElement=null;
   this.nodes=[...String(value).matchAll(/data-focus-key="([^"]+)"/g)].map(match=>({
    dataset:{focusKey:match[1]},focus(){document.activeElement=this;}
   }));
  }
  setAttribute(key,value){this.attributes[key]=value;}
 }
 document.querySelectorAll=()=>containers.flatMap(c=>c.nodes);
 const context=vm.createContext({HTMLElement:class{},document,customElements:{define:(name,type)=>registry.set(name,type)}});
 vm.runInContext(elementSource,context,{filename:'sentinel-elements.js'});
 const make=(name,selectors)=>{const instance=new (registry.get(name))(),nodes=Object.fromEntries(selectors.map(s=>[s,new Node()]));instance.$=selector=>nodes[selector];return {instance,nodes};};
 return {make,document};
}

test('refresh preserves focus on incident, timeline jump, and unmapped identity controls',()=>{
 const cases=[
  ['sentinel-incident-radar',['#incidentTag','#incidents'],{available:true,rows:[{id:1,time:'00:01',title:'Fixture',description:'test'}]},'#incidents','incident:1'],
  ['sentinel-time-machine',['#position','#scrub','#prev','#next','#bookmark','#ticks','#timelineEvents','#timelineNote'],{position:'00:01',max:10,value:1,ticks:[],jump:true},'#timelineEvents','timeline:jump'],
  ['sentinel-coverage',['dl','.hint','.unmapped-list'],{fields:[],note:'',unmapped:[{id:'test-node',label:'Fixture'}]},'.unmapped-list','unmapped:test-node']
 ];
 for(const [name,selectors,data,target,key] of cases){
  const h=componentHarness(),{instance,nodes}=h.make(name,selectors);
  instance.update(data);
  const old=nodes[target].nodes[0];old.focus();
  instance.update(data);
  assert.notEqual(nodes[target].nodes[0],old,'test exercises replacement rather than preserving an old DOM node');
  assert.equal(h.document.activeElement?.dataset.focusKey,key,name+' must restore the equivalent control');
 }
});

test('constellation accessibility label follows the supplied data origin',()=>{
 const h=componentHarness(),{instance}=h.make('sentinel-constellation',['#meshLabel','#graphStatus','#trace']);
 const attributes={};instance.canvas={setAttribute:(key,value)=>attributes[key]=value};instance.draw=()=>{};
 instance.update({origin:'simulated',label:'Fixture',summary:'',linksAvailable:true});
 assert.match(attributes['aria-label'],/^SIMULATED MESH\./);
 assert.doesNotMatch(attributes['aria-label'],/OBSERVED MESH/);
 instance.update({origin:'observed',label:'Observed',summary:'',linksAvailable:false});
 assert.match(attributes['aria-label'],/^OBSERVED MESH\./);
});

test('orbital and grid team headings reserve the top caption zone',()=>{
 const h=componentHarness(),{instance}=h.make('sentinel-constellation',[]);
 const teams=['one','two','three','four'].map(id=>({id,name:id,color:'#47c5f4'}));
 instance.data={teams,roster:teams.flatMap(team=>Array.from({length:32},(_,i)=>({id:team.id+'.'+i,team:team.id,label:String(i),lead:i===0})))};
 for(const [width,height] of [[335,370],[700,440],[819,700]]){
  for(const layout of ['orbital','grid']){
   instance.layout=layout;instance.positions(width,height);
   for(const point of instance.points.values()){
    assert.ok(point.center.y-point.rad-10>=48,'team heading baseline must be below the two-line HUD');
    assert.ok(point.y<height-30,'node center must stay above the bottom caption');
   }
  }
 }
});

test('simulation footer preserves validation, connection and failure feedback visibly',()=>{
 const h=componentHarness(),{instance,nodes}=h.make('sentinel-shell',['#source','#status','#connectionNote','#namespace']);
 nodes['#source'].classList={toggle(){}};instance.simulated=true;
 for(const status of [
  'Only local loopback mock endpoints are permitted.',
  'Connecting to mock WebSocket…',
  'Cannot connect: fixture failure',
  'Local simulated WebSocket connected • recorded synthetic events only',
  'Stream stopped: Invalid event or journal gap',
  'Mock connection unavailable; a compatible external local mock server is required.'
 ]){
  instance.update({status,source:'SIMULATED · LIVE'});
  assert.equal(nodes['#status'].textContent,status);
  assert.equal(nodes['#status'].hidden,false);
 }
 instance.simulated=false;instance.update({available:false,status:'Detailed unavailable metadata.',source:'UNAVAILABLE'});
 assert.equal(nodes['#status'].textContent,'Monitor unavailable · last view unverified.');
});

const simulationSource=(await readFile(new URL('../web/assets/simulation-adapter.js',import.meta.url),'utf8')).replace(/^import .*;\s*$/gm,'');
const {createModel,advanceModel,eventKind}=await import('../web/assets/simulation-model.js');
function simulationHarness(){
 const listeners=new Map(),inputListeners=new Map(),sockets=[],options={throwOnConnect:false};
 const recording={id:'test',label:'Fixture recording',duration_ms:60000,seed:1,events:[]};
 const nodes={
  'atlas-data':{textContent:JSON.stringify({roster:['foundation','intelligence','markets','assurance'].map(team=>({team,seat:'lead',runtime:'codex',role:'fixture',cell:'test',scope:'test'})),backlog:[],scenarios:[recording]})},
  wsUrl:{attributes:{},value:'ws://127.0.0.1:8765',setAttribute(k,v){this.attributes[k]=v;},addEventListener:(type,fn)=>inputListeners.set(type,fn),focus(){this.focused=true;}},
  wsError:{textContent:'',hidden:true},
  wsDialog:{open:true,close(){this.open=false;},showModal(){this.open=true;}},
  scenario:{value:'test'}
 };
 const ui=Object.fromEntries(['shell','kpis','pods','scope','mesh','inspector','events','incidents','timeline','traffic','activity','comparison','matrix','missions','coverage','legend'].map(name=>[name,{}]));
 ui.shell.addEventListener=(type,fn)=>listeners.set(type,fn);ui.shell.setScenarios=()=>{};ui.mesh.draw=()=>{};
 class WebSocket {
  constructor(url){if(options.throwOnConnect)throw new Error('fixture constructor failure');this.url=url;sockets.push(this);}
  close(){} send(){}
 }
 vm.runInNewContext(simulationSource,{components:()=>ui,byId:id=>nodes[id],createModel,advanceModel,kind:eventKind,matchMedia:()=>({matches:true}),performance:{now:()=>0},requestAnimationFrame(){},WebSocket},{filename:'simulation-adapter.js'});
 return {ui,nodes,sockets,options,emit:data=>listeners.get('sentinel-control')({detail:data}),edit:()=>inputListeners.get('input')(),recording};
}

test('invalid mock URL stays inside the open dialog with linked inline validation',()=>{
 const h=simulationHarness();
 assert.match(elementSource,/id="wsUrl"[^>]*aria-describedby="wsHelp wsError"/);
 assert.match(elementSource,/id="wsError"[^>]*role="alert"/);
 for(const value of ['wss://example.com:8765','ws://example.com:8765','ws://127.0.0.1:8765/private']){
  h.emit({action:'ws-connect',value});
  assert.equal(h.nodes.wsDialog.open,true);
  assert.equal(h.nodes.wsError.hidden,false);
  assert.equal(h.nodes.wsUrl.attributes['aria-invalid'],'true');
  assert.equal(h.nodes.wsUrl.focused,true);
  assert.match(h.nodes.wsError.textContent,/Only local loopback/);
  assert.equal(h.sockets.length,0);
 }
 h.edit();
 assert.equal(h.nodes.wsError.hidden,true);
 assert.equal(h.nodes.wsError.textContent,'');
 assert.equal(h.nodes.wsUrl.attributes['aria-invalid'],'false');
});

test('valid mock retry clears validation and exposes connecting, connected and failed state',()=>{
 const h=simulationHarness();
 h.emit({action:'ws-connect',value:'ws://example.com:8765'});
 h.emit({action:'ws-connect',value:'ws://localhost:8765'});
 assert.equal(h.nodes.wsError.hidden,true);
 assert.equal(h.nodes.wsUrl.attributes['aria-invalid'],'false');
 assert.equal(h.nodes.wsDialog.open,false);
 assert.equal(h.sockets.length,1);
 assert.equal(h.ui.shell.data.status,'Connecting to mock WebSocket…');
 h.sockets[0].onmessage({data:JSON.stringify({type:'manifest',version:'1.0.0',...h.recording})});
 assert.match(h.ui.shell.data.status,/WebSocket connected/);
 h.sockets[0].onerror();assert.match(h.ui.shell.data.status,/Mock connection unavailable/);
 const failed=simulationHarness();failed.options.throwOnConnect=true;
 failed.emit({action:'ws-connect',value:'ws://127.0.0.1:8765'});
 assert.equal(failed.ui.shell.data.status,'Cannot connect: fixture constructor failure');
});

const ns=ms=>String(BigInt(ms)*1000000n);
const sampleTime=7200000;
const nativeProjection=(overrides={})=>({
 state:'fresh',sample_id:7,admission:'current',received_ns:ns(sampleTime+100),
 payload:{
  schema_version:'1.0.0',config_digest:'a'.repeat(64),source_version:'0.7.21',source_boot:'test-boot',observed_ns:ns(sampleTime),
  transport:{state:'partial',reason:'retained_outbox_window',truncated:false,rows:[
   {id:'a'.repeat(32),from_address:'b'.repeat(32),to_address:'c'.repeat(32),recorded_ns:ns(sampleTime-3500000),delivery_ns:ns(sampleTime-3400000),state:'delivered'},
   {id:'d'.repeat(32),from_address:'c'.repeat(32),to_address:'b'.repeat(32),recorded_ns:ns(sampleTime-1000),delivery_ns:null,state:'pending'},
   {id:'e'.repeat(32),from_address:'b'.repeat(32),to_address:'c'.repeat(32),recorded_ns:ns(sampleTime-3600001),delivery_ns:ns(sampleTime-500),state:'retired'},
   {id:'f'.repeat(32),from_address:'b'.repeat(32),to_address:'c'.repeat(32),recorded_ns:null,delivery_ns:null,state:'indeterminate'}
  ]},
  health:{state:'partial',reason:'native_health_coverage',scope:'rig',coverage_scope:'source_global',source_evaluated_ns:null,evaluated_ns:null,truncated:false,coverage:[{source:'ceremony',evaluated_ns:null,partial:true,unavailable:false}],rows:[]},
  missions:{state:'partial',reason:'native_mission_index',declared_total:38,indexed_count:0,rows:[]}
 },...overrides
});
async function nativeInitialized(projection=nativeProjection()){
 const h=harness(),observation=snapshot();
 observation.as_of_ns=ns(sampleTime+200);observation.seats[0].node_id='b'.repeat(32);
 h.respond(0,observation,projection);await settle();
 assert.equal(h.calls[2].url,'/api/v2/snapshot');
 return h;
}
const kpi=(h,id)=>h.ui.kpis.data.find(card=>card.id===id);
const healthRow=()=>({id:'9'.repeat(32),detector:'passive_ceremony',category:'governance',severity:'warning',status:'active',started_ns:ns(sampleTime-2000),last_ns:ns(sampleTime-1000),freshness:'stale'});

test('v2 projects retained records into one-hour receipt bins without immutable seat joins',async()=>{
 const h=await nativeInitialized();
 assert.equal(kpi(h,'messages').label,'Retained records');assert.equal(kpi(h,'messages').value,4);
 assert.match(kpi(h,'messages').note,/2 delivery receipts/);
 assert.match(kpi(h,'messages').note,/PARTIAL/);
 assert.equal(h.ui.traffic.data.bins.length,12);
 assert.deepEqual(Array.from(h.ui.traffic.data.bins[0]),[1,1]);
 assert.deepEqual(Array.from(h.ui.traffic.data.bins[11]),[1,1]);
 assert.equal(h.ui.traffic.data.bins.flat().reduce((a,b)=>a+b,0),4,'old and undated records must not be inserted into this hour');
 assert.deepEqual(Array.from(h.ui.traffic.data.seriesLabels),['Recorded','Delivered']);
 assert.equal(h.ui.traffic.data.startLabel,'−1h');
 assert.match(h.ui.traffic.data.note,/1h · 5m bins · lower bounds/);
 assert.equal(h.ui.mesh.data.linksAvailable,false);
 assert.equal(h.ui.mesh.data.links.length,0);
 assert.equal(h.ui.mesh.data.messages.length,0);
 assert.equal(h.ui.matrix.data.available,false);
 assert.equal(h.ui.matrix.data.values.length,0);
 assert.match(h.ui.matrix.data.note,/Addresses ≠ verified seats/);
 h.emit('event-filter',{value:'transport'});
 assert.equal(h.ui.events.data.rows.length,4);
 assert.match(h.ui.events.data.rows[1].type,/PENDING/);
 h.emit('event-select',{id:h.ui.events.data.rows[0].id});
 const detail=JSON.parse(h.pre.textContent);
 assert.equal(detail.domain,'transport');assert.equal(detail.row.state,'delivered');
 assert.equal(detail.row.from_address,'b'.repeat(32));
 assert.equal(detail.provenance.sample_id,7);
 assert.equal(detail.provenance.source_version,'0.7.21');
});

test('fresh polling with no assessed health episodes never displays a healthy zero',async()=>{
 for(const evaluated of [null,ns(1),ns(sampleTime+86400000)]){
  const projection=nativeProjection();projection.payload.health.evaluated_ns=evaluated;
  const h=await nativeInitialized(projection);
  assert.equal(kpi(h,'incidents').value,'—');
  assert.equal(h.ui.incidents.data.rows.length,0);
  assert.match(h.ui.incidents.data.emptyNote,/no fleet health verdict/);
  if(evaluated===null)assert.equal(h.ui.incidents.data.emptyTitle,'No assessed episodes');
  assert.equal(h.ui.mesh.data.incidents.size,0);
 }
});

test('zero indexed missions retain declared coverage without acceptance or build inference',async()=>{
 const h=await nativeInitialized();
 assert.equal(kpi(h,'tasks').label,'Indexed missions');
 assert.equal(kpi(h,'tasks').value,'0/38');
 assert.match(kpi(h,'tasks').note,/acceptance unavailable/);
 assert.equal(h.ui.missions.data.coverage.declared,38);
 assert.equal(h.ui.missions.data.coverage.indexed,0);
 assert.equal(h.ui.missions.data.available,false);
 assert.equal(h.ui.missions.data.accepted,undefined);
 assert.equal(kpi(h,'builds').value,'—');assert.match(kpi(h,'builds').note,/Unsupported/);
 const projection=nativeProjection();
 projection.payload.missions={state:'available',reason:'indexed',declared_total:38,indexed_count:1,rows:[{id:'M00',authored_status:'complete',readiness:'ready'}]};
 await h.poll();h.respond(3,snapshot(110),projection);await settle();
 assert.equal(kpi(h,'tasks').value,'1/38');
 assert.equal(h.ui.missions.data.accepted,undefined);
 h.emit('event-filter',{value:'missions'});
 assert.match(h.ui.events.data.rows[0].description,/Authored: complete/);
 assert.match(h.ui.events.data.rows[0].description,/acceptance unavailable/);
});

test('stale partial native health stays labeled and incident details resolve its native row',async()=>{
 const projection=nativeProjection({state:'stale',admission:'clock_regression'});
 projection.payload.health.rows=[healthRow()];
 const h=await nativeInitialized(projection);
 assert.match(h.ui.traffic.data.tag,/STALE · PARTIAL/);
 assert.match(h.ui.incidents.data.tag,/STALE · PARTIAL/);
 assert.equal(kpi(h,'incidents').value,1);
 assert.match(h.ui.incidents.data.rows[0].description,/active · stale/);
 const id=h.ui.incidents.data.rows[0].id;
 assert.ok(id.startsWith('native:health:'));
 h.emit('event-select',{id});
 assert.equal(h.detail.hidden,false);
 const record=JSON.parse(h.pre.textContent);
 assert.equal(record.row.id,healthRow().id);
 assert.equal(record.row.freshness,'stale');assert.equal(record.domain,'health');
 assert.equal(record.provenance.state,'stale');
 assert.equal(record.provenance.admission,'clock_regression');
 assert.equal(record.evaluated_ns,null);assert.equal(record.coverage[0].partial,true);
 h.emit('event-filter',{value:'provenance'});
 assert.match(h.ui.events.data.rows[0].description,/clock_regression/);
 assert.equal(h.ui.events.data.selected,id);
});

test('native selection is reconciled at the replay cursor and across source boots',async()=>{
 const projection=nativeProjection();projection.payload.health.rows=[healthRow()];
 const h=await nativeInitialized(projection),id=h.ui.incidents.data.rows[0].id;
 h.emit('event-select',{id});h.detail.open=false;
 const next=nativeProjection({sample_id:8});next.payload.health.rows=[{...healthRow(),status:'cleared'}];
 await h.poll();h.respond(3,snapshot(110),next);await settle();
 assert.equal(h.detail.hidden,false);assert.equal(h.detail.open,false);
 assert.equal(JSON.parse(h.pre.textContent).row.status,'cleared');
 assert.equal(JSON.parse(h.pre.textContent).provenance.sample_id,8);
 h.emit('comparison-control',{action:'seek',value:0});
 assert.equal(h.calls[8].url,'/api/v2/snapshot?at=0');
 h.respond(6,snapshot(0));await settle();
 assert.equal(h.detail.hidden,true);assert.equal(h.pre.textContent,'');
 h.emit('sentinel-control',{action:'live'});
 h.respond(9,snapshot(115),projection);await settle();h.emit('event-select',{id});
 const differentBoot=nativeProjection({sample_id:9});differentBoot.payload.health.rows=[healthRow()];differentBoot.payload.source_boot='other-boot';
 await h.poll();h.respond(12,snapshot(120),differentBoot);await settle();
 assert.equal(h.detail.hidden,true);assert.equal(h.pre.textContent,'');
});

test('waiting and unavailable domains show explicit gaps without invented charts',async()=>{
 const waiting=await nativeInitialized({state:'waiting',sample_id:null,received_ns:null,payload:null});
 assert.equal(waiting.ui.traffic.data.available,false);
 assert.equal(waiting.ui.traffic.data.tag,'WAITING');
 assert.equal(kpi(waiting,'messages').value,'—');
 const projection=nativeProjection();
 for(const name of ['transport','health','missions'])projection.payload[name].state='unavailable';
 const h=await nativeInitialized(projection);
 assert.equal(h.ui.traffic.data.available,false);
 assert.equal(h.ui.traffic.data.tag,'UNAVAILABLE');
 assert.equal(h.ui.incidents.data.available,false);
 assert.equal(h.ui.incidents.data.rows.length,0);
 assert.equal(h.ui.missions.data.coverage.declared,38);assert.equal(h.ui.missions.data.coverage.indexed,null);
 assert.equal(kpi(h,'messages').value,'—');
});

test('native sample provenance exposes independent sample, source and receipt identity',async()=>{
 const projection=nativeProjection(),h=await nativeInitialized(projection);
 h.emit('event-filter',{value:'provenance'});
 assert.equal(h.ui.events.data.rows.length,1);
 h.emit('event-select',{id:'native:sample'});
 const record=JSON.parse(h.pre.textContent);
 assert.equal(record.provenance.sample_id,7);
 assert.equal(record.provenance.admission,'current');
 assert.equal(record.health_evaluated_ns,null);
 assert.equal(record.provenance.observed_ns,projection.payload.observed_ns);
 assert.equal(record.provenance.received_ns,projection.received_ns);
 assert.equal(record.provenance.source_boot,'test-boot');
 assert.equal(record.provenance.config_digest,projection.payload.config_digest);
 assert.equal(record.health_coverage[0].evaluated_ns,null);
});

test('unsupported v2 route falls back to v1 with the identical replay cursor',async()=>{
 const h=harness();
 h.reply(0,fixtureStatus);h.reply(1,fixtureRoster);h.reply(2,null,404);await settle();
 assert.equal(h.calls[3].url,'/api/v1/snapshot');
 h.reply(3,snapshot());await settle();
 assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');
 assert.equal(h.ui.traffic.data.tag,'UNSUPPORTED');
 assert.equal(kpi(h,'messages').value,'—');
 h.emit('comparison-control',{action:'seek',value:50});
 // Absence is remembered: the replay goes straight to v1 with the same cursor.
 assert.equal(h.calls[6].url,'/api/v1/snapshot?at=50');
 h.reply(4,fixtureStatus);h.reply(5,fixtureRoster);h.reply(6,snapshot(50));await settle();
 assert.equal(h.ui.timeline.data.value,50);
});

test('v2 failures do not silently downgrade and retained native evidence is a last view',async()=>{
 const h=await nativeInitialized();
 await h.poll();h.reply(3,fixtureStatus);h.reply(4,fixtureRoster);h.reply(5,null,500);await settle();
 assert.equal(h.calls.length,6,'non-404 errors must not invoke a v1 fallback');
 assert.equal(h.ui.shell.data.available,false);
 assert.equal(h.ui.shell.data.source,'UNAVAILABLE · LAST VIEW');
 assert.match(h.ui.traffic.data.tag,/LAST VIEW/);
 assert.equal(kpi(h,'messages').value,4,'retained count may remain only with the last-view label');
});

test('shared charts render native receipt and index coverage without changing simulation defaults',async()=>{
 const live=await nativeInitialized(),h=componentHarness();
 const traffic=h.make('sentinel-traffic-chart',['h2','.tag','.traffic-summary','.chartlegend','#trafficChart','.unavailable-note']);
 traffic.instance.update(live.ui.traffic.data);
 assert.match(traffic.nodes['#trafficChart'].innerHTML,/−1h/);
 assert.doesNotMatch(traffic.nodes['#trafficChart'].innerHTML,/−60s/);
 assert.match(traffic.nodes['.chartlegend'].innerHTML,/Recorded/);
 traffic.instance.update({available:true,bins:Array.from({length:12},()=>[0,0])});
 assert.equal(traffic.nodes['h2'].textContent,'05 / Traffic · trailing minute');
 assert.match(traffic.nodes['#trafficChart'].innerHTML,/−60s/);
 assert.match(traffic.nodes['.chartlegend'].innerHTML,/Sent/);
 const mission=h.make('sentinel-mission-chart',['h2','.tag','#missionPlot','.unavailable-note']);
 mission.instance.update(live.ui.missions.data);
 assert.match(mission.nodes['#missionPlot'].innerHTML,/Declared/);
 assert.match(mission.nodes['#missionPlot'].innerHTML,/Indexed/);
 assert.match(mission.nodes['#missionPlot'].innerHTML,/Acceptance/);
 assert.doesNotMatch(mission.nodes['#missionPlot'].innerHTML,/<svg/);
 const health=h.make('sentinel-incident-radar',['h2','#incidentTag','#incidents']);
 health.instance.update(live.ui.incidents.data);
 assert.match(health.nodes['#incidents'].innerHTML,/No assessed episodes/);
 assert.doesNotMatch(health.nodes['#incidents'].innerHTML,/No open incidents/);
});

test('global health evaluation never becomes project assessment and retains scope in all details',async()=>{
 const projection=nativeProjection();Object.assign(projection.payload.health,{source_evaluated_ns:ns(sampleTime),evaluated_ns:null,coverage:[{source:'ceremony',evaluated_ns:ns(sampleTime),partial:false,unavailable:false}]});
 const h=await nativeInitialized(projection);assert.equal(h.ui.incidents.data.emptyTitle,'No assessed episodes');assert.match(h.ui.incidents.data.emptyNote,/Source-global/);assert.equal(kpi(h,'incidents').value,'—');
 h.emit('event-filter',{value:'provenance'});h.emit('event-select',{id:'native:sample'});let detail=JSON.parse(h.pre.textContent);assert.equal(detail.health_scope,'rig');assert.equal(detail.health_coverage_scope,'source_global');assert.equal(detail.health_source_evaluated_ns,ns(sampleTime));assert.equal(detail.health_evaluated_ns,null);
 projection.payload.health.rows=[healthRow()];await h.poll();h.respond(3,snapshot(110),projection);await settle();h.emit('event-filter',{value:'health'});h.emit('event-select',{id:'native:health:'+healthRow().id});detail=JSON.parse(h.pre.textContent);assert.equal(detail.scope,'rig');assert.equal(detail.coverage_scope,'source_global');assert.equal(detail.source_evaluated_ns,ns(sampleTime));assert.equal(detail.evaluated_ns,null);
});
test('unbound global mission index never displays a zero project index count',async()=>{
 const projection=nativeProjection();projection.payload.missions={state:'unsupported',reason:'mission_scope_unverified',declared_total:38,indexed_count:0,rows:[]};
 const h=await nativeInitialized(projection);assert.equal(kpi(h,'tasks').value,'—');assert.match(kpi(h,'tasks').note,/Project binding unverified/);assert.equal(h.ui.missions.data.coverage.declared,38);assert.equal(h.ui.missions.data.coverage.indexed,null);assert.match(h.ui.missions.data.note,/Mission-to-project binding unverified/);assert.equal(h.ui.missions.data.accepted,undefined);
});


test('empty native filters identify the configured project and distinguish replay gaps',async()=>{
 const h=await nativeInitialized({state:'waiting',sample_id:null,received_ns:null,payload:null});
 h.emit('event-filter',{value:'transport'});
 assert.equal(h.ui.events.data.emptyTitle,'Native transport waiting.');
 assert.equal(h.ui.events.data.emptyNote,'No native sample received for fixture.');
 assert.match(h.ui.events.data.note,/^fixture · Native evidence waiting/);
 assert.equal(h.ui.traffic.data.note,'No native sample received for fixture.');
 assert.equal(h.ui.traffic.data.available,false);
 h.emit('comparison-control',{action:'seek',value:0});
 h.respond(3,snapshot(0));await settle();
 assert.equal(h.ui.events.data.emptyNote,'No native sample at this journal cursor.');
 assert.equal(h.ui.traffic.data.note,'No native sample at this journal cursor.');
});

test('native source failures expose their exact reason instead of generic missing evidence',async()=>{
 const reasons={
  source_unavailable:'OpenRig source could not be read.',
  source_invalid:'OpenRig response failed validation.',
  response_too_large:'OpenRig response exceeded the size limit.',
  unsupported_source_version:'OpenRig version is unsupported.',
  rig_scope_mismatch:'Rig identity/name mismatch.',
  source_boot_changed:'OpenRig boot changed during sampling.'
 };
 for(const [reason,expected] of Object.entries(reasons)){
  const projection=nativeProjection();
  for(const name of ['transport','health','missions'])Object.assign(projection.payload[name],{state:reason==='unsupported_source_version'?'unsupported':'unavailable',reason,rows:[]});
  const h=await nativeInitialized(projection);
  assert.equal(h.ui.traffic.data.available,false);assert.equal(h.ui.traffic.data.note,expected);
  assert.equal(h.ui.incidents.data.available,false);assert.equal(h.ui.incidents.data.note,expected);
  assert.notEqual(h.ui.incidents.data.emptyTitle,'No assessed episodes','source failure must not be presented as an empty assessment');
  assert.equal(h.ui.missions.data.coverage.indexed,null);assert.equal(h.ui.missions.data.note,expected);
  for(const value of ['transport','health','missions']){
   h.emit('event-filter',{value});assert.equal(h.ui.events.data.emptyNote,expected);
  }
 }
});

test('unsupported mission coverage renders known declarations without inventing a zero index',async()=>{
 const projection=nativeProjection();projection.payload.missions={state:'unsupported',reason:'mission_scope_unverified',declared_total:38,indexed_count:0,rows:[]};
 const live=await nativeInitialized(projection),h=componentHarness();
 const mission=h.make('sentinel-mission-chart',['h2','.tag','#missionPlot','.unavailable-note']);
 mission.instance.update(live.ui.missions.data);
 assert.match(mission.nodes['#missionPlot'].innerHTML,/<dt>Declared<\/dt><dd>38<\/dd>/);
 assert.match(mission.nodes['#missionPlot'].innerHTML,/<dt>Indexed<\/dt><dd>—<\/dd>/);
 assert.match(mission.nodes['#missionPlot'].innerHTML,/<dt>Acceptance<\/dt><dd>Unavailable<\/dd>/);
 assert.doesNotMatch(mission.nodes['#missionPlot'].innerHTML,/<svg|<dd>0<\/dd>/);
 assert.equal(mission.nodes['.unavailable-note'].textContent,'Mission-to-project binding unverified.');
 live.emit('event-filter',{value:'missions'});
 assert.equal(live.ui.events.data.emptyNote,'Mission-to-project binding unverified.');
 assert.equal(live.ui.traffic.data.available,true,'unsupported missions must not suppress retained transport');
});


test('native provenance uses the same replay-gap and v1-only support explanation',async()=>{
 const h=await nativeInitialized({state:'waiting',sample_id:null,received_ns:null,payload:null});
 h.emit('event-filter',{value:'provenance'});
 assert.equal(h.ui.events.data.emptyTitle,'Native provenance waiting.');
 assert.equal(h.ui.events.data.emptyNote,'No native sample received for fixture.');
 h.emit('comparison-control',{action:'seek',value:0});h.respond(3,snapshot(0));await settle();
 assert.equal(h.ui.events.data.emptyNote,'No native sample at this journal cursor.');
 h.emit('sentinel-control',{action:'live'});
 h.reply(6,fixtureStatus);h.reply(7,fixtureRoster);h.reply(8,null,404);await settle();
 h.reply(9,snapshot());await settle();
 assert.equal(h.ui.events.data.emptyTitle,'Native provenance unsupported.');
 assert.equal(h.ui.events.data.emptyNote,'Native API unsupported; v1 observations only.');
 assert.match(h.ui.events.data.note,/Native evidence unsupported/);
});

test('empty retained transport feed preserves unknown history completeness',async()=>{
 const projection=nativeProjection();Object.assign(projection.payload.transport,{state:'available',rows:[]});
 const h=await nativeInitialized(projection);h.emit('event-filter',{value:'transport'});
 assert.equal(h.ui.events.data.emptyTitle,'No retained transport rows.');
 assert.equal(h.ui.events.data.emptyNote,'Retained receipts; history completeness unknown.');
 assert.equal(h.ui.traffic.data.available,true);
 assert.equal(kpi(h,'messages').value,0,'an available retained window can contain zero rows without claiming complete history');
});

// Failure behaviour of the polling and replay paths.
const lastView=h=>({source:h.ui.shell.data.source,detail:h.ui.shell.data.errorDetail||''});

test('a failed read names the fixed path, status and an allowlisted reason only',async()=>{
 const h=await initialized();await h.poll();
 h.reply(5,{error:'journal unavailable'},503);await settle();
 assert.equal(lastView(h).source,'UNAVAILABLE · LAST VIEW');
 assert.equal(lastView(h).detail,'GET /api/v2/snapshot: HTTP 503, journal unavailable.');
 await h.poll();h.reply(3+3,{error:'SECRET '+['','Users','someone'].join('/')+' token=abc'},500);await settle();
 assert.equal(lastView(h).detail,'GET /api/v1/status: HTTP 500.');
 assert.doesNotMatch(JSON.stringify(h.ui.shell.data),/SECRET|token=abc/);
});

test('timeout and network failures are distinguished without a query string',async()=>{
 const h=await initialized();h.emit('comparison-control',{action:'seek',value:50});
 h.calls[5].reject(new TypeError('fetch failed: http://127.0.0.1/private'));await settle();
 assert.equal(lastView(h).detail,'GET /api/v2/snapshot: network error.');
 const t=await initialized({cooperativeAbort:false});await t.poll();await t.fire(t.timeoutIds()[0]);
 assert.equal(lastView(t).detail,'Observation read timed out.');
});

test('a failed replay read is retried at the selected cursor until it succeeds',async()=>{
 const h=await initialized();h.emit('comparison-control',{action:'seek',value:50});
 h.reply(5,{error:'journal unavailable'},503);await settle();
 await h.poll();assert.equal(h.calls[8]?.url,'/api/v2/snapshot?at=50');
 h.respond(6,snapshot(50));await settle();
 assert.equal(h.ui.timeline.data.value,50);assert.equal(h.ui.shell.data.source,'OBSERVED · REPLAY');
 await h.poll();assert.equal(h.calls.length,9,'a successful replay does not keep polling');
});

test('a rejected replay cursor is not retried forever',async()=>{
 const h=await initialized();h.emit('comparison-control',{action:'seek',value:50});
 h.reply(5,{error:'invalid query'},400);await settle();
 await h.poll();assert.equal(h.calls.length,6);
});

test('pausing before the first snapshot still obtains one',async()=>{
 const h=harness();h.emit('sentinel-control',{action:'pause'});await settle();
 assert.equal(h.calls.length,6);h.respond(3,snapshot());await settle();
 assert.equal(h.ui.shell.data.source,'OBSERVED · REPLAY');assert.equal(h.ui.timeline.data.value,100);
});

test('v2 absence is remembered until an explicit Follow re-probes it',async()=>{
 const h=harness();
 const legacy=async start=>{h.reply(start,fixtureStatus);h.reply(start+1,fixtureRoster);h.reply(start+2,{error:'not found'},404);await settle();h.reply(start+3,snapshot());await settle();};
 await legacy(0);await h.poll();
 assert.equal(h.calls[6].url,'/api/v1/snapshot');
 h.reply(4,fixtureStatus);h.reply(5,fixtureRoster);h.reply(6,snapshot());await settle();
 h.emit('sentinel-control',{action:'live'});
 assert.equal(h.calls[9].url,'/api/v2/snapshot');
});

test('marks and selection survive an ordinary pause, mark and Follow cycle',async()=>{
 const h=await initialized();h.emit('event-select',{id:'100'});h.emit('time-control',{action:'mark'});
 h.emit('sentinel-control',{action:'pause'});h.respond(3,snapshot(100));await settle();
 h.emit('time-control',{action:'mark'});h.emit('sentinel-control',{action:'live'});h.respond(6,snapshot(110,[log(100),log(110)]));await settle();
 assert.equal(h.ui.comparison.data.marks.length,2);
 assert.equal(h.ui.events.data.selected,100);assert.equal(h.detail.hidden,false);
});

test('malformed responses are rejected and the last good view is retained',async()=>{
 const bad=[
  [{...fixtureStatus,namespace:7},fixtureRoster,snapshot(),'/api/v1/status'],
  [fixtureStatus,{not:'an array'},snapshot(),'/api/v1/roster'],
  [fixtureStatus,fixtureRoster,{...snapshot(),seats:null},'/api/v2/snapshot'],
  [fixtureStatus,fixtureRoster,{...snapshot(),cursor:'110'},'/api/v2/snapshot']];
 for(const [status,roster,observation,path] of bad){
  const h=await initialized();await h.poll();
  h.reply(3,status);h.reply(4,roster);h.reply(5,{schema_version:'2.0.0',observation,native:{payload:null}});await settle();
  assert.deepEqual(lastView(h),{source:'UNAVAILABLE · LAST VIEW',detail:'GET '+path+': invalid response.'});
  assert.equal(h.ui.timeline.data.value,100);
  h.emit('scope-change',{field:'search',value:'lead'});
  assert.equal(h.ui.inspector.data.title,'foundation.lead','controls still work on the retained view');
 }
});

test('a render failure never leaves the header claiming live success, and recovers',async()=>{
 const h=await initialized();let broken=true,kpis=h.ui.kpis.data;
 Object.defineProperty(h.ui.kpis,'data',{configurable:true,get:()=>kpis,set:value=>{if(broken&&value.at(-1).value==='110')throw new Error('SECRET render detail');kpis=value;}});
 await h.poll();h.respond(3,snapshot(110));await settle();
 assert.deepEqual(lastView(h),{source:'UNAVAILABLE · LAST VIEW',detail:'The view could not be rendered.'});
 assert.equal(h.ui.timeline.data.value,100,'previous state is restored');
 broken=false;await h.poll();h.respond(6,snapshot(110));await settle();
 assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');assert.equal(lastView(h).detail,'');
});

test('the observed footer shows the safe failure cause and leaves simulation text alone',()=>{
 const selectors=['#projectTitle','#clock','#clockLabel','#source','#version','#status','#namespace','#viewSummary','#connectionNote'];
 for(const [simulated,expected] of [[false,'Monitor unavailable · last view unverified. GET /api/v1/status: HTTP 503.'],[true,'Fixture notice']]){
  const h=componentHarness(),{instance,nodes}=h.make('sentinel-shell',selectors);
  instance.simulated=simulated;nodes['#source'].classList={toggle(){}};
  instance.update({available:false,notice:'Fixture notice',errorDetail:'GET /api/v1/status: HTTP 503.'});
  assert.equal(nodes['#connectionNote'].textContent,expected);
 }
});

// Notification stream: invalidations only; snapshots remain the data path.
async function streaming(){
 const h=harness({stream:true});h.respond(0,snapshot());await settle();
 assert.equal(h.sources.length,1);assert.equal(h.sources[0].url,'/api/v2/events');
 return h;
}
// Deliver the stream's initial event and answer the read it causes.
async function live(){
 const h=await streaming();h.advance(1000);h.notify();h.respond(3,snapshot());await settle();return h;
}

test('a notification burst never aborts a read and causes one trailing read',async()=>{
 const h=await live();h.advance(1000);
 for(let i=0;i<20;i++)h.notify({observation_cursor:101+i});
 assert.equal(h.calls.length,9);assert.ok(h.calls.slice(6).every(call=>!call.signal.aborted));
 h.respond(6,snapshot(105));await settle();
 assert.equal(h.ui.timeline.data.value,105);
 assert.equal(h.calls.length,9,'the trailing read waits for the one-second throttle');
 await h.throttled();assert.equal(h.calls.length,12);
 h.respond(9,snapshot(120));await settle();
 assert.equal(h.ui.timeline.data.value,120);assert.equal(h.calls.length,12);
});

test('a connected stream replaces two-second polling with a ten-second age refresh',async()=>{
 const h=await live();
 for(let i=0;i<4;i++){h.advance(2000);await h.poll();}
 assert.equal(h.calls.length,6);
 h.advance(2000);await h.poll();assert.equal(h.calls.length,9);
 assert.match(h.ui.timeline.data.note,/up to 10s/);
});

test('twenty silent seconds drop the stream, and pings keep it',async()=>{
 const h=await live(),source=h.sources[0];
 h.advance(15000);source.handlers.ping({data:'{}'});h.advance(15000);await h.poll();
 assert.equal(source.closed,false);h.respond(6,snapshot());await settle();
 h.advance(5000);await h.poll();assert.equal(source.closed,true);
 const before=h.calls.length;h.respond(before-3,snapshot());await settle();
 h.advance(2000);await h.poll();assert.equal(h.calls.length,before+3,'two-second polling resumed');
});

test('stream errors and invalid events fall back to polling with growing reconnect delays',async()=>{
 const h=await live();let answered=h.calls.length;
 const tick=async()=>{h.advance(2000);await h.poll();h.respond(answered,snapshot());answered=h.calls.length;await settle();};
 h.sources[0].handlers.error({});assert.equal(h.sources[0].closed,true);
 assert.equal(h.ui.shell.data.available,true,'a lost stream is not a failed producer');
 await tick();assert.equal(h.sources.length,2);
 h.notify({schema_version:'9.9.9'});assert.equal(h.sources[1].closed,true);
 await tick();assert.equal(h.sources.length,2,'second delay is four seconds');
 await tick();assert.equal(h.sources.length,3);
});

test('pause and replay close the stream and ignore late events; Follow reopens',async()=>{
 const h=await live(),source=h.sources[0];
 h.emit('sentinel-control',{action:'pause'});assert.equal(source.closed,true);
 h.respond(6,snapshot(100));await settle();
 h.advance(2000);h.notify({observation_cursor:500},source);assert.equal(h.calls.length,9);
 h.emit('comparison-control',{action:'seek',value:50});h.respond(9,snapshot(50));await settle();
 assert.equal(h.sources.length,1);
 h.emit('sentinel-control',{action:'live'});h.respond(12,snapshot());await settle();
 assert.equal(h.sources.length,2);
});

test('hidden and unloaded pages release the stream and resynchronize on return',async()=>{
 const h=await live();
 h.visibility(true);assert.equal(h.sources[0].closed,true);
 h.advance(2000);await h.poll();assert.equal(h.calls.length,6,'hidden pages do not poll every tick');
 h.visibility(false);assert.equal(h.calls.length,9);h.respond(6,snapshot());await settle();
 assert.equal(h.sources.length,2);
 h.page('pagehide');assert.equal(h.sources[1].closed,true);
 h.advance(2000);await h.poll();assert.equal(h.sources.length,2);
});

test('an epoch change or counter regression clears marks; an advance keeps them',async()=>{
 for(const [fields,kept] of [[{observation_cursor:130},1],[{epoch:'b2'},0],[{observation_cursor:5},0]]){
  const h=await live();h.emit('event-select',{id:'100'});h.emit('time-control',{action:'mark'});
  h.advance(1000);h.notify(fields);
  assert.equal(h.ui.comparison.data.marks.length,kept,JSON.stringify(fields));
  assert.equal(h.detail.hidden,kept===0);
 }
});

test('a receiver without v2 never opens an event stream',async()=>{
 const h=harness({stream:true});h.reply(0,fixtureStatus);h.reply(1,fixtureRoster);h.reply(2,{error:'not found'},404);await settle();
 h.reply(3,snapshot());await settle();h.advance(2000);await h.poll();
 assert.equal(h.sources.length,0);
});

test('replay wording does not claim to freeze the live native sample or receipt time',async()=>{
 const h=await initialized(),receipt=()=>h.ui.coverage.data.fields.find(row=>/Receipt/i.test(row.label)).label;
 assert.equal(receipt(),'Receipt UTC');
 h.emit('sentinel-control',{action:'pause'});h.respond(3,snapshot());await settle();
 assert.equal(receipt(),'Latest receipt UTC');
 assert.match(h.ui.timeline.data.note,/earlier than the sample seen live/);
});

// Receiver-local intake diagnostics: current counters, independent of the observed snapshot.
const outcome=(code,stage,status,count,last_ns='1000000000000')=>({code,stage,status,retryable:status===503,count,last_ns});
const intakeBody=(outcomes=[],extra={})=>({schema_version:'1.0.0',epoch:'a1',since_ns:'1000000000000',outcomes,...extra});
const field=(h,label)=>h.ui.coverage.data.fields.find(row=>row.label===label)?.value;
const mixed=[outcome('records_received','commit',200,7),outcome('no_record','validate',200,2),outcome('source_mismatch','validate',400,3,'2000000000000'),outcome('malformed_json','parse',400,1,'1500000000000')];

test('intake counts and each rejection type are shown as current receiver-local data',async()=>{
 const h=await initialized();assert.equal(h.intakeCalls.length,1);
 assert.equal(field(h,'Intake now'),'Loading');assert.equal(field(h,'Rejected'),'—');
 await h.intake(intakeBody(mixed));
 assert.deepEqual([field(h,'Requests'),field(h,'Rejected'),field(h,'Empty')],['13','4','2']);
 assert.equal(field(h,'source_mismatch'),'validate · 400 · ×3');
 assert.equal(field(h,'malformed_json'),'parse · 400 · ×1');
 assert.equal(field(h,'records_received'),undefined);
 assert.ok(!h.ui.coverage.data.fields.some(row=>/last|latest rejection/i.test(row.label)),'receiver clocks may regress: nothing is claimed to be latest');
 assert.match(field(h,'Intake now'),/Current/);
 assert.match(h.ui.coverage.data.note,/all local clients.*duplicates.*not producer delivery/);
});

test('an empty counter set is a known zero, distinct from unknown',async()=>{
 const h=await initialized();await h.intake(intakeBody());
 assert.deepEqual([field(h,'Requests'),field(h,'Rejected'),field(h,'Empty'),field(h,'Rejection types')],['0','0','0','None counted']);
});

test('diagnostics keep refreshing during replay and are labeled as current, not replay',async()=>{
 const h=await initialized();await h.intake(intakeBody(mixed));
 h.emit('comparison-control',{action:'seek',value:50});h.respond(3,snapshot(50));await settle();
 await h.intakeTick();assert.equal(h.intakeCalls.length,2);
 await h.intake(intakeBody([outcome('no_record','validate',200,9)]));
 assert.equal(field(h,'Empty'),'9');assert.equal(field(h,'Intake now'),'Current, not replay');
 assert.equal(h.ui.timeline.data.value,50);
});

test('a diagnostics failure marks counters stale without invalidating observations',async()=>{
 const h=await initialized();await h.intake(intakeBody(mixed));
 await h.intakeTick();await h.intake({error:'SECRET detail'},503);
 assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');assert.equal(h.ui.shell.data.available,true);
 assert.equal(field(h,'Intake now'),'Stale · GET /api/v2/intake: HTTP 503.');assert.equal(field(h,'Rejected'),'4');
 assert.doesNotMatch(JSON.stringify(h.ui.coverage.data),/SECRET/);
});

test('a hung diagnostics read times out alone and does not stop snapshot polling',async()=>{
 const h=await initialized({cooperativeAbort:false});
 await h.poll();assert.equal(h.calls.length,6);h.respond(3,snapshot(110));await settle();
 assert.equal(h.ui.timeline.data.value,110);
 await h.intakeTick();assert.equal(h.intakeCalls.length,1,'one diagnostics read at a time');
 const id=[...h.timers].find(([,t])=>t.delay===5000)[0];await h.fire(id);
 assert.equal(field(h,'Intake now'),'Unavailable · timed out.');assert.equal(h.ui.shell.data.available,true);
});

test('a receiver without the route shows unknown, never zero, and is re-probed by Follow',async()=>{
 for(const status of [404,405]){
  const h=await initialized();await h.intake({error:'not found'},status);
  assert.equal(field(h,'Intake now'),'Not offered by this receiver');
  assert.deepEqual([field(h,'Requests'),field(h,'Rejected'),field(h,'Empty'),field(h,'Rejection types')],['—','—','—','—']);
  await h.intakeTick();assert.equal(h.intakeCalls.length,1);
  h.emit('sentinel-control',{action:'live'});assert.equal(h.intakeCalls.length,2);
 }
});

test('unknown keys, enums and unsafe numbers are rejected without being displayed',async()=>{
 const row=outcome('source_mismatch','validate',400,1);
 for(const body of [intakeBody([],{SECRET:1}),intakeBody([{...row,code:'SECRET'}]),intakeBody([{...row,stage:'SECRET'}]),intakeBody([{...row,status:500}]),
  intakeBody([{...row,SECRET:1}]),intakeBody([{...row,count:2**53}]),intakeBody([{...row,count:-1}]),intakeBody([{...row,last_ns:'9'.repeat(30)}]),
  intakeBody([{...outcome('no_record','validate',400,1)}]),intakeBody([],{schema_version:'2.0.0'})]){
  const h=await initialized();await h.intake(body);
  assert.equal(field(h,'Intake now'),'Unavailable · GET /api/v2/intake: invalid response.',JSON.stringify(body));
  assert.equal(field(h,'Rejected'),'—');assert.doesNotMatch(JSON.stringify(h.ui.coverage.data),/SECRET/);
 }
});

test('saturated totals are shown as lower bounds and regressed clocks do not throw',async()=>{
 const h=await initialized(),max=Number.MAX_SAFE_INTEGER;
 await h.intake(intakeBody([outcome('records_received','commit',200,max,'1'),outcome('source_mismatch','validate',400,max,'0')],{since_ns:'9999999999999999999'}));
 assert.equal(field(h,'Requests'),'≥'+max.toLocaleString());assert.equal(field(h,'Rejected'),'≥'+max.toLocaleString());
 assert.equal(field(h,'Empty'),'0');
});

test('the rejection summary is the first coverage row so the short panel shows it unscrolled',async()=>{
 const h=await initialized(),first=()=>[h.ui.coverage.data.fields[0].label,h.ui.coverage.data.fields[0].value];
 assert.deepEqual(first(),['Intake rejected','Unknown']);
 await h.intake(intakeBody(mixed));assert.deepEqual(first(),['Intake rejected','4 of 13']);
 await h.intakeTick();await h.intake({},503);assert.deepEqual(first(),['Intake rejected','4 of 13 · stale']);
 h.emit('comparison-control',{action:'seek',value:50});h.respond(3,snapshot(50));await settle();
 await h.intakeTick();await h.intake(intakeBody(mixed));assert.deepEqual(first(),['Intake rejected','4 of 13 · now']);
});

test('only the receiver\'s exact outcome tuples are accepted, each at most once',async()=>{
 const good=outcome('source_mismatch','validate',400,1),journal=outcome('journal_unavailable','commit',503,1);
 for(const outcomes of [[{...good,stage:'parse'}],[{...good,status:403}],[{...good,retryable:true}],[{...journal,retryable:false}],[good,{...good,count:2}],[outcome('instance_changed','validate',400,1)]]){
  const h=await initialized();await h.intake(intakeBody(outcomes));
  assert.equal(field(h,'Rejected'),'—',JSON.stringify(outcomes));assert.match(field(h,'Intake now'),/invalid response/);
 }
 const h=await initialized();await h.intake(intakeBody([good,journal,outcome('native_config_changed','commit',400,1)]));
 assert.equal(field(h,'Rejected'),'3');
});

test('epoch tokens and uint64 timestamps follow the receiver schema bounds',async()=>{
 const max='18446744073709551615',row=extra=>[outcome('no_record','validate',200,1,extra)];
 for(const body of [intakeBody([],{since_ns:'01'}),intakeBody([],{since_ns:'18446744073709551616'}),intakeBody(row('007')),intakeBody(row('1'.repeat(21))),
  intakeBody([],{epoch:''}),intakeBody([],{epoch:'has space'}),intakeBody([],{epoch:'a'.repeat(257)})]){
  const h=await initialized();await h.intake(body);assert.match(field(h,'Intake now'),/invalid response/,JSON.stringify(body));
 }
 const h=await initialized();await h.intake(intakeBody(row(max),{since_ns:max,epoch:'A.b_c:-'+'9'.repeat(200)}));
 assert.equal(field(h,'Empty'),'1');assert.match(field(h,'Intake now'),/^Current/);
});

test('a zero-count outcome row is invalid; an empty outcome list is not',async()=>{
 for(const row of [outcome('source_mismatch','validate',400,0),outcome('records_received','commit',200,0)]){
  const h=await initialized();await h.intake(intakeBody([row]));
  assert.equal(field(h,'Rejected'),'—',JSON.stringify(row));assert.match(field(h,'Intake now'),/invalid response/);
 }
 const h=await initialized();await h.intake(intakeBody([]));assert.equal(field(h,'Rejected'),'0');
});

// Optional v3 source evidence: current, independent of observations and never joined to seats.
const SHA='f2174d45144b8754e01a9d433e953c4049f86d86';
const job=(id,name,conclusion='success',status='completed')=>({id:String(id),name,status,conclusion,started_at:'2026-11-30T09:00:00Z',completed_at:'2026-11-30T09:01:00Z'});
const github=(extra={},jobs=[job(1,'build'),job(2,'test')])=>({schema_version:'1.0.0',provider:'github-actions',config_digest:'a'.repeat(64),state:'available',reason:'complete',outcome:'success',collection_start_ns:'1000000000000',collection_end_ns:'1000000000000',
 binding:{project_id:'fixture',repository_id:'1',owner:'owner',repository:'repo',commit_sha:SHA,workflow_id:'2',workflow_path:'.github/workflows/release.yml',event:'push',run_id:'463',required_jobs:['build','test']},
 run:{id:'463',attempt:1,status:'completed',conclusion:'success',created_at:'2026-11-30T09:00:00Z',updated_at:'2026-11-30T09:02:00Z'},jobs,coverage:{complete:true,truncated:false,jobs_seen:jobs.length,pages:1,missing:[],ambiguous:[]},retry_after_seconds:null,...extra});
const THREAD='01a22b6a-5253-7c73-8497-c70b488b8453';
const desktop=(extra={})=>({schema:'sentinel.desktop-evidence/1',project_id:'fixture',host_id:'host',epoch_id:'e1',policy_sha256:'b'.repeat(64),adapter_read_ns:'1000000000000',state:'observed',reason:null,source_sha256:'c'.repeat(64),source:'codex.wait_threads',ttl_seconds:90,
 coverage:{basis:'explicit_parent_successor_binding',configured:2,observed:1,history_completeness:'unknown'},
 threads:[{thread_id:THREAD,turn_id:THREAD,reported_turn_status:'completed',turn_started_at:null,turn_completed_at:null,collector_observed_ns:'1000000000000',timestamp_precision:'nanosecond',collector_age_ns:'5',freshness:'fresh'}],
 claims:{task_execution:'unverified',worker_process_liveness:'unknown',automatic_wake:'unverified',independent_task_acceptance:'unverified'},...extra});
const sample=(payload,extra={})=>({binding_epoch:'e'.repeat(32),config_digest:'d'.repeat(64),selection_revision:1,revision:2,received_ns:'1000000000000',observed_ns:'1000000000000',ttl_seconds:900,state:'current',admission:'current',error:null,payload,...extra});
const waiting={binding_epoch:'e'.repeat(32),config_digest:'d'.repeat(64),selection_revision:1,revision:null,received_ns:null,observed_ns:null,ttl_seconds:900,state:'waiting',admission:null,error:null,payload:null};
const envelope=(githubSource=null,desktopSource=null,extra={})=>({schema_version:'3.0.0',project_id:'fixture',cursor:2,high_watermark:2,as_of_ns:'1000000000000',mode:'current',sources:{github:githubSource,desktop:desktopSource},...extra});
const builds=h=>h.ui.kpis.data.find(card=>card.id==='builds');
const filters=h=>h.ui.events.data.filters.map(f=>f.value);
async function withEvidence(body){const h=await initialized();await h.evidence(body);return h;}

test('a receiver without v3 keeps the existing build card and filters until Follow re-probes',async()=>{
 const h=await initialized(),before={card:builds(h),filters:filters(h)};
 await h.evidence({error:'not found'},404);
 assert.deepEqual(builds(h),before.card);assert.deepEqual(filters(h),before.filters);
 await h.evidenceTick();assert.equal(h.evidenceCalls.length,1);
 h.emit('sentinel-control',{action:'live'});assert.equal(h.evidenceCalls.length,2);
});

test('selected jobs are labeled with commit and run, and are green only when everything is current',async()=>{
 const h=await withEvidence(envelope(sample(github())));
 assert.equal(builds(h).label,'Selected GitHub build jobs');assert.equal(builds(h).value,'success');assert.equal(builds(h).tone,'ok');
 assert.match(builds(h).note,/^CURRENT · 2\/2 jobs · f2174d4 · run 463#1/);
});

test('stale, unknown, partial, unavailable, skipped and inconsistent evidence is never green',async()=>{
 for(const [source,value] of [
  [sample(github(),{state:'stale'}),'stale'],[sample(github(),{state:'unknown',admission:'future_clock'}),'unknown'],
  [sample(github({state:'partial',outcome:'unknown',reason:'missing_jobs'})),'unknown'],[sample(github({state:'unavailable',outcome:'unknown',reason:'rate_limited',run:null,jobs:[]})),'unknown'],
  [sample(github({outcome:'skipped'},[job(1,'build','skipped'),job(2,'test')])),'skipped'],[sample(github({},[job(1,'build','failure'),job(2,'test')])),'unknown'],
  [sample(github({},[job(1,'build')])),'unknown'],[waiting,'—']]){
  const h=await withEvidence(envelope(source));
  assert.equal(builds(h).value,value,JSON.stringify(source.payload?.outcome));assert.notEqual(builds(h).tone,'ok');
 }
});

test('evidence stays current and labeled during replay, and a failed read withdraws green',async()=>{
 const h=await withEvidence(envelope(sample(github())));
 h.emit('comparison-control',{action:'seek',value:50});h.respond(3,snapshot(50));await settle();
 assert.match(builds(h).note,/^CURRENT, not replay · /);
 await h.evidenceTick();assert.ok(h.evidenceCalls.every(call=>call.url==='/api/v3/evidence'),'the legacy slider cursor is never sent');
 await h.evidence({error:'journal unavailable'},503);
 assert.equal(builds(h).value,'stale');assert.notEqual(builds(h).tone,'ok');assert.equal(h.ui.shell.data.available,true);
});

test('failed evidence reads relabel retained feed rows and selected details until recovery',async()=>{
 for(const filter of ['github','desktop']){
  const value=envelope(sample(github()),sample(desktop())),h=await withEvidence(value);
  h.emit('event-filter',{value:filter});h.emit('event-select',{id:h.ui.events.data.rows[1].id});
  const selected=h.ui.events.data.selected,rows=h.ui.events.data.rows.length;
  await h.evidenceTick();await h.evidence({},503);
  assert.equal(h.ui.events.data.note,'LAST READ source evidence · evidence read failed');
  assert.match(h.summary.textContent,/^LAST READ source evidence · evidence read failed/);
  assert.match(JSON.parse(h.pre.textContent).note,/^LAST READ source evidence · evidence read failed/);
  assert.equal(h.ui.events.data.rows.length,rows);assert.equal(h.ui.events.data.selected,selected);
  await h.evidenceTick();await h.evidence(value);
  assert.equal(h.ui.events.data.note,'CURRENT source evidence');
  assert.match(h.summary.textContent,/^CURRENT source evidence/);
 }
});

test('invalid evidence is rejected whole without showing its text',async()=>{
 const bad=[envelope(sample(github({SECRET:1}))),envelope(sample(github({outcome:'SECRET'}))),envelope(sample(github({},[job(1,'a\u0000SECRET')]))),
  envelope(sample(github()),null,{project_id:'other'}),envelope(sample(github({binding:{...github().binding,project_id:'other'}}))),
  envelope(sample(github(),{state:'SECRET'})),envelope(null,sample(desktop({claims:{task_execution:'verified'}}))),envelope(null,null,{SECRET:1}),envelope(null,null,{mode:'replay'})];
 for(const body of bad){
  const h=await withEvidence(body);
  assert.equal(builds(h).value,'—',JSON.stringify(body).slice(0,80));assert.match(builds(h).note,/Evidence unavailable/);
  assert.doesNotMatch(JSON.stringify([h.ui.kpis.data,h.ui.events.data]),/SECRET/);
 }
});

test('job and reported-turn rows are separate feed filters that never join seats or claim acceptance',async()=>{
 const h=await withEvidence(envelope(sample(github()),sample(desktop())));
 assert.equal(filters(h).slice(-2).join(),'github,desktop');
 h.emit('event-filter',{value:'github'});
 assert.equal(h.ui.events.data.rows.map(row=>row.type).join('|'),'SOURCE · AVAILABLE|JOB · SUCCESS|JOB · SUCCESS');
 h.emit('event-filter',{value:'desktop'});
 const rows=h.ui.events.data.rows;
 assert.equal(rows[0].description,'1 of 2 configured threads reported · history unknown');
 assert.equal(rows[1].type,'REPORTED TURN · COMPLETED');assert.match(rows[1].description,/acceptance unverified/);
 assert.match(h.ui.events.data.note,/^CURRENT source evidence/);
 assert.ok(!h.ui.inspector.data.fields.some(row=>/turn|GitHub/i.test(row.label)));
 h.emit('event-select',{id:rows[1].id});assert.match(h.pre.textContent,/independent_task_acceptance/);
 await h.poll();h.respond(3,snapshot(110));await settle();
 assert.equal(h.detail.hidden,false,'snapshot refreshes keep current source selection');
 await h.evidenceTick();await h.evidence(envelope(null,null));assert.equal(h.detail.hidden,true);
});

test('v3 evidence moves the stream to v3 and reacts to evidence revisions',async()=>{
 const h=await live();await h.evidence(envelope(sample(github())));
 assert.equal(h.sources[0].closed,true);assert.equal(h.sources.at(-1).url,'/api/v3/events');
 const notice=revision=>h.notify({schema_version:'3.0.0',evidence_revision:revision});
 notice(2);const reads=h.evidenceCalls.length;await h.evidence(envelope(sample(github())));
 notice(2);assert.equal(h.evidenceCalls.length,reads);
 notice(3);assert.equal(h.evidenceCalls.length,reads+1);
});

test('a v3 stream that fails before any notice falls back to the v2 stream',async()=>{
 const h=await live();await h.evidence(envelope(sample(github())));
 h.sources.at(-1).handlers.error({});h.advance(2000);await h.poll();
 assert.equal(h.sources.at(-1).url,'/api/v2/events');
});

test('a failed collection reads as unknown with its fixed error, not as waiting',async()=>{
 const failed=sample(null,{state:'unknown',error:'source_unavailable'});
 const h=await withEvidence(envelope(failed,{...failed,error:'source_invalid'}));
 assert.equal(builds(h).value,'unknown');assert.match(builds(h).note,/collection failed · source_unavailable/);
 h.emit('event-filter',{value:'desktop'});
 assert.equal(h.ui.events.data.rows.length,1);assert.equal(h.ui.events.data.rows[0].type,'SOURCE · UNKNOWN');
 assert.match(h.ui.events.data.rows[0].description,/source_invalid · coverage unknown/);
});

test('wrapper errors follow the receiver rules',async()=>{
 for(const source of [sample(null),sample(github(),{error:'source_invalid'}),sample(null,{state:'unknown',error:'SECRET'}),{...waiting,error:'source_invalid'}]){
  const h=await withEvidence(envelope(source));assert.match(builds(h).note,/Evidence unavailable/,JSON.stringify(source.error));
 }
});

test('reported turn age and freshness come from capture time and the wrapper, never adapter read time',async()=>{
 const turn={...desktop().threads[0],collector_age_ns:'125000000000',freshness:'stale'};
 const payload=desktop({state:'stale',threads:[turn],adapter_read_ns:'999000000000000'});
 for(const [extra,expected,type] of [[{},/captured 125s ago · stale/,'SOURCE · STALE'],[{state:'unknown',admission:'clock_regression'},/freshness unknown/,'SOURCE · UNKNOWN']]){
  const h=await withEvidence(envelope(null,sample(payload,extra)));h.emit('event-filter',{value:'desktop'});
  const [source,row]=h.ui.events.data.rows;
  assert.equal(source.type,type);assert.match(row.description,expected);
  if(extra.state)assert.doesNotMatch(row.description,/ago/);
 }
 const old=await withEvidence(envelope(null,sample(desktop(),{state:'stale'})));old.emit('event-filter',{value:'desktop'});
 assert.equal(old.ui.events.data.rows[0].type,'SOURCE · STALE','a current payload never overrides a stale wrapper');
});

test('generated wrapper and payload bounds are enforced',async()=>{
 const g=extra=>envelope(sample(github(extra))),b=extra=>g({binding:{...github().binding,...extra}}),c=extra=>g({coverage:{...github().coverage,...extra}});
 const bad=[envelope(sample(github(),{binding_epoch:'short'})),envelope(sample(github(),{ttl_seconds:4})),envelope(sample(github(),{ttl_seconds:86401})),
  envelope(sample(github(),{revision:2**53})),envelope(sample(github()),null,{high_watermark:2**53}),
  b({required_jobs:[]}),b({required_jobs:['build','build']}),b({repository:'..'}),c({pages:11}),c({jobs_seen:1001}),c({missing:['x','x']}),
  g({retry_after_seconds:0}),envelope(null,sample(desktop({ttl_seconds:9}))),envelope(null,sample(desktop({ttl_seconds:601})))];
 for(const body of bad){const h=await withEvidence(body);assert.match(builds(h).note,/Evidence unavailable/,JSON.stringify(body).slice(0,160));}
 const ok=await withEvidence(envelope(sample(github({retry_after_seconds:86400}),{ttl_seconds:86400}),sample(desktop({ttl_seconds:600}),{ttl_seconds:5})));
 assert.equal(builds(ok).value,'success');
});

// One followed page holds at most one open stream.
const open=h=>h.sources.filter(source=>!source.closed).map(source=>source.url);
const v3Notice=(extra={})=>({schema_version:'3.0.0',evidence_revision:5,...extra});
async function onV3(){
 const h=await live();await h.evidence(envelope(sample(github())));h.notify(v3Notice());await h.evidence(envelope(sample(github())));
 h.advance(1000);h.emit('time-control',{action:'mark'});return h;
}

test('a source-only revision change rereads evidence without disturbing observations',async()=>{
 const h=await onV3(),reads=h.evidenceCalls.length;
 h.notify(v3Notice({evidence_revision:6}));
 assert.equal(h.evidenceCalls.length,reads+1);assert.equal(h.ui.comparison.data.marks.length,1);
 assert.deepEqual([...open(h)],['/api/v3/events']);
});

test('notices outside their exact schema fall back to polling and change nothing',async()=>{
 for(const bad of [v3Notice({SECRET:1}),v3Notice({schema_version:'1.0.0'}),v3Notice({epoch:'has space'}),v3Notice({epoch:'a'.repeat(257)}),v3Notice({epoch:'b2',observation_cursor:2**53}),
  v3Notice({epoch:'b2',native_sample_id:-1}),v3Notice({epoch:'b2',evidence_revision:2**53}),v3Notice({epoch:'b2',evidence_revision:undefined})]){
  const h=await onV3(),source=h.sources.at(-1),reads=h.evidenceCalls.length;
  h.notify(bad);
  assert.equal(source.closed,true,JSON.stringify(bad));assert.equal(h.ui.comparison.data.marks.length,1);
  assert.equal(h.evidenceCalls.length,reads);assert.equal(open(h).length,0);
  h.advance(2000);await h.poll();h.notify(v3Notice());
  assert.equal(h.ui.comparison.data.marks.length,1,'accepted counters were not moved by the rejected notice');
 }
 const v2=await live();v2.notify({evidence_revision:1});assert.equal(v2.sources[0].closed,true);
});

test('an epoch change or evidence revision regression clears marks and rereads evidence',async()=>{
 for(const change of [{epoch:'b2'},{evidence_revision:4}]){
  const h=await onV3(),reads=h.evidenceCalls.length;
  h.notify(v3Notice(change));
  assert.equal(h.ui.comparison.data.marks.length,0,JSON.stringify(change));assert.equal(h.evidenceCalls.length,reads+1);
 }
});

test('losing v3 returns to a single v2 stream',async()=>{
 const h=await onV3();await h.evidenceTick();await h.evidence({error:'not found'},404);
 assert.deepEqual([...open(h)],['/api/v2/events']);
 const absent=await live();await absent.evidence({error:'not found'},404);
 absent.advance(2000);await absent.poll();assert.deepEqual([...open(absent)],['/api/v2/events']);assert.equal(absent.sources.length,1);
});

test('a later read never renews a reported capture age',async()=>{
 const turn={...desktop().threads[0],collector_age_ns:'30000000000'};
 const h=await withEvidence(envelope(null,sample(desktop({threads:[turn]}))));h.emit('event-filter',{value:'desktop'});
 await h.evidenceTick();await h.evidence(envelope(null,sample(desktop({threads:[{...turn,collector_age_ns:'40000000000'}],adapter_read_ns:'9000000000000000000'}))));
 assert.match(h.ui.events.data.rows[1].description,/captured 40s ago/);
 await h.evidenceTick();await h.evidence({},503);assert.match(h.ui.events.data.rows[1].description,/freshness unknown/);
});

test('green also requires the bound run and untruncated coverage with nothing missing or ambiguous',async()=>{
 const run=extra=>({run:{...github().run,...extra}}),cover=extra=>({coverage:{...github().coverage,...extra}});
 for(const change of [run({id:'999'}),run({status:'in_progress',conclusion:null}),cover({truncated:true}),cover({missing:['lint']}),cover({ambiguous:['build']}),cover({complete:false})]){
  const h=await withEvidence(envelope(sample(github(change))));
  assert.equal(builds(h).value,'unknown',JSON.stringify(change));assert.notEqual(builds(h).tone,'ok');
 }
 // An unrelated failing job fails the enclosing workflow, not the selected jobs.
 const h=await withEvidence(envelope(sample(github(run({conclusion:'failure'})))));
 assert.equal(builds(h).value,'success');
});

test('a hidden or restored page shows evidence as refreshing until a new read succeeds',async()=>{
 for(const [leave,back] of [[h=>h.visibility(true),h=>h.visibility(false)],[h=>h.page('pagehide'),h=>h.page('pageshow')]]){
  const h=await withEvidence(envelope(sample(github())));h.emit('event-filter',{value:'github'});h.emit('event-select',{id:h.ui.events.data.rows[1].id});
  leave(h);
  assert.equal(builds(h).value,'refreshing','withdrawn on leaving, so a restored paint is never green');assert.notEqual(builds(h).tone,'ok');
  back(h);
  assert.equal(builds(h).value,'refreshing');assert.match(builds(h).note,/^LAST READ · refreshing/);assert.doesNotMatch(builds(h).note,/failed/);
  assert.equal(h.ui.events.data.note,'LAST READ source evidence · refreshing');
  assert.match(h.summary.textContent,/^LAST READ source evidence · refreshing/);
  assert.match(JSON.parse(h.pre.textContent).note,/^LAST READ source evidence · refreshing/);
  assert.equal(h.ui.events.data.rows.length,3);assert.equal(h.detail.hidden,false,'retained details stay');
  await h.evidence(envelope(sample(github())));assert.equal(builds(h).value,'success');
  assert.equal(h.ui.events.data.note,'CURRENT source evidence');
 }
});

test('a read started before the page was hidden cannot restore green',async()=>{
 const h=await withEvidence(envelope(sample(github())));
 await h.evidenceTick();const early=h.evidenceCalls.length;
 h.visibility(true);h.visibility(false);
 await h.evidence(envelope(sample(github())));
 assert.equal(builds(h).value,'refreshing');assert.equal(h.evidenceCalls.length,early+1,'a fresh read replaces the discarded one');
 await h.evidence({},503);assert.equal(builds(h).value,'stale');assert.match(builds(h).note,/evidence read failed/);
});

test('ordinary ten-second polling does not flicker the card',async()=>{
 const h=await withEvidence(envelope(sample(github())));
 await h.evidenceTick();assert.equal(builds(h).value,'success');
 await h.evidence(envelope(sample(github())));assert.equal(builds(h).value,'success');
});

test('a refused v3 stream stays on one v2 stream until explicit Follow',async()=>{
 const h=await live();await h.evidence(envelope(sample(github())));
 h.sources.at(-1).handlers.error({});h.advance(2000);await h.poll();
 h.advance(60000);await h.evidenceTick();await h.evidence(envelope(sample(github())));
 assert.equal(h.sources.filter(source=>!source.closed).map(source=>source.url).join(),'/api/v2/events');
 h.emit('sentinel-control',{action:'live'});h.respond(h.calls.length-3,snapshot());await settle();await h.evidence(envelope(sample(github())));
 assert.equal(h.sources.filter(source=>!source.closed).map(source=>source.url).join(),'/api/v3/events');
});
