// Independent review tests for the v3 evidence adapter. Synthetic fixtures only.
// Reuses the live adapter harness and the evidence fixtures from test_live_adapter.mjs.
import {readFileSync} from 'node:fs';
import test from 'node:test';
import assert from 'node:assert/strict';

const url=new URL('./test_live_adapter.mjs',import.meta.url).href;
const text=readFileSync(new URL(url),'utf8');
const fixtures=text.slice(text.indexOf('const SHA='),text.indexOf('\n',text.indexOf('async function withEvidence')));
const source=text.split('\ntest(')[0].replaceAll('import.meta.url',JSON.stringify(url))+'\n'+fixtures+
 '\nexport {harness,initialized,settle,github,job,sample,envelope,builds};';
const {initialized,github,sample,envelope,builds}=await import('data:text/javascript,'+encodeURIComponent(source));

async function marked(){
 const h=await initialized({stream:true});h.notify();
 h.emit('time-control',{action:'mark'});assert.equal(h.ui.comparison.data.marks.length,1);
 return h;
}
for(const [name,fields] of [['an extra key',{extra:1}],['a v3 key on a v2 stream',{evidence_revision:1}],['an empty epoch',{epoch:''}]]){
 test('a notice with '+name+' is rejected and keeps marks',async()=>{
  const h=await marked(),stream=h.sources.at(-1);
  h.notify({epoch:'changed',...fields});
  assert.equal(stream.closed,true,'malformed notice must fail the stream');
  assert.equal(h.ui.comparison.data.marks.length,1,'marks must survive');
 });
}

const tone=async payload=>{const h=await initialized();await h.evidence(envelope(sample(payload)));return builds(h).tone;};
test('control: consistent successful evidence is green',async()=>assert.equal(await tone(github()),'ok'));
const contradictions={
 'a run that is not the bound run':p=>({...p,run:{...p.run,id:'999999'}}),
 'a missing required job listed in coverage':p=>({...p,coverage:{...p.coverage,missing:['test']}}),
 'truncated coverage':p=>({...p,coverage:{...p.coverage,truncated:true}}),
 'a failed selected job':p=>({...p,jobs:[p.jobs[0],{...p.jobs[1],conclusion:'failure'}]}),
};
for(const [name,change] of Object.entries(contradictions)){
 test('success is not green with '+name,async()=>assert.notEqual(await tone(change(github())),'ok'));
}

test('replay never sends the observation cursor to the evidence route',async()=>{
 const h=await initialized();await h.evidence(envelope(sample(github())));
 h.emit('comparison-control',{action:'seek',value:50});await h.evidenceTick();await h.evidence(envelope(sample(github())));
 assert.deepEqual([...new Set(h.evidenceCalls.map(c=>c.url))],['/api/v3/evidence']);
 assert.match(builds(h).note,/not replay/);
});

