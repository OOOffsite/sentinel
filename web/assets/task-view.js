import {renderFleet} from './fleet-view.js';
/* Independent, bounded task evidence; observation replay does not move this cursor. */
const STATES=new Set(['waiting','available','partial','unavailable','unsupported','stale']);
const text=(doc,tag,value)=>{const node=doc.createElement(tag);node.textContent=value;return node;};
export function taskView(value,identity=null){
 if(!value||value.schema_version!=='sentinel.task-evidence-snapshot/1'||!STATES.has(value.state)||!Number.isSafeInteger(value.revision)||value.revision<0||typeof value.project_id!=='string'||typeof value.namespace!=='string')throw Error('Invalid task evidence');
 if(identity&&(value.project_id!==identity.project_id||value.namespace!==identity.id))throw Error('Task scope mismatch');
 const payload=value.payload;
 if(payload!==null){
  if(!payload||!Array.isArray(payload.tasks)||payload.tasks.length>256||!Array.isArray(payload.reasons)||payload.reasons.length>32)throw Error('Invalid task rows');
  if(payload.project_id!==value.project_id||payload.namespace!==value.namespace)throw Error('Invalid task scope');
  for(const row of payload.tasks)for(const key of ['id','root_id','handed_off_from','owner_address','state','proof_status'])if(row[key]!==null&&(typeof row[key]!=='string'||row[key].length>256))throw Error('Invalid task detail');
 }
 return value;
}
export function taskReader({route='/api/v4/tasks',identity=null,fetchImpl=fetch,onChange,intervalMs=10000,validate=taskView}){
 let stopped=false,busy=false,request=null,generation=0,at=null;
 async function read(){
  if(stopped||busy)return;
  busy=true;const mine=generation,controller=new AbortController();request=controller;
  const timeout=setTimeout(()=>controller.abort(),5000);
  try{
   const response=await fetchImpl(route+(at===null?'':'?at='+at),{signal:controller.signal,cache:'no-store',credentials:'same-origin'});
   if(response.status===404){if(!stopped&&mine===generation)onChange({state:'absent'});return;}
   if(!response.ok)throw Error('Task read unavailable');
   const raw=await response.text();if(raw.length>768*1024)throw Error('Task response too large');
   const value=validate(JSON.parse(raw),identity);
   if(!stopped&&mine===generation)onChange({state:'loaded',value,replay:at!==null});
  }catch{if(!stopped&&mine===generation)onChange({state:'failed'});}
  finally{clearTimeout(timeout);if(request===controller){request=null;busy=false;}}
 }
 const timer=setInterval(()=>{if(at===null)read();},intervalMs);read();
 return {read,seek(revision){if(revision!==null&&(!Number.isSafeInteger(revision)||revision<0))throw Error('Invalid task revision');generation++;at=revision;request?.abort();request=null;busy=false;onChange({state:'loading'});read();},destroy(){stopped=true;generation++;request?.abort();clearInterval(timer);}};
}
export function mountTasks({root,route='/api/v4/tasks',identity=null,fetchImpl=fetch}){
 const doc=root.ownerDocument;
 const panel=doc.createElement('section');panel.className='task-evidence';panel.setAttribute('aria-label','Project work evidence');
 panel.append(text(doc,'h2','Project work'));
 const status=text(doc,'p','Loading task evidence…');status.setAttribute('role','status');panel.append(status);
 const controls=doc.createElement('form'),label=text(doc,'label','Task revision '),input=doc.createElement('input');
 input.type='number';input.min='0';input.step='1';input.setAttribute('aria-label','Independent task revision');label.append(input);
 const replay=text(doc,'button','Read revision');replay.type='submit';const live=text(doc,'button','Follow current');live.type='button';controls.append(label,replay,live);panel.append(controls);
 const content=doc.createElement('div');content.className='task-table';panel.append(content);root.append(panel);
 const onChange=frame=>{
  content.replaceChildren();
  if(frame.state!=='loaded'){
   status.textContent=frame.state==='absent'?'Task evidence is not configured.':frame.state==='failed'?'Task evidence unavailable. No current task state is inferred.':'Loading task evidence…';
   controls.hidden=frame.state==='absent';return;
  }
  controls.hidden=false;const {value}=frame,p=value.payload;
  status.textContent=`${value.namespace} · ${value.state} · Task revision ${value.revision}${frame.replay?' · Historical task sample':''}. Queue state is separate from verified proof.`;
  if(!p)return;
  content.append(text(doc,'p',`Coverage: ${p.state??'unknown'} · ${p.reasons.join(', ')||'No additional coverage claim'}`));
  const table=doc.createElement('table'),head=doc.createElement('thead'),heading=doc.createElement('tr');
  for(const title of ['Task','Root','Handed off from','Owner','Queue state','Proof']){const cell=text(doc,'th',title);cell.scope='col';heading.append(cell);}
  head.append(heading);table.append(head);const body=doc.createElement('tbody');
  for(const row of p.tasks){const tr=doc.createElement('tr');for(const key of ['id','root_id','handed_off_from','owner_address','state','proof_status'])tr.append(text(doc,'td',typeof row[key]==='string'?row[key]:'Unknown'));body.append(tr);}
  table.append(body);content.append(table);
  for(const domain of ['events','tenures','transitions']){const item=p[domain];if(item)content.append(text(doc,'p',`${domain} (${domain==='transitions'?'task-root scope':'rig scope'}): ${item.state??'unknown'} · ${item.rows?.length??0} retained rows. History completeness remains source qualified.`));}
 };
 const reader=taskReader({route,identity,fetchImpl,onChange});
 controls.addEventListener('submit',event=>{event.preventDefault();if(input.value!==''&&input.checkValidity())reader.seek(Number(input.value));});
 live.addEventListener('click',()=>reader.seek(null));
 return {destroy(){reader.destroy();panel.remove();}};
}
export function recoveryView(value,identity=null){
 if(!value||value.schema_version!=='sentinel.recovery-snapshot/1'||!['waiting','available','partial','stale','unknown','unavailable'].includes(value.state)||!Number.isSafeInteger(value.revision)||value.revision<0)throw Error('Invalid recovery projection');
 if(identity&&(value.project_id!==identity.project_id||value.namespace!==identity.id))throw Error('Recovery scope mismatch');
 if(value.payload!==null&&(!Array.isArray(value.payload?.services)||value.payload.services.length>64||value.payload.project_id!==value.project_id))throw Error('Invalid recovery services');
 return value;
}
export function mountRecovery({root,route='/api/v4/recovery',identity=null,fetchImpl=fetch}){
 const doc=root.ownerDocument,panel=doc.createElement('section');panel.className='task-evidence';panel.setAttribute('aria-label','Recovery receipts');
 panel.append(text(doc,'h2','Recovery receipts'));
 const status=text(doc,'p','Loading recovery evidence…');status.setAttribute('role','status');panel.append(status);
 const form=doc.createElement('form'),label=text(doc,'label','Recovery revision '),input=doc.createElement('input');input.type='number';input.min='0';input.step='1';input.setAttribute('aria-label','Independent recovery revision');label.append(input);
 const seek=text(doc,'button','Read revision'),live=text(doc,'button','Follow current');seek.type='submit';live.type='button';form.append(label,seek,live);panel.append(form);
 const rows=doc.createElement('div');panel.append(rows);root.append(panel);
 const reader=taskReader({route,identity,fetchImpl,validate:recoveryView,onChange(frame){
  rows.replaceChildren();form.hidden=frame.state==='absent';
  if(frame.state!=='loaded'){status.textContent=frame.state==='absent'?'Recovery evidence is not configured.':frame.state==='failed'?'Recovery evidence unavailable. No service state is inferred.':'Loading recovery evidence…';return;}
  const v=frame.value;status.textContent=`${v.namespace} · ${v.state} · Recovery revision ${v.revision} · ${v.continuity??'No continuity sample'}${frame.replay?' · Historical recovery sample; freshness at receipt':''}`;
  rows.append(text(doc,'p','Manager receipts do not establish current process, listener, health, progress or task success. Service controls remain with UNH.'));
  for(const service of v.payload?.services??[]){const r=service.receipt;rows.append(text(doc,'p',`${service.service_id}: ${r?`${r.phase} · ${r.outcome} · ${r.freshness} · ${r.reconciliation}`:'No receipt'}`));}
 }});
 form.addEventListener('submit',event=>{event.preventDefault();if(input.value!==''&&input.checkValidity())reader.seek(Number(input.value));});live.addEventListener('click',()=>reader.seek(null));
 return {destroy(){reader.destroy();panel.remove();}};
}
export function fleetView(value,identity=null){
 if(!value||value.schema_version!=='sentinel.fleet-snapshot/1'||!Number.isSafeInteger(value.revision)||value.revision<0||!STATES.has(value.state)||typeof value.replay!=='boolean')throw Error('Invalid fleet evidence');
 if(identity&&(value.project_id!==identity.project_id||value.namespace!==identity.id))throw Error('Fleet scope mismatch');
 return value;
}
export function mountFleet({root,route='/api/v4/fleet',identity=null,fetchImpl=fetch}){
 const doc=root.ownerDocument,panel=doc.createElement('section');panel.className='task-evidence';panel.setAttribute('aria-label','Fleet topology and resources');
 panel.append(text(doc,'h2','Fleet topology and resources'));
 const status=text(doc,'p','Loading fleet evidence…');status.setAttribute('role','status');panel.append(status);
 const form=doc.createElement('form'),label=text(doc,'label','Fleet revision '),input=doc.createElement('input');input.type='number';input.min='0';input.step='1';input.setAttribute('aria-label','Independent fleet revision');label.append(input);
 const seek=text(doc,'button','Read revision'),live=text(doc,'button','Follow current');seek.type='submit';live.type='button';form.append(label,seek,live);panel.append(form);
 const rows=doc.createElement('div');panel.append(rows);root.append(panel);
 const reader=taskReader({route,identity,fetchImpl,validate:fleetView,onChange(frame){
  rows.replaceChildren();form.hidden=frame.state==='absent';
  if(frame.state!=='loaded'){status.textContent=frame.state==='absent'?'Fleet evidence is not configured.':frame.state==='failed'?'Fleet evidence unavailable. No topology or activity is inferred.':'Loading fleet evidence…';return;}
  status.textContent=`${frame.value.namespace} · ${frame.value.state} · Fleet revision ${frame.value.revision}`;
  renderFleet(rows,frame.value);
 }});
 form.addEventListener('submit',event=>{event.preventDefault();if(input.value!==''&&input.checkValidity())reader.seek(Number(input.value));});live.addEventListener('click',()=>reader.seek(null));
 return {destroy(){reader.destroy();panel.remove();}};
}
if(typeof document!=='undefined'){
 const root=document.querySelector('#task-root[data-single]');
 if(root){mountTasks({root});mountRecovery({root});mountFleet({root});}
}
