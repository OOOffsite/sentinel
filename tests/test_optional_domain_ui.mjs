import test from 'node:test';
import assert from 'node:assert/strict';
import {fleetView, recoveryView, mountFleet, mountRecovery} from '../web/assets/task-view.js';

const identity={id:'alpha',project_id:'project-alpha'};
const fleet={schema_version:'sentinel.fleet-snapshot/1',project_id:identity.project_id,namespace:identity.id,
 revision:0,state:'waiting',payload:null,replay:false,ttl_seconds:30};
const recovery={schema_version:'sentinel.recovery-snapshot/1',project_id:identity.project_id,namespace:identity.id,
 revision:0,state:'waiting',payload:null,continuity:'waiting'};
const settle=async()=>{for(let i=0;i<12;i++)await Promise.resolve();};

// Minimal DOM boundary only. Browser rendering is qualified separately.
class Element {
 constructor(document,tag){this.ownerDocument=document;this.tagName=tag;this.children=[];this.attributes=new Map();this.listeners=new Map();this.style={};this.value='';this.nodeType=1;this.parent=null;this.copy='';}
 append(...children){for(const child of children){child.parent=this;this.children.push(child);}}
 replaceChildren(...children){for(const child of this.children)child.parent=null;this.children=[];this.copy='';this.append(...children);}
 setAttribute(key,value){this.attributes.set(key,String(value));}
 removeAttribute(key){this.attributes.delete(key);}
 addEventListener(type,handler){this.listeners.set(type,handler);}
 emit(type){this.listeners.get(type)?.({preventDefault(){}});}
 checkValidity(){return /^\d+$/.test(this.value);}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(child=>child!==this);this.parent=null;}
 set textContent(value){this.copy=String(value);this.children=[];}
 get textContent(){return this.copy+this.children.map(child=>child.textContent).join(' ');}
 set innerHTML(_){throw Error('Dynamic HTML is forbidden');}
}
function find(root,tag){return [...(root.tagName===tag?[root]:[]),...root.children.flatMap(child=>find(child,tag))];}
function harness(){
 const document={createElement(tag){return new Element(document,tag);}},root=document.createElement('main'),calls=[];
 const fetchImpl=(url,options)=>new Promise(resolve=>calls.push({url,signal:options.signal,resolve}));
 const reply=(index,value,status=200)=>calls[index].resolve({status,ok:status===200,text:async()=>JSON.stringify(value)});
 const first=mountFleet({root,identity,route:'/api/v4/namespaces/alpha/fleet',fetchImpl});
 const second=mountRecovery({root,identity,route:'/api/v4/namespaces/alpha/recovery',fetchImpl});
 return {root,calls,reply,destroy(){first.destroy();second.destroy();}};
}

test('optional-domain validators reject the other namespace and project',()=>{
 for(const [validate,value] of [[fleetView,fleet],[recoveryView,recovery]]){
  assert.equal(validate(value,identity),value);
  assert.throws(()=>validate({...value,namespace:'beta'},identity));
  assert.throws(()=>validate({...value,project_id:'project-beta'},identity));
  assert.throws(()=>validate({...value,revision:-1},identity));
 }
 assert.throws(()=>recoveryView({...recovery,payload:{project_id:'project-beta',services:[]}},identity));
});

test('fleet and recovery replay use separate cursors without changing the other domain',async()=>{
 const h=harness();
 try{
  h.reply(0,fleet);h.reply(1,recovery);await settle();
  const [fleetPanel,recoveryPanel]=h.root.children;
  find(fleetPanel,'input')[0].value='3';find(fleetPanel,'form')[0].emit('submit');
  assert.equal(h.calls[2].url,'/api/v4/namespaces/alpha/fleet?at=3');
  assert.match(recoveryPanel.textContent,/Recovery revision 0/);
  find(recoveryPanel,'input')[0].value='11';find(recoveryPanel,'form')[0].emit('submit');
  assert.equal(h.calls[3].url,'/api/v4/namespaces/alpha/recovery?at=11');
  h.reply(2,{...fleet,revision:3,replay:true});h.reply(3,{...recovery,revision:11});await settle();
  assert.match(fleetPanel.textContent,/Fleet revision 3/);
  assert.match(recoveryPanel.textContent,/Recovery revision 11/);
  const fleetLive=find(fleetPanel,'button').find(button=>button.textContent==='Follow current');
  fleetLive.emit('click');assert.equal(h.calls[4].url,'/api/v4/namespaces/alpha/fleet');
  assert.match(recoveryPanel.textContent,/Recovery revision 11/);
  h.reply(4,fleet);await settle();
 }finally{h.destroy();}
});

test('changing replay discards an older live response for the same domain',async()=>{
 const h=harness();
 try{
  const fleetPanel=h.root.children[0];
  find(fleetPanel,'input')[0].value='4';find(fleetPanel,'form')[0].emit('submit');
  assert.equal(h.calls[0].signal.aborted,true);
  h.reply(0,{...fleet,revision:99});await settle();
  assert.doesNotMatch(fleetPanel.textContent,/Fleet revision 99/);
  h.reply(2,{...fleet,revision:4,replay:true});await settle();
  assert.match(fleetPanel.textContent,/Fleet revision 4/);
  h.reply(1,{...recovery,namespace:'beta'});await settle();
  assert.match(h.root.children[1].textContent,/Recovery evidence unavailable/);
  assert.doesNotMatch(h.root.children[1].textContent,/beta/);
 }finally{h.destroy();}
});

test('disposing both panels aborts pending reads and ignores late replies',async()=>{
 const h=harness();
 h.destroy();
 assert.equal(h.root.children.length,0);
 assert.ok(h.calls.every(call=>call.signal.aborted));
 h.reply(0,fleet);h.reply(1,recovery);await settle();
 assert.equal(h.root.children.length,0);
});

test('historical recovery labels receipt-time freshness and clears the label on follow',async()=>{
 const h=harness();
 try{
  h.reply(0,fleet);h.reply(1,recovery);await settle();
  const panel=h.root.children[1],receipt={phase:'assessment',outcome:'eligible',freshness:'fresh',reconciliation:'matched'};
  const observed={...recovery,state:'available',revision:7,continuity:'continuous',
   payload:{project_id:identity.project_id,services:[{service_id:'api',receipt}]}};
  find(panel,'input')[0].value='7';find(panel,'form')[0].emit('submit');
  h.reply(2,observed);await settle();
  assert.match(panel.textContent,/historical|replay/i);
  assert.match(panel.textContent,/freshness.*receipt|receipt.*freshness/i);
  find(panel,'button').find(button=>button.textContent==='Follow current').emit('click');
  h.reply(3,{...observed,revision:8});await settle();
  assert.doesNotMatch(panel.textContent,/historical|replay/i);
  assert.match(panel.textContent,/Recovery revision 8/);
 }finally{h.destroy();}
});
