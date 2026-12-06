import assert from 'node:assert/strict';
import test from 'node:test';
import {nativeLink as nativeLinkAt, renderFleet as renderFleetAt} from '../web/assets/fleet-view.js';
const NOW = 1700000001000;
const nativeLink = (snapshot, kind, id = null, nowMs = NOW) => nativeLinkAt(snapshot, kind, id, nowMs);
const renderFleet = (element, snapshot, options = {nowMs: NOW}) => renderFleetAt(element, snapshot, options);

// A DOM boundary fixture, not a browser-rendering or live-source claim. Any use
// of innerHTML fails so text safety is exercised by the actual module.
class Element {
  constructor(document, tag) {
    this.ownerDocument = document; this.tagName = tag.toUpperCase();
    this.nodeType = 1; this.children = []; this.attributes = new Map();
    this.style = {}; this.className = ''; this.value = ''; this.listeners = new Map();
  }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = [...children]; this.value = ''; }
  setAttribute(name, value) { this.attributes.set(name, String(value)); }
  getAttribute(name) { return this.attributes.get(name) ?? null; }
  removeAttribute(name) { this.attributes.delete(name); }
  addEventListener(type, listener) { this.listeners.set(type, listener); }
  click() { const event = {defaultPrevented:false,preventDefault() { this.defaultPrevented=true; }}; this.listeners.get('click')?.(event); return event; }
  set textContent(value) { this.value = String(value); this.children = []; }
  get textContent() { return this.value + this.children.map(child => child.textContent).join(' '); }
  set innerHTML(_) { throw new Error('Dynamic HTML is forbidden'); }
}
function mount() {
  const document = {createElement(tag) { return new Element(document, tag); }};
  return document.createElement('main');
}
function elements(element, tag) {
  return [...(element.tagName === tag.toUpperCase() ? [element] : []), ...element.children.flatMap(child => elements(child, tag))];
}
const node = (fields = {}) => ({id:'seat-id',type:'rigNode',parent_id:'pod-id',logical_id:'team.lead',pod_id:'pod-native',pod_namespace:'team',
  role:'lead',runtime:'codex',model:'model-a',effort:'high',resolved_spec_name:'planner',profile:'default',status:'running',
  startup_status:'ready',restore_outcome:'n-a',oriented:'verified',context_used_percentage:25,context_fresh:true,context_availability:'available',
  context_total_input_tokens:300,context_total_output_tokens:20,context_source_ns:null,needs_attention:false,...fields});
function fixture() {
  return {schema_version:'sentinel.fleet-snapshot/1',project_id:'alpha',namespace:'alpha',scope_revision:'a'.repeat(64),revision:8,
    received_ns:'1700000001000000000',admission:'current',state:'available',replay:false,ttl_seconds:60,payload:{schema_version:'sentinel.fleet-evidence/1',
      project_id:'alpha',namespace:'alpha',instance_id:'instance-a',rig_id:'rig-a',rig_name:'Alpha rig',native_origin:'https://openrig.example',
      scope_revision:'a'.repeat(64),source_version:'0.7.21',source_boot:'boot-a',observed_ns:'1700000000000000000',state:'available',reasons:[],
      graph:{state:'available',reason:'sample',edge_semantics:'declared_topology',nodes:[node(),node({id:'pod-id',type:'podGroup',parent_id:null,logical_id:'team'}),node({id:'member-id',logical_id:'team.member'})],
        edges:[{id:'edge-a',source:'seat-id',target:'member-id',kind:'delegates_to'}]},
      skills:{state:'available',reason:null,missing_ids:[],rows:[{id:'skill-a',name:'Planning',source:'workspace',file_count:2}]},
      plugins:{state:'available',reason:null,missing_ids:[],rows:[{id:'plugin-a',name:'Library',version:'1.0.0',source:'vendored',runtimes:['claude','codex'],skill_count:2,manifest_mtime_ns:'1690000000000000000'}]}}};
}

test('native links use only exact current rig and graph identities', () => {
  const snapshot = fixture();
  assert.equal(nativeLink(snapshot,'rig','rig-a'),'https://openrig.example/topology/rig/rig-a');
  assert.equal(nativeLink(snapshot,'pod','pod-id'),'https://openrig.example/topology/pod/rig-a/team');
  assert.equal(nativeLink(snapshot,'seat','seat-id'),'https://openrig.example/topology/seat/rig-a/team.lead');
  assert.equal(nativeLink(snapshot,'specs'),'https://openrig.example/specs');
  for (const [kind,id] of [['rig','rig-other'],['pod','seat-id'],['seat','pod-id'],['seat','missing'],['terminal','seat-id'],['specs','injected']]) {
    assert.equal(nativeLink(snapshot,kind,id),null);
  }
  snapshot.payload.rig_id = 'rig:a';
  snapshot.payload.graph.nodes[0].logical_id = 'team:lead';
  assert.equal(nativeLink(snapshot,'seat','seat-id'),'https://openrig.example/topology/seat/rig%3Aa/team%3Alead');
});

test('stale, unqualified, mismatched and unavailable evidence has no native links', () => {
  const changes = [
    s => {s.state='stale';}, s => {s.state='waiting';}, s => {s.admission='clock_regression';},
    s => {s.payload.state='unavailable';}, s => {s.payload.graph.state='unsupported';},
    s => {s.payload.source_version='0.7.22';}, s => {s.payload.source_boot=null;},
    s => {s.payload.namespace='beta';}, s => {s.payload.project_id='beta';},
    s => {s.payload.scope_revision='b'.repeat(64);}, s => {s.payload=null;},
    s => {s.payload.native_origin=null;}, s => {s.schema_version='unknown';}
  ];
  for (const change of changes) {
    const snapshot=fixture(); change(snapshot);
    for (const [kind,id] of [['rig','rig-a'],['pod','pod-id'],['seat','seat-id'],['specs',null]]) assert.equal(nativeLink(snapshot,kind,id),null);
  }
});

test('receipt-time replay cannot make an available historical graph navigable', () => {
  const snapshot = fixture(); snapshot.replay = true;
  for (const [kind,id] of [['rig','rig-a'],['pod','pod-id'],['seat','seat-id'],['specs',null]]) assert.equal(nativeLink(snapshot,kind,id),null);
  const element = mount(); renderFleet(element,snapshot);
  assert.equal(elements(element,'a').length,0);
  assert.match(element.textContent,/Historical replay is qualified at receipt time/);
  delete snapshot.replay;
  assert.equal(nativeLink(snapshot,'rig','rig-a'),null,'missing replay qualification');
});

test('a retained anchor rechecks current time when clicked after its TTL', () => {
  const snapshot = fixture(), element = mount(), original = Date.now;
  try {
    Date.now = () => NOW;
    renderFleet(element,snapshot);
    const seat = elements(element,'a').find(anchor=>anchor.getAttribute('href').endsWith('/team.lead'));
    assert.equal(seat.click().defaultPrevented,false);
    Date.now = () => 1700000060001;
    assert.equal(seat.click().defaultPrevented,true);
    assert.equal(seat.getAttribute('href'),null);
    assert.equal(seat.getAttribute('aria-disabled'),'true');
  } finally { Date.now = original; }
});

test('native handoff freshness uses wall-clock age and rejects future samples', () => {
  const snapshot = fixture(), sampledMs = 1700000000000;
  assert.equal(nativeLink(snapshot,'seat','seat-id',sampledMs),'https://openrig.example/topology/seat/rig-a/team.lead');
  assert.ok(nativeLink(snapshot,'seat','seat-id',sampledMs+60000),'inclusive TTL boundary');
  assert.equal(nativeLink(snapshot,'seat','seat-id',sampledMs+60001),null);
  assert.equal(nativeLink(snapshot,'seat','seat-id',sampledMs-1),null,'future sample');
  const element = mount(); renderFleet(element,snapshot,{nowMs:sampledMs+60001});
  assert.equal(elements(element,'a').length,0,'available stored state cannot override present expiry');
  for (const ttl of [undefined,null,true,4,601,5.5]) {
    snapshot.ttl_seconds = ttl;
    assert.equal(nativeLink(snapshot,'rig','rig-a'),null);
  }
  snapshot.ttl_seconds = 60;
  for (const now of [NaN,Infinity,-1,1.5]) assert.equal(nativeLink(snapshot,'rig','rig-a',now),null);
  snapshot.payload.observed_ns = '18446744073709551616';
  assert.equal(nativeLink(snapshot,'rig','rig-a'),null);
});

test('configured origins cannot introduce credentials, paths, queries or remote cleartext', () => {
  const snapshot=fixture();
  for (const bad of ['javascript:alert(1)','https://user:secret@openrig.example','https://openrig.example/','https://openrig.example/path',
    'https://openrig.example?command=run','https://openrig.example#terminal','http://192.168.1.5:3000','//evil.example','https://openrig.example\n','https://openrig.example\\evil']) {
    snapshot.payload.native_origin=bad;
    assert.equal(nativeLink(snapshot,'rig','rig-a'),null,bad);
  }
  for (const good of ['http://127.0.0.1:4788','http://localhost:3000','http://[::1]:3000','https://openrig.example:8443']) {
    snapshot.payload.native_origin=good;
    assert.equal(nativeLink(snapshot,'rig','rig-a'),good+'/topology/rig/rig-a');
  }
});

test('invalid, ambiguous or unverified entity identifiers cannot create links', () => {
  for (const bad of ['..','.','../seat','x/seat','%2Fseat','x?command=run','<script>']) {
    const snapshot=fixture(); snapshot.payload.graph.nodes[0].logical_id=bad;
    assert.equal(nativeLink(snapshot,'seat','seat-id'),null,bad);
  }
  const snapshot=fixture(); snapshot.payload.graph.nodes.push(node());
  assert.equal(nativeLink(snapshot,'seat','seat-id'),null,'duplicate ID');
  snapshot.payload.graph.nodes.at(-1).id='different-id';
  assert.equal(nativeLink(snapshot,'seat','seat-id'),null,'ambiguous logical identity');
});

test('renderer shows parent-before-seat hierarchy and accessible named tables', () => {
  const element=mount(); renderFleet(element,fixture());
  const tables=elements(element,'table');
  assert.equal(tables.length,4);
  for (const table of tables) {
    assert.equal(elements(table,'caption').length,1);
    assert.ok(elements(table,'th').some(th=>th.getAttribute('scope')==='col'));
  }
  const hierarchyRows=elements(elements(tables[0],'tbody')[0],'tr');
  assert.match(hierarchyRows[0].textContent,/Pod/);
  assert.match(hierarchyRows[1].textContent,/Seat.*parent pod-id/);
  const anchors=elements(element,'a');
  assert.equal(anchors.length,5);
  assert.ok(anchors.every(anchor=>anchor.getAttribute('target')==='_blank' && anchor.getAttribute('rel')==='noopener noreferrer'));
  assert.ok(anchors.every(anchor=>anchor.getAttribute('aria-label').includes('opens in a new tab')));
  assert.match(element.textContent,/2023-11-14T22:13:20.000Z/);
  assert.match(element.textContent,/Sample time \(UTC\).*Receipt time \(UTC\)/);
});

test('renderer keeps markup literal and drops private and unapproved extra fields', () => {
  const snapshot=fixture(), attack='<img src=x onerror=alert(1)>';
  snapshot.payload.graph.nodes[0].model=attack;
  snapshot.payload.skills.rows[0].name=attack;
  snapshot.payload.graph.nodes[0].binding='/private/SECRET';
  snapshot.payload.graph.nodes[0].currentQitems=[{bodyExcerpt:'SECRET_BODY'}];
  snapshot.payload.plugins.rows[0].absolutePath='/private/SECRET_PLUGIN';
  snapshot.payload.plugins.rows[0].description='SECRET_DESCRIPTION';
  const element=mount(); renderFleet(element,snapshot);
  assert.ok(element.textContent.includes(attack));
  assert.equal(elements(element,'img').length,0);
  assert.doesNotMatch(element.textContent,/SECRET/);
  assert.ok(elements(element,'a').every(anchor=>!anchor.getAttribute('href').includes('alert')));
});

test('fresh context and resource timestamps retain their limited meanings', () => {
  const snapshot=fixture(); const element=mount(); renderFleet(element,snapshot);
  assert.match(element.textContent,/Fresh flag: yes · source age unknown/);
  assert.match(element.textContent,/Context source time and age are unknown/);
  assert.match(element.textContent,/do not establish message traffic or accepted custody/);
  assert.match(element.textContent,/does not establish seat installation, application or use/);
  assert.match(element.textContent,/not evidence of plugin loading or use/);
  assert.match(element.textContent,/does not execute an action/);
});

test('stale retained data is labelled and rerender removes prior links', () => {
  const snapshot=fixture(), element=mount(); renderFleet(element,snapshot);
  assert.equal(elements(element,'a').length,5);
  snapshot.state='stale'; renderFleet(element,snapshot);
  assert.equal(elements(element,'a').length,0);
  assert.match(element.textContent,/Retained evidence is not current/);
  renderFleet(element,{schema_version:'sentinel.fleet-snapshot/1',state:'waiting',payload:null});
  assert.match(element.textContent,/Waiting for fleet evidence/);
  assert.equal(elements(element,'table').length,0);
  assert.doesNotMatch(element.textContent,/Alpha rig/);
});

test('renderer bounds corrupt cycles and never shows foreign graph edge targets', () => {
  const snapshot=fixture(); snapshot.payload.graph.nodes[1].parent_id='seat-id';
  snapshot.payload.graph.edges.push({id:'foreign',source:'seat-id',target:'FOREIGN_SECRET',kind:'message'});
  const element=mount(); renderFleet(element,snapshot);
  assert.equal(elements(elements(element,'table')[0],'tbody')[0].children.length,3);
  assert.doesNotMatch(element.textContent,/FOREIGN_SECRET/);
  assert.match(element.textContent,/1 retained edges/);
});

test('unavailable catalogs do not display an available status or imply complete coverage', () => {
  const snapshot=fixture();
  snapshot.payload.skills={state:'unavailable',reason:'source_unavailable',rows:[],missing_ids:['skill-a']};
  snapshot.payload.plugins={state:'unsupported',reason:'source_version',rows:[],missing_ids:['plugin-a']};
  const element=mount(); renderFleet(element,snapshot);
  const resources=elements(element,'section').at(-1);
  assert.match(resources.textContent,/Approved resources unavailable/);
  assert.match(resources.textContent,/Missing approved skills: skill-a/);
  assert.match(resources.textContent,/Missing approved plugins: plugin-a/);
});
