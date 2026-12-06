import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {namespaceRoute,parseNamespaces,namespaceContext,coverageLabel} from '../web/assets/namespaces.js';

const registry={schema_version:'1.0.0',namespaces:[{id:'alpha',display_name:'Alpha',project_id:'project-a',config_digest:'a'.repeat(64)},{id:'bravo',display_name:'Bravo',project_id:'project-b',config_digest:'b'.repeat(64)}]};
test('namespace registry requires explicit unique stable identifiers',()=>{
 assert.equal(parseNamespaces(registry).length,2);
 assert.throws(()=>parseNamespaces({...registry,namespaces:[registry.namespaces[0],registry.namespaces[0]]}));
 assert.throws(()=>parseNamespaces({...registry,schema_version:'2.0.0'}));
});
test('only explicit namespace paths can be constructed',()=>{
 assert.equal(namespaceRoute('alpha'),'/api/v1/namespaces/alpha/status');
 assert.equal(namespaceRoute('bravo','events'),'/api/v1/namespaces/bravo/events');
 assert.throws(()=>namespaceRoute('../alpha'));assert.throws(()=>namespaceRoute('alpha','coverage'));
});
test('a namespace context is immutable and cannot reach legacy or unlisted APIs',()=>{
 const entry={...registry.namespaces[0]},context=namespaceContext(entry);entry.id='bravo';
 assert.equal(context.route('/api/v2/snapshot?at=8'),'/api/v2/namespaces/alpha/snapshot?at=8');
 assert.equal(context.route('/api/v1/roster'),'/api/v1/namespaces/alpha/roster');
 assert.equal(context.identity.id,'alpha');assert.ok(Object.isFrozen(context.identity));
 for(const path of ['/api/v2/unknown','/api/v1/../status','https://example.com/api/v1/status'])assert.equal(context.route(path),null);
 assert.equal(context.streamEnabled,true);
 assert.equal(context.route('/api/v2/events'),'/api/v2/namespaces/alpha/events');
 assert.equal(context.route('/api/v3/evidence'),'/api/v3/namespaces/alpha/evidence');
 assert.equal(context.route('/api/v3/hooks'),'/api/v3/namespaces/alpha/hooks');
});

test('coverage is shown only for the exact selected namespace and project',()=>{
 const payload={schema_version:'1.0.0',namespace:'alpha',project_id:'project-a',domains:[{id:'github',state:'disabled'},{id:'desktop',state:'waiting'}]};
 assert.match(coverageLabel(registry.namespaces[0],payload),/GitHub: not configured.*Desktop: waiting/);
 assert.throws(()=>coverageLabel(registry.namespaces[1],payload));
 assert.throws(()=>coverageLabel(registry.namespaces[0],{...payload,domains:[payload.domains[0],payload.domains[0]]}));
});

// Reuse the existing boundary harness, executing the actual live adapter.
const harnessUrl=new URL('./test_live_adapter.mjs',import.meta.url).href;
const harnessSource=readFileSync(new URL(harnessUrl),'utf8').split('\ntest(')[0].replaceAll('import.meta.url',JSON.stringify(harnessUrl))+'\nexport {harness,settle,snapshot};';
const {harness,settle,snapshot}=await import('data:text/javascript,'+encodeURIComponent(harnessSource));
const statusFor=entry=>({version:'0.8.1a0',namespace:entry.id,project_id:entry.project_id,title:entry.display_name,bindings:0});
function answer(h,start,entry,cursor=4){
 h.reply(start,statusFor(entry));h.reply(start+1,[{seat:entry.id+'.lead',team:entry.id,runtime:'codex'}]);
 h.reply(start+2,{schema_version:'2.0.0',observation:{...snapshot(cursor),seats:[]},native:{state:'waiting',sample_id:null,received_ns:null,payload:null}});
}
test('switching clears replay and ignores late responses from the disposed namespace',async()=>{
 const h=harness({managed:true,cooperativeAbort:false,stream:true}),alpha=registry.namespaces[0],bravo=registry.namespaces[1];
 assert.equal(h.calls.length,0,'shared UI waits for an explicit selection');
 const first=h.mount(namespaceContext(alpha));answer(h,0,alpha);await settle();
 assert.equal(h.ui.shell.data.namespace,'alpha');h.emit('time-control',{action:'mark'});
 h.emit('comparison-control',{action:'seek',value:2});assert.equal(h.calls[5].url,'/api/v2/namespaces/alpha/snapshot?at=2');
 first.destroy();const second=h.mount(namespaceContext(bravo));
 assert.equal(h.ui.timeline.data.value,0);assert.equal(h.ui.comparison.data.marks.length,0);assert.equal(h.detail.hidden,true);
 answer(h,6,bravo,7);await settle();answer(h,3,alpha,2);await settle();
 assert.equal(h.ui.shell.data.namespace,'bravo');assert.equal(h.ui.timeline.data.value,7);
 assert.equal(h.ui.shell.data.source,'OBSERVED · FOLLOW');assert.equal(h.sources.length,2);assert.equal(h.sources[0].closed,true);assert.equal(h.sources[1].url,'/api/v2/namespaces/bravo/events');
 assert.ok(h.calls.slice(0,6).every(call=>call.signal.aborted));
 second.destroy();assert.equal([...h.timers.values()].filter(timer=>timer.repeat).length,0);
});
test('a mismatched namespace status fails closed without rendering another roster',async()=>{
 const h=harness({managed:true}),alpha=registry.namespaces[0],bravo=registry.namespaces[1];
 const session=h.mount(namespaceContext(alpha));answer(h,0,bravo);await settle();
 assert.equal(h.ui.shell.data.source,'UNAVAILABLE');assert.equal(h.ui.pods.data.groups.length,0);
 assert.equal(h.intakeCalls.length,1);assert.equal(h.evidenceCalls.length,1);assert.equal(h.hookCalls.length,1);
 session.destroy();
});

const hookPayload=(entry,seq=1)=>({schema:'sentinel.hook-evidence/1',source:'claude-code.project-hooks',project_id:entry.project_id,namespace:entry.id,read_ns:'1000000000000',state:'current',reason:null,ttl_seconds:90,retention_seconds:604800,capacity:2000,retained_count:1,last_sequence:seq,last_captured_ns:'999000000000',events:[{sequence:seq,captured_ns:'999000000000',hook_event:'Stop',session_ref:'a'.repeat(64),tool_category:'none'}],claims:{agent_liveness:'unverified',task_completion:'unverified',openrig_identity:'unverified',history_completeness:'unknown'}});
test('shared hook receipts are current separate evidence and never native agent activity',async()=>{
 const h=harness({managed:true}),alpha=registry.namespaces[0],session=h.mount(namespaceContext(alpha));
 answer(h,0,alpha);await settle();await h.hooks(hookPayload(alpha));h.emit('event-filter',{value:'hooks'});
 assert.equal(h.ui.events.data.rows.length,1);assert.match(h.ui.events.data.note,/CURRENT hook receipts/);
 h.emit('event-select',{id:'hook:1'});assert.match(h.pre.textContent,/agent_liveness/);assert.match(h.pre.textContent,/unverified/);
 h.emit('sentinel-control',{action:'pause'});assert.match(h.ui.events.data.note,/not replay/);
 assert.equal(h.ui.mesh.data.agents.size,1);assert.equal(h.ui.mesh.data.agents.get('seat:alpha.lead').observed,false);
 h.visibility(true);assert.match(h.ui.events.data.note,/LAST READ/);session.destroy();
});
test('hook and evidence replies for another namespace fail before the status read finishes',async()=>{
 const h=harness({managed:true}),alpha=registry.namespaces[0],bravo=registry.namespaces[1],session=h.mount(namespaceContext(alpha));
 await h.hooks(hookPayload(bravo));h.emit('event-filter',{value:'hooks'});assert.equal(h.ui.events.data.rows.length,0);
 await h.evidence({schema_version:'3.0.0',project_id:bravo.project_id,cursor:0,high_watermark:0,as_of_ns:'1',mode:'current',sources:{github:null,desktop:null}});
 assert.match(h.ui.kpis.data.find(row=>row.id==='builds').note,/Evidence unavailable/);session.destroy();
});
test('namespace streams accept only their exact identity and dispose late notifications',async()=>{
 const h=harness({managed:true,stream:true}),alpha=registry.namespaces[0],session=h.mount(namespaceContext(alpha));
 answer(h,0,alpha);await settle();const source=h.sources[0];
 h.notify({namespace:'bravo'},source);assert.equal(source.closed,true);assert.equal(h.calls.length,3);
 session.destroy();h.notify({namespace:'alpha'},source);assert.equal(h.calls.length,3);
});
