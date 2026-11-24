
import {components} from './sentinel-elements.js';
const ui=components(),palette=['#47c5f4','#ab91ff','#49e7ad','#ff9b77','#ffc47b','#7f9fe8'],UNMAPPED='__unmapped__';
const tones={working:1,idle:.48,'needs-input':.85,unknown:.32,unobserved:.1},glyphs={working:'▪',idle:'·','needs-input':'!',unknown:'?',unobserved:'○'};
const motionPreference=matchMedia('(prefers-reduced-motion: reduce)');
let status=null,roster=[],snapshot=null,available=true,follow=true,visibility='all',motion=!motionPreference.matches,items=[],teams=[],itemMap=new Map(),visible=new Set(),selected='',teamFilter='all',query='',activityFilter='all',runtimeFilter='all',eventFilter='all',selectedEvent=null,marks=[],comparison=[],generation=0,controller=null,loading=false,seekTimer=null;
const titleCase=value=>String(value).replace(/(^|[-_ ])([a-z])/g,(_,gap,ch)=>(gap?' ':'')+ch.toUpperCase());
const timeMs=value=>{try{return value&&value!=='0'?Number(BigInt(value)/1000000n):null;}catch{return null;}};
const timeLabel=value=>{const ms=timeMs(value);return ms===null?'—':new Date(ms).toISOString().slice(11,19);};
const dateLabel=value=>{const ms=timeMs(value);return ms===null?'No timestamp':new Date(ms).toISOString().replace('T',' ').replace('Z',' UTC');};
function ageLabel(value,asOf){const ms=timeMs(value),now=timeMs(asOf);if(ms===null||now===null)return 'Unavailable';const seconds=Math.floor((now-ms)/1000);return seconds<0?'Clock ahead':seconds<60?seconds+'s ago':seconds<3600?Math.floor(seconds/60)+'m ago':Math.floor(seconds/3600)+'h ago';}
function rebuildItems(){
 const observations=new Map((snapshot?.seats||[]).filter(s=>s.seat).map(s=>[s.seat,s]));
 teams=[...new Set(roster.map(r=>r.team))].map((id,index)=>({id,name:titleCase(id),color:palette[index%palette.length]}));
 items=roster.map(r=>({id:'seat:'+r.seat,name:r.seat,team:r.team,runtime:r.runtime,observation:observations.get(r.seat)||null,declared:true}));
 for(const observation of snapshot?.seats||[])if(!observation.seat||!items.some(i=>i.name===observation.seat))items.push({id:'node:'+observation.node_id,name:observation.node_id,team:UNMAPPED,runtime:observation.runtime,observation,declared:false});
 if(items.some(i=>!i.declared))teams.push({id:UNMAPPED,name:'Unmapped',color:'#9baebc'});
 itemMap=new Map(items.map(i=>[i.id,i]));if(!itemMap.has(selected))selected=items[0]?.id||'';
}
const state=item=>item.observation?.activity||'unobserved';
function scoped(){return items.filter(i=>(teamFilter==='all'||i.team===teamFilter)&&(runtimeFilter==='all'||i.runtime===runtimeFilter)&&(activityFilter==='all'||state(i)===activityFilter)&&(visibility==='all'||i.observation)&&(!query||[i.name,i.team,i.runtime,i.observation?.node_id].join(' ').toLowerCase().includes(query)));}
function counts(list){const observations=list.map(i=>i.observation).filter(Boolean),byState=Object.fromEntries(Object.keys(tones).map(st=>[st,list.filter(i=>state(i)===st).length]));return {observations,...byState};}
function render(){
 rebuildItems();const scope=scoped(),c=counts(scope),all=snapshot?.seats||[],hasRecords=(snapshot?.high_watermark||0)>0;
 visible=new Set(scope.map(i=>i.id));
 if(status)document.title='Sentinel / '+status.title;
 ui.shell.data={title:status?status.title+' / '+status.project_id.toUpperCase()+' OPERATIONS':'OPENRIG / OPERATIONS',clock:timeLabel(snapshot?.as_of_ns),clockLabel:follow?'Snapshot clock · UTC':'Replay as of receipt · UTC',source:!available?(snapshot?'UNAVAILABLE · LAST VIEW':'UNAVAILABLE'):!snapshot?'CONNECTING':!hasRecords?'WAITING · OBSERVED':follow?'OBSERVED · FOLLOW':'OBSERVED · REPLAY',version:status?'V'+status.version:'—',available,viewSummary:roster.length+' declared seats · '+all.length+' observed identities',status:!available?'Monitor unavailable. Retained view; current activity is unverified.':!snapshot?'Connecting to the local Sentinel observation API.':!hasRecords?'Declared topology ready. Waiting for real telemetry; no activity is inferred.':'Metadata observations only. Unknown is not idle; no task or build verdict is inferred.',namespace:status?.namespace||'SENTINEL / TELEMETRY',notice:!available?'The monitor could not be reached. This is the last received view, not a current activity claim.':snapshot&&!hasRecords?'Awaiting observations. Hollow nodes are declared seats, not running sessions.':'',controls:{live:{active:follow},pause:{active:!follow},motion:{label:'Motion: '+(motion?'on':'off'),active:motion},export:{disabled:!snapshot}}};
 ui.kpis.data=[
 {id:'seats',label:'Visible fleet',value:snapshot?scope.length:'—',note:c.observations.length+' observed · '+c.unobserved+' unobserved'},
 {id:'messages',label:'Messages / 60s',value:'—',note:'Directed transport evidence unavailable'},
 {id:'tasks',label:'Accepted missions',value:'—',note:'Mission outcomes unavailable'},
 {id:'builds',label:'Build pass rate',value:'—',note:'Build outcomes unavailable'},
 {id:'incidents',label:'Open incidents',value:'—',note:'Incident evidence unavailable'},
 {id:'cursor',label:'Journal cursor',value:snapshot?snapshot.cursor.toLocaleString():'—',note:snapshot?'Receipt order · history unknown':'No journal snapshot'}];
 ui.pods.data={selected:teamFilter,groups:teams.map(t=>{const group=items.filter(i=>i.team===t.id),seen=group.filter(i=>i.observation).length;return {...t,unmapped:t.id===UNMAPPED,count:seen+'/'+group.length,note:[...new Set(group.map(i=>i.runtime).filter(Boolean))].map(r=>r==='claude-code'?'Claude Code':r==='codex'?'Codex':r).join(' + ')+' · '+seen+' observed',seats:group.map(i=>({id:i.name,state:state(i),observed:!!i.observation,opacity:visible.has(i.id)?(i.observation?tones[state(i)]:.68):.08}))};})};
 ui.scope.data={states:[{label:'All activity',value:'all'},...Object.keys(tones).map(value=>({label:value,value}))],runtimes:[{label:'All harnesses',value:'all'},...[...new Set(items.map(i=>i.runtime).filter(Boolean))].map(value=>({label:value==='claude-code'?'Claude Code':titleCase(value),value}))],placeholder:'Seat / team / observed ID',note:scope.length+' matching identities · '+(items.length-scope.length)+' hidden'};
 ui.mesh.data={origin:'observed',label:'OBSERVED MESH / DECLARED ROSTER',summary:scope.length+' visible / '+roster.length+' declared seats · '+c.observations.length+' observed',teams,roster:items.map(i=>({id:i.id,team:i.team,label:i.declared?i.name.split('.').slice(1).join('.'):i.name.slice(0,15),lead:i.declared&&i.name.endsWith('.lead')})),agents:new Map(items.map(i=>[i.id,{state:state(i),observed:!!i.observation,needsInput:i.observation?.needs_input==='yes'}])),visible,selected,tones,glyphs,linksAvailable:false,links:[],messages:[],time:0,motion,incidents:new Set(),centerTitle:(status?.project_id||'SENTINEL').toUpperCase(),centerSubtitle:'ROSTER / OBSERVATIONS'};
 const item=itemMap.get(selected),o=item?.observation;
 ui.inspector.data={groups:teams.map(t=>({label:t.name,options:items.filter(i=>i.team===t.id).map(i=>({label:i.name+(i.observation?'':' · unobserved'),value:i.id}))})),selected,tag:item?state(item).toUpperCase():'NONE',title:item?.name,subtitle:item?(item.declared?item.team:'unmapped')+' / '+(item.runtime||'runtime unknown'):'',fields:item?[{label:'Identity',value:item.declared?'Declared roster seat':'Unmapped observation'},{label:'Activity',value:o?.activity||'Unobserved'},{label:'Presence',value:o?.presence||'Unknown'},{label:'Needs input',value:o?.needs_input||'Unknown'},{label:'Newest sample age',value:o?ageLabel(o.sample_ns,snapshot?.as_of_ns):'No sample',title:o?dateLabel(o.sample_ns):'No source sample'},{label:'Observed ID',value:o?.node_id||'—'}]:[],note:!o?'This seat is declared, but no received observation is mapped to it. It is not reported as idle or running.':!item.declared?'No operator-approved roster binding is available. The identity remains neutral.':'Sampled metadata only. Activity does not establish a coding, testing, review, or task outcome.'};
 const entries=(snapshot?.recent||[]).filter(row=>{if(eventFilter==='coverage'&&!/gap|coverage|failure/.test(row.name))return false;if(eventFilter==='queue'&&!/queue|qitem/.test(row.name))return false;if(eventFilter==='seat'&&!/seat/.test(row.name))return false;const i=items.find(i=>i.observation?.node_id===row.data?.node_id);return !i||visible.has(i.id);});
 ui.events.data={filters:[{label:'All observations',value:'all'},{label:'Coverage',value:'coverage'},{label:'Queue metadata',value:'queue'},{label:'Seat metadata',value:'seat'}],filter:eventFilter,rows:entries.map(row=>({id:row.seq,time:timeLabel(row.observed_ns)+' #'+row.seq,type:row.name.replace('openrig.','').toUpperCase(),description:[row.data?.label,row.data?.departure_state,row.data?.continuity].filter(Boolean).join(' · ')||'Recorded metadata'})),selected:selectedEvent?.seq,emptyTitle:snapshot?.recent?.length?'No logs match this filter.':'No retained log observations.',emptyNote:all.length?'Seat samples may be available without new log events.':'The declared roster remains visible while Sentinel waits for real telemetry.',note:entries.length+' retained logs in this view · receipt order'};
 ui.incidents.data={available:false,rows:[],note:'The exporter does not supply incident lifecycle evidence. Needs-input is a separate observed signal.'};
 ui.timeline.data={position:'#'+(snapshot?.cursor||0)+' / '+(snapshot?.high_watermark||0),max:snapshot?.high_watermark||0,step:1,value:snapshot?.cursor||0,disabled:!hasRecords,previousDisabled:!snapshot||snapshot.cursor<=0,nextDisabled:!snapshot||snapshot.cursor>=snapshot.high_watermark,markDisabled:!snapshot,label:'Journal receipt cursor',previousLabel:'−1 record',nextLabel:'+1 record',ticks:['#0','Receipt order','#'+(snapshot?.high_watermark||0)],eventNote:'History completeness: '+(snapshot?.history_completeness||'unknown'),seed:follow?'FOLLOWING LIVE':'PAUSED / REPLAY',note:'Replay uses the retained journal and the same freshness rules. Missing history stays unknown.'};
 ui.traffic.data={available:false,note:'Sender and recipient evidence is absent from the exporter contract. No dispatch streaks or traffic totals are inferred.'};
 ui.activity.data={total:scope.length,rows:Object.keys(tones).map(st=>({label:st,value:c[st],color:st==='needs-input'?'#ffc47b':st==='unobserved'?'#51677b':'#64e9e0'})),note:'Unknown ≠ idle. Unobserved seats have no mapped sample; stale or non-running samples remain unknown.'};
 ui.comparison.data={marks:marks.map(m=>({label:'#'+m.cursor+' · '+timeLabel(m.asOf),value:m.cursor})),lines:comparison};
 ui.matrix.data={available:false,teams,values:[],note:'No observed sender → recipient pairs. Pod positions show roster grouping only.'};
 ui.missions.data={available:false,note:'The observation API supplies no mission acceptance or build result evidence. OpenRig remains authoritative.'};
 const runningKnown=all.some(s=>s.presence!=='unknown'),inputKnown=all.some(s=>s.needs_input!=='unknown');
 ui.coverage.data={fields:[{label:'Observed identities',value:snapshot?all.length:'—'},{label:'Running projection',value:runningKnown?all.filter(s=>s.presence==='running').length:'—'},{label:'Needs input',value:inputKnown?all.filter(s=>s.needs_input==='yes').length:'—'},{label:'Configured bindings',value:status?.bindings??'—'},{label:'Bound observations',value:snapshot?all.filter(s=>s.seat).length:'—'},{label:'Last receipt · UTC',value:timeLabel(status?.last_received_ns)},{label:'Freshness TTL',value:snapshot?snapshot.ttl_seconds+'s':'—'}],note:'Running and needs-input totals show known observations only. An em dash means no known state, not zero.',unmapped:items.filter(i=>!i.declared).map(i=>({id:i.id,label:i.name}))};
}
async function getJSON(path,signal){const response=await fetch(path,{signal,cache:'no-store'});if(!response.ok)throw Error('HTTP '+response.status);return response.json();}
function clearSelectedEvent(){
 selectedEvent=null;
 const detail=ui.events.querySelector('details');detail.hidden=true;detail.open=false;
 for(const selector of ['summary','pre'])detail.querySelector(selector).textContent='';
}
function reconcileSelectedEvent(nextSnapshot){
 if(!selectedEvent)return;
 const current=(nextSnapshot.recent||[]).find(row=>row.seq===selectedEvent.seq&&row.seq<=nextSnapshot.cursor);
 if(!current){clearSelectedEvent();return;}
 selectedEvent=current;
 const detail=ui.events.querySelector('details'),wasOpen=detail.open;
 ui.events.inspect(current,'Observation #'+current.seq);detail.open=wasOpen;
}
async function pull(at=null){
 const mine=++generation;controller?.abort();
 const requestController=new AbortController();controller=requestController;loading=true;
 let timeoutId,timedOut=false;
 const deadline=new Promise((_,reject)=>{timeoutId=setTimeout(()=>{
  timedOut=true;requestController.abort();reject(new Error('Observation request timed out'));
 },8000);});
 try{
  const requests=Promise.all([getJSON('/api/v1/status',requestController.signal),getJSON('/api/v1/roster',requestController.signal),getJSON('/api/v1/snapshot'+(at===null?'':'?at='+encodeURIComponent(at)),requestController.signal)]);
  // Race also bounds a stalled response body or fetch that does not settle on abort.
  const [nextStatus,nextRoster,nextSnapshot]=await Promise.race([requests,deadline]);
  if(mine!==generation)return;
  if(status&&(status.namespace!==nextStatus.namespace||nextSnapshot.high_watermark<(snapshot?.high_watermark||0))){marks=[];comparison=[];clearSelectedEvent();}
  reconcileSelectedEvent(nextSnapshot);
  status=nextStatus;roster=nextRoster;snapshot=nextSnapshot;available=true;render();
 }catch(error){if(mine!==generation||error.name==='AbortError'&&!timedOut)return;available=false;render();}
 finally{
  // Each invocation owns its deadline; an older completion cannot clear a newer one.
  clearTimeout(timeoutId);if(mine===generation)loading=false;
 }
}
function seek(cursor){follow=false;clearTimeout(seekTimer);pull(Math.max(0,Math.min(snapshot?.high_watermark||0,Number(cursor)||0)));}
function compare(){if(marks.length<2)return;const [a,b]=marks.slice(-2);comparison=['#'+a.cursor+' → #'+b.cursor,'Observed: '+a.observed+' → '+b.observed,'Working: '+a.working+' → '+b.working,'Idle: '+a.idle+' → '+b.idle,'Unknown: '+a.unknown+' → '+b.unknown,'Entire observed fleet at each marked cursor.'];render();}
function exportSnapshot(){if(!snapshot)return;const data={exported_at:new Date().toISOString(),provenance:'Sentinel observed metadata; no simulation data',status,roster,snapshot},url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),link=document.createElement('a');link.href=url;link.download='sentinel-'+(status?.project_id||'project')+'-'+snapshot.cursor+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
ui.legend.data={states:Object.keys(tones).map(id=>({id,glyph:glyphs[id]})),note:'Hollow = declared, unobserved. Hexagon = declared lead. Ring = observed needs-input. No communication links are inferred.'};
ui.shell.addEventListener('sentinel-control',({detail:d})=>{if(d.action==='live'){clearTimeout(seekTimer);follow=true;pull();}if(d.action==='pause'){follow=false;generation++;controller?.abort();loading=false;if(snapshot)pull(snapshot.cursor);}if(d.action==='visibility')visibility=d.value;if(d.action==='motion')motion=!motion;if(d.action==='export')exportSnapshot();render();});
ui.shell.addEventListener('scope-change',({detail:d})=>{if(d.field==='search')query=d.value.toLowerCase().trim();if(d.field==='state')activityFilter=d.value;if(d.field==='runtime')runtimeFilter=d.value;render();});
ui.shell.addEventListener('team-select',({detail:d})=>{teamFilter=teamFilter===d.id?'all':d.id;render();});
ui.shell.addEventListener('seat-select',({detail:d})=>{if(itemMap.has(d.id))selected=d.id;render();});
ui.shell.addEventListener('event-filter',({detail:d})=>{eventFilter=d.value;render();});
ui.shell.addEventListener('event-select',({detail:d})=>{selectedEvent=(snapshot?.recent||[]).find(row=>row.seq===Number(d.id)&&row.seq<=snapshot.cursor);if(selectedEvent)ui.events.inspect(selectedEvent,'Observation #'+selectedEvent.seq);else clearSelectedEvent();render();});
ui.shell.addEventListener('time-control',({detail:d})=>{if(d.action==='mark'){if(snapshot){const c=counts(items);marks.push({cursor:snapshot.cursor,asOf:snapshot.as_of_ns,observed:c.observations.length,working:c.working,idle:c.idle,unknown:c.unknown});marks=marks.slice(-12);render();}return;}follow=false;if(d.action==='seek'){clearTimeout(seekTimer);seekTimer=setTimeout(()=>seek(d.value),100);}else seek((snapshot?.cursor||0)+(d.action==='previous'?-1:1));});
ui.shell.addEventListener('comparison-control',({detail:d})=>{if(d.action==='compare')compare();else seek(d.value);});
motionPreference.addEventListener('change',event=>{motion=!event.matches;render();});
render();pull();setInterval(()=>{if(follow&&!loading)pull();},2000);
