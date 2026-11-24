import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

// Execute the real adapter with a boundary-only UI/fetch/clock harness. These
// deterministic tests make no claim about browser rendering or live telemetry.
const source=(await readFile(new URL('../web/assets/live-adapter.js',import.meta.url),'utf8'))
  .replace(/^import \{components\} from '\.\/sentinel-elements\.js';\s*$/m,'');
const settle=async()=>{for(let i=0;i<16;i++)await Promise.resolve();};
function harness({cooperativeAbort=true}={}){
 const listeners=new Map(),calls=[],timers=new Map();let nextTimer=1;
 const summary={textContent:''},pre={textContent:''};
 const detail={hidden:true,open:false,querySelector:s=>s==='summary'?summary:pre};
 const ui=Object.fromEntries(['shell','kpis','pods','scope','mesh','inspector','events','incidents','timeline','traffic','activity','comparison','matrix','missions','coverage','legend'].map(name=>[name,{}]));
 ui.shell.addEventListener=(type,listener)=>listeners.set(type,listener);
 ui.events.querySelector=()=>detail;
 ui.events.inspect=(record,label)=>{detail.hidden=false;detail.open=true;summary.textContent=label;pre.textContent=JSON.stringify(record,null,2);};
 const setTimer=(callback,delay,repeat=false)=>{const id=nextTimer++;timers.set(id,{callback,delay,repeat});return id;};
 const context=vm.createContext({
  components:()=>ui,AbortController,console,
  document:{title:''},
  matchMedia:()=>({matches:true,addEventListener(){}}),
  setTimeout:(fn,delay)=>setTimer(fn,delay),
  clearTimeout:id=>timers.delete(id),
  setInterval:(fn,delay)=>setTimer(fn,delay,true),
  fetch:(url,{signal})=>new Promise((resolve,reject)=>{
   calls.push({url,signal,resolve,reject});
   if(cooperativeAbort)signal.addEventListener('abort',()=>reject(Object.assign(new Error('Cancelled'),{name:'AbortError'})),{once:true});
  })
 });
 vm.runInContext(source,context,{filename:'live-adapter.js'});
 const emit=(type,data)=>listeners.get(type)({detail:data});
 const respond=(start,snapshot)=>{const values=[fixtureStatus,fixtureRoster,snapshot];calls.slice(start,start+3).forEach((call,i)=>call.resolve({ok:true,json:async()=>values[i]}));};
 const timeoutIds=()=>[...timers].filter(([,t])=>t.delay===8000).map(([id])=>id);
 return {ui,calls,timers,detail,summary,pre,emit,respond,timeoutIds,
  async fire(id){const timer=timers.get(id);assert.ok(timer,'timer must still be scheduled');if(!timer.repeat)timers.delete(id);timer.callback();await settle();},
  async poll(){const timer=[...timers.values()].find(t=>t.repeat);timer.callback();await settle();}
 };
}
const fixtureStatus={version:'0.4.1.dev2',title:'Adapter fixture',project_id:'fixture',namespace:'test-only',bindings:1,last_received_ns:'1000000000000'};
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
 assert.equal(h.calls[8].url,'/api/v1/snapshot?at=100');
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
 assert.equal(h.calls[5].url,'/api/v1/snapshot?at=50');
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
  constructor(){this.textContent='';this.nodes=[];this.attributes={};containers.push(this);}
  set innerHTML(value){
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
