/** Local form/validator checks. Browser uses a task-owned static server only. */
import assert from 'node:assert/strict';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createServer} from 'node:http';
import test, {after} from 'node:test';
import {schema,freshExample,validateManifest,safeRelative,safeRepositoryURL} from '../site/assets/project-generator/model.js';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const out=path.join(root,'build/project-generator');await mkdir(out,{recursive:true});
const evidence={unit:[],browser:[],requests:[]};
function check(name,run){test(name,()=>{run();evidence.unit.push(name);});}
function invalid(name,mutate,match){check(name,()=>{const value=freshExample();mutate(value);const result=validateManifest(value);assert.equal(result.valid,false);assert(result.errors.some(error=>error.path.includes(match)),JSON.stringify(result));});}
check('canonical fictional example passes without mutation',()=>{const value=freshExample();const before=JSON.stringify(value);assert(validateManifest(value).valid);assert.equal(JSON.stringify(value),before);});
invalid('unknown root property refused',v=>{v.unknown=true;},'unknown');
invalid('unknown nested policy property refused',v=>{v.policy.extra=true;},'extra');
invalid('integer type is never coerced',v=>{v.policy.max_seats='2';},'max_seats');
invalid('fractional integer rejected',v=>{v.sentinel.poll_ms=10.5;},'poll_ms');
invalid('constant policy cannot enable execution',v=>{v.policy.live_execution_allowed=true;},'live_execution_allowed');
invalid('duplicate pilot seats rejected',v=>{v.teams[0].pilot_seats.push('builder');},'pilot_seats');
invalid('nested maximum respected',v=>{v.sentinel.default_port=65536;},'default_port');
invalid('unsupported enum rejected',v=>{v.sentinel.start='all';},'start');
invalid('oneOf branch rejects mixed fields',v=>{v.source_repositories=[{id:'code',kind:'git',url:'https://example.invalid/code.git',path:'snapshot'}];},'source_repositories');
invalid('nested team field required',v=>{delete v.teams[0].lead;},'lead');
invalid('team ID is not reserved',v=>{v.teams[0].id='unmapped';},'/teams/0/id');
invalid('team IDs unique',v=>{v.teams.push(structuredClone(v.teams[0]));},'/teams/1/id');
invalid('lead is in pilots',v=>{v.teams[0].lead='missing';},'lead');
invalid('pilot capacity matches policy',v=>{v.policy.initial_seats=1;},'initial_seats');
invalid('initial capacity bounded by maximum',v=>{v.policy.max_seats=1;},'max_seats');
invalid('prototype key refused',v=>{Object.defineProperty(v,'__proto__',{enumerable:true,value:{polluted:true}});},'__proto__');
invalid('inherited object refused',v=>{Object.setPrototypeOf(v.policy,{unsafe:true});},'policy');
check('accessor refused without executing it',()=>{let called=false;const v=freshExample();Object.defineProperty(v,'title',{enumerable:true,get(){called=true;return 'oops';}});assert(!validateManifest(v).valid);assert(!called);});
check('2020-12 unicode length counts code points',()=>{const v=freshExample();v.title='🚀'.repeat(160);assert(validateManifest(v).valid);v.title+='x';assert(!validateManifest(v).valid);});
for(const value of ['/etc/passwd','../private','a/../b','a\\b','C:/private','a//b','./a','context/\u202eprivate','context/\x00data']) check(`unsafe relative path ${JSON.stringify(value)}`,()=>assert(!safeRelative(value)));
for(const value of ['https://user:token@example.invalid/repo','https://example.invalid/repo?token=x','https://example.invalid/repo#secret','http://example.invalid/repo','https://example.invalid/\u202erepo'])check(`unsafe source URL ${JSON.stringify(value)}`,()=>assert(!safeRepositoryURL(value)));
check('HTTPS and snapshots both validate',()=>{const v=freshExample();v.source_repositories=[{id:'source',kind:'git',url:'https://example.invalid/source.git'},{id:'snapshot',kind:'snapshot',path:'snapshots/source'}];assert(validateManifest(v).valid);});

const browserModule=process.env.SENTINEL_PLAYWRIGHT || process.env.PLAYWRIGHT_MODULE;
test('project generator edits and exports locally with keyboard and narrow layouts',
  {skip: !browserModule || process.argv.includes('--unit')}, async()=>{
const {chromium}=await import(pathToFileURL(browserModule));
const site=path.join(root,'_site');
const server=createServer(async(req,res)=>{
 try {
  const name=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
  const target=path.resolve(site,'.'+name);
  if(!target.startsWith(site+path.sep))throw Error('invalid path');
  const body=await readFile(target);
  res.writeHead(200,{'Content-Type':({'.html':'text/html','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png'})[path.extname(target)]||'text/plain'});res.end(body);
 }catch{res.writeHead(404);res.end('Not found');}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const origin=`http://127.0.0.1:${server.address().port}`;
let browser;
try {
 const chrome=process.env.SENTINEL_CHROME || process.env.CHROME_PATH;
 browser=await chromium.launch({headless:true,...(chrome?{executablePath:chrome}:{})});
 const context=await browser.newContext({viewport:{width:1385,height:935},acceptDownloads:true});
 const page=await context.newPage();const errors=[];page.on('pageerror',error=>errors.push(String(error)));
 await context.route('**/*',route=>{const request=route.request();evidence.requests.push({url:request.url(),method:request.method()});if(!request.url().startsWith(origin+'/'))throw Error('Unexpected external request: '+request.url());return route.continue();});
 await page.addInitScript(()=>{
   window.__networkAttempts=[];window.__writes=[];window.__copied=null;
   for(const name of ['fetch','WebSocket','EventSource','XMLHttpRequest'])window[name]=function(){window.__networkAttempts.push(name);throw Error('No runtime requests permitted');};
   navigator.sendBeacon=()=>{window.__networkAttempts.push('beacon');return false;};
   Storage.prototype.setItem=function(){window.__writes.push('storage');};
   Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>{window.__copied=value;}}});
 });
 await page.goto(origin+'/docs/guides/project-setup.html');
 const host=page.locator('[data-project-generator]');await host.getByRole('button',{name:'Copy JSON',exact:true}).waitFor();
 await page.waitForLoadState('networkidle');const initialRequests=evidence.requests.length;
 const field=path=>host.locator(`[data-path="${path}"]`);
 const open=async name=>{const section=host.locator('details').filter({has:page.locator('summary',{hasText:name})}).first();if(!await section.evaluate(el=>el.open))await section.locator('summary').click();};
 assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isEnabled());
 await host.evaluate(el=>scrollTo(0,scrollY+el.getBoundingClientRect().top-150));
 await page.screenshot({path:path.join(out,'generator-initial-wide.png')});
 // Every canonical top-level field is represented (objects by all leaf fields).
 function leaves(rule,value,parts=[]){if(rule.oneOf){const choice=rule.oneOf.find(s=>s.properties.kind.const===value.kind);return leaves(choice,value,parts);}if(rule.type==='object')return Object.entries(rule.properties).flatMap(([k,v])=>leaves(v,value[k],[...parts,k]));if(rule.type==='array')return [parts,...value.flatMap((v,i)=>leaves(rule.items,v,[...parts,i]))];return [parts];}
 for(const parts of leaves(schema,freshExample()))assert.equal(await field('/'+parts.join('/')).count(),1,parts.join('/'));
 evidence.browser.push('schema-derived controls cover every seeded field and array');
 await field('/project_id').fill('INVALID PROJECT');assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isDisabled());assert(await host.getByRole('button',{name:'Download JSON',exact:true}).isDisabled());
 await host.getByRole('button',{name:'Review validation',exact:true}).click();assert.equal(await page.evaluate(()=>document.activeElement.id),'pg-errors');
 await host.locator('.pg-error-link').filter({hasText:'/project_id:'}).click();assert.equal(await page.evaluate(()=>document.activeElement.dataset.path),'/project_id');
 await field('/project_id').fill('orbit-docs');await field('/title').fill('Sensitive fictional local edit');
 await field('/teams/0/pilot_seats/1').fill('builder');assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isDisabled());await field('/teams/0/pilot_seats/1').fill('reviewer');
 await host.getByRole('button',{name:'Add teams item',exact:true}).click();assert.equal(await page.evaluate(()=>document.activeElement.dataset.path),'/teams/1/id');await host.getByRole('button',{name:'Remove teams item 2',exact:true}).click();
 await open('Preparation policy');await field('/policy/initial_seats').fill('3');assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isDisabled());await field('/policy/initial_seats').fill('2');
 await open('Project files');await field('/roster').fill('../private.json');assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isDisabled());await field('/roster').fill('fleet.json');
 await open('Source declarations');await host.getByRole('button',{name:'Add source repositories item',exact:true}).click();await field('/source_repositories/0/id').fill('source');await field('/source_repositories/0/url').fill('https://user:secret@example.invalid/repo');assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isDisabled());
 await field('/source_repositories/0/kind').selectOption('1');assert.equal(await field('/source_repositories/0/url').count(),0);await field('/source_repositories/0/path').fill('snapshots/source');assert(await host.getByRole('button',{name:'Copy JSON',exact:true}).isEnabled());
 evidence.browser.push('nested array uniqueness, policy capacity, unsafe path, credential URL and oneOf branch switching checked');
 await host.getByRole('button',{name:'Copy JSON',exact:true}).click();const copied=await page.evaluate(()=>window.__copied);assert.equal(JSON.parse(copied).project_id,'orbit-docs');assert(validateManifest(JSON.parse(copied)).valid);assert.match(await host.locator('.pg-action-status').textContent(),/Copied/);
 const downloadPromise=page.waitForEvent('download');await host.getByRole('button',{name:'Download JSON',exact:true}).click();const download=await downloadPromise;assert.equal(download.suggestedFilename(),'project.json');assert.equal(await readFile(await download.path(),'utf8'),copied);
 await page.evaluate(()=>{navigator.clipboard.writeText=async()=>{throw Error('Denied');};});await host.getByRole('button',{name:'Copy JSON',exact:true}).click();assert.equal(await page.evaluate(()=>document.activeElement.id),'pg-json');assert.match(await host.locator('.pg-action-status').textContent(),/unavailable/);
 evidence.browser.push('copy adapter, rejected clipboard fallback, real download bytes and filename verified');
 await host.screenshot({path:path.join(out,'generator-wide.png')});
 await page.setViewportSize({width:390,height:844});
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'390px document must not overflow');
 await open('Sentinel settings');await field('/sentinel/default_port').focus();await page.keyboard.press('ControlOrMeta+A');await page.keyboard.type('9000');await page.keyboard.press('Tab');assert.notEqual(await page.evaluate(()=>document.activeElement.dataset.path),'/sentinel/default_port');
 await host.screenshot({path:path.join(out,'generator-narrow.png')});
 await host.evaluate(el=>scrollTo(0,scrollY+el.getBoundingClientRect().top-150));
 await page.screenshot({path:path.join(out,'generator-initial-narrow.png')});
 evidence.browser.push('390px reflow, labeled numeric keyboard editing and Tab navigation checked');
 assert.deepEqual(await page.evaluate(()=>window.__networkAttempts),[]);assert.deepEqual(await page.evaluate(()=>window.__writes),[]);assert.equal(evidence.requests.length,initialRequests,'form edits/export must not request data');
 assert.deepEqual(errors,[]);evidence.browser.push('no network attempts, storage writes, external requests or page errors during editing/export');
 await page.reload();await host.getByRole('button',{name:'Copy JSON',exact:true}).waitFor();assert.equal(await field('/project_id').inputValue(),'orbit');evidence.browser.push('reload starts with canonical example; edits are not persisted');
 await context.close();
}finally{if(browser)await browser.close();await new Promise(resolve=>server.close(resolve));}
});
after(async()=>{
 await writeFile(path.join(out, browserModule?'checks.json':'unit.json'),JSON.stringify(evidence,null,2)+'\n');
 console.log(`${evidence.unit.length} generator unit cases passed; browser ${browserModule?'opted in':'skipped (set SENTINEL_PLAYWRIGHT after building _site)'}`);
});
