import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../web/assets/unh-overlay.js',import.meta.url),'utf8').replace('export function','function');
function harness(marker=null){
 const scripts=[],timers=new Map(),classes=new Set(),document={documentElement:{dataset:{},classList:{toggle(name,on){if(on)classes.add(name);else classes.delete(name);}}},head:{append(s){scripts.push(s);}},createElement(tag){assert.equal(tag,'script');return{dataset:{},remove(){this.removed=true;}};},querySelector(){return marker;}};
 const context=vm.createContext({document,window:{},Promise,setTimeout(fn,delay){assert.equal(delay,6000);timers.set(1,fn);return 1;},clearTimeout(id){timers.delete(id);}});vm.runInContext(source,context);
 return{scripts,timers,classes,document,window:context.window,mount:id=>context.mountUnhOverlay(id)};
}
test('default entry has no UNH request, space or global API requirement',()=>{
 const h=harness();assert.equal(h.scripts.length,0);assert.equal(h.classes.size,0);assert.equal(h.timers.size,0);
});
test('configured project mounts exact shared loopback script and API once',async()=>{
 const h=harness(),first=h.mount('different-project');assert.equal(h.mount('different-project'),first);assert.equal(h.scripts.length,1);
 const script=h.scripts[0];assert.equal(script.src,'http://127.0.0.1:4788/overlay.js');assert.equal(script.dataset.project,'different-project');assert.equal(script.dataset.baseUrl,'http://127.0.0.1:4788');assert.equal(script.referrerPolicy,'no-referrer');assert.equal(script.async,true);
 const mounted=[];h.window.UHarness={version:1,mount:o=>mounted.push(o)};script.onload();script.onload();assert.equal(await first,true);assert.equal(mounted.length,1);assert.equal(mounted[0].projectId,'different-project');assert.equal(mounted[0].baseUrl,'http://127.0.0.1:4788');assert.ok(h.classes.has('sentinel-unh-mounted'));assert.equal(h.document.documentElement.dataset.unhOverlay,'available');assert.equal(h.timers.size,0);
});
test('unavailable shared service resolves separately and reserves no footer space',async()=>{
 const h=harness(),p=h.mount('atlas');h.scripts[0].onerror();assert.equal(await p,false);assert.equal(h.document.documentElement.dataset.unhOverlay,'unavailable');assert.equal(h.classes.size,0);assert.equal(h.timers.size,0);
});
test('slow service deadline cleans up a late shared auto-mount',async()=>{
 const h=harness(),p=h.mount('atlas');h.timers.get(1)();assert.equal(await p,false);assert.equal(h.scripts[0].removed,true);let destroyed=0;h.window.UHarness={version:1,destroy(){destroyed++;}};h.scripts[0].onload();assert.equal(destroyed,1);assert.equal(h.classes.size,0);
});
test('unsupported API or mount failure keeps standalone view intact',async()=>{
 for(const bad of [{version:2},{version:1,mount(){throw Error('fixture failure');}}]){
  const h=harness(),p=h.mount('atlas');let destroyed=0;h.window.UHarness={...bad,destroy(){destroyed++;}};h.scripts[0].onload();assert.equal(await p,false);assert.equal(destroyed,1);assert.equal(h.classes.size,0);
 }
});
test('project declaration never falls back to an unscoped or hardcoded project',async()=>{
 for(const id of ['',null,undefined,'../atlas','<script>','A','a'.repeat(64)]){const h=harness();assert.equal(await h.mount(id),false);assert.equal(h.scripts.length,0);}
 const h=harness({dataset:{project:'configured-project'}});assert.equal(h.scripts[0].dataset.project,'configured-project');
});

test('compatible pre-existing shared API is reused without another script or cleanup ownership',async()=>{
 const h=harness();let mounts=0,destroys=0;const existing={version:1,mount(options){mounts++;assert.equal(options.projectId,'atlas');},destroy(){destroys++;}};h.window.UHarness=existing;
 assert.equal(await h.mount('atlas'),true);assert.equal(h.scripts.length,0);assert.equal(h.timers.size,0);assert.equal(mounts,1);assert.equal(destroys,0);assert.equal(h.window.UHarness,existing);
});
test('unsupported or failing pre-existing APIs are preserved without a script or destroy',async()=>{
 for(const api of [{version:2},{version:1,mount(){throw Error('existing failure');}}]){
  const h=harness();let destroyed=0;h.window.UHarness={...api,destroy(){destroyed++;}};const prior=h.window.UHarness;
  assert.equal(await h.mount('atlas'),false);assert.equal(h.scripts.length,0);assert.equal(h.timers.size,0);assert.equal(destroyed,0);assert.equal(h.window.UHarness,prior);
 }
});
