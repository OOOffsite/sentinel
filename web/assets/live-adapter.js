
import {components} from './sentinel-elements.js';
// One adapter owns one immutable API context. Shared views dispose the previous
// session before mounting another, so neither late reads nor replay cross scope.
export function mountLiveAdapter({ui=components(),route=path=>path,identity=null,streamEnabled=true,hooksEnabled=false,pollMs=2000}={}) {
const palette=['#47c5f4','#ab91ff','#49e7ad','#ff9b77','#ffc47b','#7f9fe8'],UNMAPPED='__unmapped__';
let disposed=false;
const listeners=[],requests=new Set(),intervals=[];
const listen=(target,type,fn)=>{target.addEventListener?.(type,fn);listeners.push(()=>target.removeEventListener?.(type,fn));};
const requestController=()=>{const request=new AbortController();requests.add(request);return request;};
const tones={working:1,idle:.48,'needs-input':.85,unknown:.32,unobserved:.1},glyphs={working:'▪',idle:'·','needs-input':'!',unknown:'?',unobserved:'○'};
const motionPreference=matchMedia('(prefers-reduced-motion: reduce)');
let status=null,roster=[],snapshot=null,native=null,nativeSupported=true,available=true,follow=true,visibility='all',motion=!motionPreference.matches,items=[],teams=[],itemMap=new Map(),visible=new Set(),selected='',teamFilter='all',query='',activityFilter='all',runtimeFilter='all',eventFilter='all',selectedEvent=null,marks=[],comparison=[],generation=0,controller=null,loading=false,seekTimer=null,v2Absent=false,retryAt,failureDetail='';
let stream=null,streamLive=false,lastSignal=0,lastNotice=null,lastRead=-Infinity,dirty=false,throttleTimer=null,reconnectAt=0,failures=0,unloaded=false;
let evidence=null,evidenceState='loading',evidenceReason='',evidenceBusy=false,evidenceDirty=false,streamPath='',v3Failed=false,evidenceGeneration=0,evidenceRevision=null;
const EVIDENCE_REFRESH_MS=10000,EVIDENCE_TIMEOUT_MS=6000;
let intake=null,intakeState='loading',intakeReason='',intakeBusy=false;
let hooks=null,hooksState='loading',hooksBusy=false,hooksGeneration=0;
const INTAKE_REFRESH_MS=10000,INTAKE_TIMEOUT_MS=5000;
const titleCase=value=>String(value).replace(/(^|[-_ ])([a-z])/g,(_,gap,ch)=>(gap?' ':'')+ch.toUpperCase());
const timeMs=value=>{try{return value&&value!=='0'?Number(BigInt(value)/1000000n):null;}catch{return null;}};
const timeLabel=value=>{const ms=timeMs(value);return ms===null?'—':new Date(ms).toISOString().slice(11,19);};
const dateLabel=value=>{const ms=timeMs(value);return ms===null?'No timestamp':new Date(ms).toISOString().replace('T',' ').replace('Z',' UTC');};
function ageLabel(value,asOf){const ms=timeMs(value),now=timeMs(asOf);if(ms===null||now===null)return 'Unavailable';const seconds=Math.floor((now-ms)/1000);return seconds<0?'Clock ahead':seconds<60?seconds+'s ago':seconds<3600?Math.floor(seconds/60)+'m ago':Math.floor(seconds/3600)+'h ago';}

const usableDomain=domain=>domain&&['available','partial'].includes(domain.state);
function domainView(name){
 const domain=native?.payload?.[name]||null;
 const usable=!!usableDomain(domain);
 const state=!nativeSupported?'unsupported':!native?.payload?'waiting':domain?.state||'unavailable';
 const freshness=!available?'last view':native?.state==='stale'?'stale':null;
 const partial=domain?.truncated||state==='partial';
 return {domain,usable,rows:usable?(domain.rows||[]):[],state,reason:domain?.reason||(!nativeSupported?'native_api_unsupported':'no_native_sample'),tag:[freshness,partial?'partial':state].filter(Boolean).join(' · ').toUpperCase()};
}
const nativeReasons={
 native_api_unsupported:'Native API unsupported; v1 observations only.',
 source_unavailable:'OpenRig source could not be read.',
 source_invalid:'OpenRig response failed validation.',
 response_too_large:'OpenRig response exceeded the size limit.',
 unsupported_source_version:'OpenRig version is unsupported.',
 rig_scope_mismatch:'Rig identity/name mismatch.',
 source_boot_changed:'OpenRig boot changed during sampling.',
 mission_scope_unverified:'Mission-to-project binding unverified.',
 native_health_coverage:'Rig episodes only; coverage is source-global.',
 native_mission_index:'Authored status is not mission acceptance.',
 retained_outbox_window:'Retained receipts; history completeness unknown.'
};
function domainExplanation(view){
 if(view.reason==='no_native_sample')return follow?'No native sample received for '+(status?.project_id||'this project')+'.':'No native sample at this journal cursor.';
 return nativeReasons[view.reason]||'Native evidence '+view.state+'.';
}
function nativeEntries(projection=native){
 const result=new Map(),payload=projection?.payload;if(!payload)return result;
 const provenance={sample_id:projection.sample_id,state:projection.state,admission:projection.admission??null,received_ns:projection.received_ns,observed_ns:payload.observed_ns,source_version:payload.source_version,source_boot:payload.source_boot,config_digest:payload.config_digest};
 for(const kind of ['transport','health','missions']){
  const domain=payload[kind];if(!usableDomain(domain))continue;
  for(const row of domain.rows||[]){
   const key='native:'+kind+':'+row.id;
   result.set(key,{nativeKey:key,nativeKind:kind,label:'Native '+kind+' · '+row.id,record:{provenance,domain:kind,domain_state:domain.state,reason:domain.reason,...(kind==='health'?{scope:domain.scope,coverage_scope:domain.coverage_scope,source_evaluated_ns:domain.source_evaluated_ns,evaluated_ns:domain.evaluated_ns,coverage:domain.coverage,truncated:domain.truncated}:kind==='transport'?{truncated:domain.truncated}:{}),row}});
  }
 }
 const domains=Object.fromEntries(['transport','health','missions'].map(kind=>[kind,{state:payload[kind]?.state,reason:payload[kind]?.reason}]));
 result.set('native:sample',{nativeKey:'native:sample',nativeKind:'sample',label:'Native snapshot #'+projection.sample_id,record:{provenance,domains,health_scope:payload.health?.scope??null,health_coverage_scope:payload.health?.coverage_scope??null,health_source_evaluated_ns:payload.health?.source_evaluated_ns??null,health_evaluated_ns:payload.health?.evaluated_ns??null,health_coverage:payload.health?.coverage||[]}});
 return result;
}
function transportProjection(view){
 const rows=view.rows,anchor=timeMs(native?.payload?.observed_ns),bins=Array.from({length:12},()=>[0,0]);
 let recorded=0,delivered=0;
 for(const row of rows)for(const [column,key] of ['recorded_ns','delivery_ns'].entries()){
  const timestamp=timeMs(row[key]);if(timestamp===null)continue;
  if(column===0)recorded++;else delivered++;
  if(anchor!==null&&timestamp>=anchor-3600000&&timestamp<=anchor)bins[Math.min(11,Math.floor((timestamp-anchor+3600000)/300000))][column]++;
 }
 return {bins,recorded,delivered,anchor,retained:rows.length};
}
function nativeFeedRows(filter,entries){
 const kind={transport:'transport',health:'health',missions:'missions',provenance:'sample'}[filter];
 return [...entries.values()].filter(entry=>entry.nativeKind===kind).map(entry=>{
  const row=entry.record.row;
  if(kind==='sample')return {id:entry.nativeKey,time:timeLabel(entry.record.provenance.observed_ns),type:'NATIVE SNAPSHOT #'+entry.record.provenance.sample_id,description:'Source '+entry.record.provenance.source_version+' · '+entry.record.provenance.state+(entry.record.provenance.admission&&entry.record.provenance.admission!=='current'?' · '+entry.record.provenance.admission:'')};
  if(kind==='transport')return {id:entry.nativeKey,time:timeLabel(row.recorded_ns||row.delivery_ns),type:'TRANSPORT · '+row.state.toUpperCase(),description:'Retained native row · select for receipt metadata'};
  if(kind==='health')return {id:entry.nativeKey,time:timeLabel(row.last_ns),type:'HEALTH · '+row.severity.toUpperCase(),description:row.detector+' · '+row.status+' · '+row.freshness};
  return {id:entry.nativeKey,time:'snapshot',type:'MISSION INDEX · '+row.id,description:'Authored: '+(row.authored_status||'unknown')+' · readiness: '+(row.readiness||'unknown')+' · acceptance unavailable'};
 });
}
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
 if(disposed)return;
 rebuildItems();const scope=scoped(),c=counts(scope),all=snapshot?.seats||[],hasRecords=(snapshot?.high_watermark||0)>0,hasEvidence=hasRecords||!!native?.payload;
 const transport=domainView('transport'),receipts=transportProjection(transport),health=domainView('health'),missions=domainView('missions'),details=nativeEntries();
 const healthCoverage=health.domain?.coverage||[],assessed=!!health.domain?.evaluated_ns;
 const healthNote=health.rows.length?healthCoverage.length+' source-global coverage entries':assessed?'No returned rig episodes':'No assessed episodes · coverage limited';
 visible=new Set(scope.map(i=>i.id));
 if(status)document.title='Sentinel / '+status.title;
 ui.shell.data={title:status?status.title+' / '+status.project_id.toUpperCase()+' OPERATIONS':'OPENRIG / OPERATIONS',clock:timeLabel(snapshot?.as_of_ns),clockLabel:follow?'Snapshot clock · UTC':'Replay as of receipt · UTC',source:!available?(snapshot?'UNAVAILABLE · LAST VIEW':'UNAVAILABLE'):!snapshot?'CONNECTING':!hasEvidence?'WAITING · OBSERVED':follow?'OBSERVED · FOLLOW':'OBSERVED · REPLAY',version:status?'V'+status.version:'—',available,errorDetail:available?'':failureDetail,viewSummary:roster.length+' declared seats · '+all.length+' observed identities',status:!available?'Monitor unavailable. Retained view; current activity is unverified.':!snapshot?'Connecting to the local Sentinel observation API.':!hasEvidence?'Declared topology ready. Waiting for real telemetry; no activity is inferred.':'Metadata observations only. Unknown is not idle; no task or build verdict is inferred.',namespace:status?.namespace||'SENTINEL / TELEMETRY',notice:!available?(failureDetail===RENDER_FAILURE?'The latest observation could not be displayed.':'The monitor could not be reached.')+' This is the last received view, not a current activity claim.':snapshot&&!hasEvidence?'Awaiting observations. Hollow nodes are declared seats, not running sessions.':'',controls:{live:{active:follow},pause:{active:!follow},motion:{label:'Motion: '+(motion?'on':'off'),active:motion},export:{disabled:!snapshot}}};
 ui.kpis.data=[
 {id:'seats',label:'Visible fleet',value:snapshot?scope.length:'—',note:c.observations.length+' observed · '+c.unobserved+' unobserved'},
 {id:'messages',label:'Retained records',value:transport.usable?receipts.retained:'—',note:transport.usable?receipts.delivered+' delivery receipts · '+transport.tag:transport.tag+' · native transport'},
 {id:'tasks',label:'Indexed missions',value:missions.usable?missions.domain.indexed_count+'/'+missions.domain.declared_total:'—',note:missions.domain?.reason==='mission_scope_unverified'?'Project binding unverified':missions.tag+' · acceptance unavailable'},
 buildCard(),
 {id:'incidents',label:'Health episodes',value:health.rows.length||'—',note:health.rows.length?health.rows.filter(row=>row.status==='active').length+' active · '+health.tag:healthNote},
 {id:'cursor',label:'Journal cursor',value:snapshot?snapshot.cursor.toLocaleString():'—',note:snapshot?'Receipt order · history unknown':'No journal snapshot'}];
 ui.pods.data={selected:teamFilter,groups:teams.map(t=>{const group=items.filter(i=>i.team===t.id),seen=group.filter(i=>i.observation).length;return {...t,unmapped:t.id===UNMAPPED,count:seen+'/'+group.length,note:[...new Set(group.map(i=>i.runtime).filter(Boolean))].map(r=>r==='claude-code'?'Claude Code':r==='codex'?'Codex':r).join(' + ')+' · '+seen+' observed',seats:group.map(i=>({id:i.name,state:state(i),observed:!!i.observation,opacity:visible.has(i.id)?(i.observation?tones[state(i)]:.68):.08}))};})};
 ui.scope.data={states:[{label:'All activity',value:'all'},...Object.keys(tones).map(value=>({label:value,value}))],runtimes:[{label:'All harnesses',value:'all'},...[...new Set(items.map(i=>i.runtime).filter(Boolean))].map(value=>({label:value==='claude-code'?'Claude Code':titleCase(value),value}))],placeholder:'Seat / team / observed ID',note:scope.length+' matching identities · '+(items.length-scope.length)+' hidden'};
 ui.mesh.data={origin:'observed',label:'OBSERVED MESH / DECLARED ROSTER',summary:scope.length+' visible / '+roster.length+' declared seats · '+c.observations.length+' observed',teams,roster:items.map(i=>({id:i.id,team:i.team,label:i.declared?i.name.split('.').slice(1).join('.'):i.name.slice(0,15),lead:i.declared&&i.name.endsWith('.lead')})),agents:new Map(items.map(i=>[i.id,{state:state(i),observed:!!i.observation,needsInput:i.observation?.needs_input==='yes'}])),visible,selected,tones,glyphs,linksAvailable:false,links:[],messages:[],time:0,motion,incidents:new Set(),centerTitle:(status?.project_id||'SENTINEL').toUpperCase(),centerSubtitle:'ROSTER / OBSERVATIONS'};
 const item=itemMap.get(selected),o=item?.observation;
 ui.inspector.data={groups:teams.map(t=>({label:t.name,options:items.filter(i=>i.team===t.id).map(i=>({label:i.name+(i.observation?'':' · unobserved'),value:i.id}))})),selected,tag:item?state(item).toUpperCase():'NONE',title:item?.name,subtitle:item?(item.declared?item.team:'unmapped')+' / '+(item.runtime||'runtime unknown'):'',fields:item?[{label:'Identity',value:item.declared?'Declared roster seat':'Unmapped observation'},{label:'Activity',value:o?.activity||'Unobserved'},{label:'Presence',value:o?.presence||'Unknown'},{label:'Needs input',value:o?.needs_input||'Unknown'},{label:'Newest sample age',value:o?ageLabel(o.sample_ns,snapshot?.as_of_ns):'No sample',title:o?dateLabel(o.sample_ns):'No source sample'},{label:'Observed ID',value:o?.node_id||'—'}]:[],note:!o?'This seat is declared, but no received observation is mapped to it. It is not reported as idle or running.':!item.declared?'No operator-approved roster binding is available. The identity remains neutral.':'Sampled metadata only. Activity does not establish a coding, testing, review, or task outcome.'};
 const entries=(snapshot?.recent||[]).filter(row=>{if(eventFilter==='coverage'&&!/gap|coverage|failure/.test(row.name))return false;if(eventFilter==='queue'&&!/queue|qitem/.test(row.name))return false;if(eventFilter==='seat'&&!/seat/.test(row.name))return false;const i=items.find(i=>i.observation?.node_id===row.data?.node_id);return !i||visible.has(i.id);});
 const nativeFilter=['transport','health','missions','provenance'].includes(eventFilter),filteredDomain={transport,health,missions}[eventFilter]||{state:nativeSupported?'waiting':'unsupported',usable:false,reason:nativeSupported?'no_native_sample':'native_api_unsupported'};
 const nativeEmptyNote=domainExplanation(filteredDomain);
 ui.events.data={filters:[{label:'Observed logs',value:'all'},{label:'Coverage logs',value:'coverage'},{label:'Queue metadata',value:'queue'},{label:'Seat metadata',value:'seat'},{label:'Native transport',value:'transport'},{label:'Native health',value:'health'},{label:'Mission index',value:'missions'},{label:'Native provenance',value:'provenance'},...evidenceFilters()],filter:eventFilter,rows:nativeFilter?nativeFeedRows(eventFilter,details):entries.map(row=>({id:row.seq,time:timeLabel(row.observed_ns)+' #'+row.seq,type:row.name.replace('openrig.','').toUpperCase(),description:[row.data?.label,row.data?.departure_state,row.data?.continuity].filter(Boolean).join(' · ')||'Recorded metadata'})),selected:selectedEvent?.nativeKey||selectedEvent?.seq,emptyTitle:nativeFilter?filteredDomain?.usable?'No retained '+eventFilter+' rows.':'Native '+eventFilter+' '+(filteredDomain?.state||'waiting')+'.':snapshot?.recent?.length?'No logs match this filter.':'No retained log observations.',emptyNote:nativeFilter?nativeEmptyNote:all.length?'Seat samples may be available without new log events.':'The declared roster remains visible while Sentinel waits for real telemetry.',note:nativeFilter?((status?.project_id||'project')+' · '+(native?.payload?'Native sample #'+native.sample_id+' · '+native.state+' · retained metadata':'Native evidence '+(!nativeSupported?'unsupported':'waiting'))):entries.length+' retained logs in this view · receipt order'};
 if(Object.hasOwn(EVIDENCE_FILTERS,eventFilter))ui.events.data={...ui.events.data,rows:[...evidenceEntries().values()].filter(entry=>entry.name===eventFilter).map(entry=>entry.row),selected:selectedEvent?.evidenceKey,emptyTitle:'No '+EVIDENCE_FILTERS[eventFilter].toLowerCase()+' reported.',emptyNote:'Coverage unknown.',note:evidenceLabel()};
 if(hooksEnabled)ui.events.data={...ui.events.data,filters:[...ui.events.data.filters,{label:'Project hook receipts',value:'hooks'}]};
 if(eventFilter==='hooks'&&hooksEnabled)ui.events.data={...ui.events.data,rows:(hooks?.events||[]).map(row=>({id:'hook:'+row.sequence,time:timeLabel(row.captured_ns),type:'HOOK · '+row.hook_event,description:row.tool_category+' · invocation receipt; acceptance unverified'})),selected:selectedEvent?.hookKey,emptyTitle:hooksState==='absent'?'Project hooks not configured.':'No project hook receipts.',emptyNote:'Hook receipt does not establish agent liveness, OpenRig identity or task acceptance.',note:hookLabel()};
 ui.incidents.data={title:'04 / Rig health',tag:health.tag,available:health.usable,rows:health.rows.map(row=>({id:'native:health:'+row.id,time:timeLabel(row.last_ns),title:row.category+' / '+row.severity,description:row.detector+' · '+row.status+' · '+row.freshness,tone:row.severity==='critical'?'alert':row.severity==='warning'?'amber':'muted'})),emptyTitle:health.usable?(assessed?'No returned episodes':'No assessed episodes'):health.state==='waiting'?'Awaiting native health':'Health source '+health.state,emptyNote:'Source-global coverage; no fleet health verdict.',note:health.usable?healthNote:domainExplanation(health)};
 ui.timeline.data={position:'#'+(snapshot?.cursor||0)+' / '+(snapshot?.high_watermark||0),max:snapshot?.high_watermark||0,step:1,value:snapshot?.cursor||0,disabled:!hasRecords,previousDisabled:!snapshot||snapshot.cursor<=0,nextDisabled:!snapshot||snapshot.cursor>=snapshot.high_watermark,markDisabled:!snapshot,label:'Journal receipt cursor',previousLabel:'−1 record',nextLabel:'+1 record',ticks:['#0','Receipt order','#'+(snapshot?.high_watermark||0)],eventNote:'History completeness: '+(snapshot?.history_completeness||'unknown'),seed:follow?'FOLLOWING LIVE':'PAUSED / REPLAY',note:!follow?'Replay shows evidence anchored at this journal cursor; native evidence can be earlier than the sample seen live. Missing history stays unknown.':(streamLive?'Updates on change; ages can display up to 10s late, separate from source freshness. ':'')+'Replay uses the retained journal and the same freshness rules. Missing history stays unknown.'};
 ui.traffic.data={title:'05 / Retained transport',emptyTitle:transport.state==='waiting'?'Awaiting native transport':'Transport source '+transport.state,emptyLabel:'Retained native transport evidence unavailable',tag:transport.tag,available:transport.usable&&receipts.anchor!==null,bins:receipts.bins,startLabel:'−1h',endLabel:'sample',seriesLabels:['Recorded','Delivered'],ariaLabel:'Retained recorded and delivered receipts over one hour in five-minute bins; lower bounds, not traffic rates',summary:transport.usable?receipts.retained+' retained rows':'',note:transport.usable?'1h · 5m bins · lower bounds.':domainExplanation(transport)};
 ui.activity.data={total:scope.length,rows:Object.keys(tones).map(st=>({label:st,value:c[st],color:st==='needs-input'?'#ffc47b':st==='unobserved'?'#51677b':'#64e9e0'})),note:'Unknown ≠ idle. Unobserved = no mapped sample.'};
 ui.comparison.data={marks:marks.map(m=>({label:'#'+m.cursor+' · '+timeLabel(m.asOf),value:m.cursor})),lines:comparison};
 ui.matrix.data={available:false,teams,values:[],tag:'UNSUPPORTED',note:'Addresses ≠ verified seats.'};
 ui.missions.data={title:'09 / Mission coverage',tag:missions.tag,available:false,coverage:missions.domain?{declared:missions.domain.declared_total,indexed:missions.usable?missions.domain.indexed_count:null}:null,emptyTitle:missions.state==='waiting'?'Awaiting native missions':'Mission index '+missions.state,note:missions.usable?'Authored status ≠ acceptance.':domainExplanation(missions)};
 renderCoverage();
}
function renderCoverage(){
 if(disposed)return;
 const all=snapshot?.seats||[],runningKnown=all.some(s=>s.presence!=='unknown'),inputKnown=all.some(s=>s.needs_input!=='unknown');
 // The panel is short: lead with the one intake line that must be seen without scrolling.
 ui.coverage.data={fields:[intakeSummary(),{label:'Observed IDs',value:snapshot?all.length:'—'},{label:'Running',value:runningKnown?all.filter(s=>s.presence==='running').length:'—'},{label:'Needs input',value:inputKnown?all.filter(s=>s.needs_input==='yes').length:'—'},{label:'Bindings',value:status?.bindings??'—'},{label:'Bound IDs',value:snapshot?all.filter(s=>s.seat).length:'—'},{label:follow?'Receipt UTC':'Latest receipt UTC',value:timeLabel(status?.last_received_ns)},{label:'TTL',value:snapshot?snapshot.ttl_seconds+'s':'—'},...intakeFields()],note:'— = unknown, not zero. Intake: receiver-local counts from all local clients, including duplicates; not producer delivery.',unmapped:items.filter(i=>!i.declared).map(i=>({id:i.id,label:i.name}))};
}
// Intake diagnostics describe this receiver now. They never change observation availability.
// Mirrors the receiver's closed set (contracts/intake.schema.json): code → stage, status.
const INTAKE_OUTCOMES=new Map([
 ['records_received','commit 200'],['no_record','validate 200'],['request_forbidden','guard 403'],['unsupported_signal','route 404'],
 ['unsupported_media','headers 415'],['invalid_length','headers 413'],['malformed_json','parse 400'],
 ['instance_changed','commit 400'],['native_config_changed','commit 400'],['journal_unavailable','commit 503'],
 ...['invalid_envelope','unsupported_scope','unsupported_record','source_mismatch','batch_limit','native_payload_invalid','invalid_batch'].map(code=>[code,'validate 400'])]);
const validOutcome=row=>hasOnly(row,['code','stage','status','retryable','count','last_ns'])&&INTAKE_OUTCOMES.get(row.code)===row.stage+' '+row.status&&typeof row.status==='number'&&row.retryable===(row.status===503)&&Number.isSafeInteger(row.count)&&row.count>=1&&isStamp(row.last_ns);
// One code has exactly one tuple, so a repeated code would double count.
const validIntake=value=>hasOnly(value,['schema_version','epoch','since_ns','outcomes'])&&value.schema_version==='1.0.0'&&typeof value.epoch==='string'&&/^[A-Za-z0-9._:-]{1,256}$/.test(value.epoch)&&isStamp(value.since_ns)&&Array.isArray(value.outcomes)&&value.outcomes.length<=INTAKE_OUTCOMES.size&&value.outcomes.every(validOutcome)&&new Set(value.outcomes.map(row=>row.code)).size===value.outcomes.length;
function intakeTotal(rows){
 let total=0,bounded=false;
 for(const row of rows){total+=row.count;if(row.count===Number.MAX_SAFE_INTEGER||total>=Number.MAX_SAFE_INTEGER){bounded=true;total=Math.min(total,Number.MAX_SAFE_INTEGER);}}
 return (bounded?'≥':'')+total.toLocaleString();
}
function intakeSummary(){
 const rows=intake?.outcomes,suffix=intakeState!=='current'?' · stale':follow?'':' · now';
 return {label:'Intake rejected',value:rows?intakeTotal(rows.filter(row=>row.status!==200))+' of '+intakeTotal(rows)+suffix:'Unknown'};
}
function intakeFields(){
 const rows=intake?.outcomes,rejected=rows?.filter(row=>row.status!==200);
 // Receiver clocks may regress, so rejections are listed by type and none is called latest.
 const types=rejected?.map(row=>({label:row.code,value:row.stage+' · '+row.status+' · ×'+intakeTotal([row])}));
 const state=intakeState==='current'?(follow?'Current · since '+timeLabel(intake.since_ns):'Current, not replay'):intakeState==='absent'?'Not offered by this receiver':intakeState==='loading'?'Loading':(intake?'Stale · ':'Unavailable · ')+intakeReason;
 return [{label:'Intake now',value:state},{label:'Requests',value:rows?intakeTotal(rows):'—'},{label:'Rejected',value:rows?intakeTotal(rejected):'—'},{label:'Empty',value:rows?intakeTotal(rows.filter(row=>row.code==='no_record')):'—'},...(types?.length?types:[{label:'Rejection types',value:rows?'None counted':'—'}])];
}
async function readIntake(){
 if(intakeBusy||intakeState==='absent'||hidden())return;
 intakeBusy=true;
 const request=requestController();let timeoutId,timedOut=false;
 const deadline=new Promise((_,reject)=>{timeoutId=setTimeout(()=>{timedOut=true;request.abort();reject(new Error('timeout'));},INTAKE_TIMEOUT_MS);});
 try{intake=await Promise.race([getJSON('/api/v2/intake',request.signal,validIntake),deadline]);intakeState='current';}
 catch(error){
  if(!timedOut&&(error.status===404||error.status===405)){intake=null;intakeState='absent';}
  else{intakeState='failed';intakeReason=timedOut?'timed out.':describeFailure(error);}
 }
 finally{clearTimeout(timeoutId);requests.delete(request);intakeBusy=false;}
 try{renderCoverage();}catch{}
}
const isObject=value=>!!value&&typeof value==='object'&&!Array.isArray(value);
const isCount=value=>Number.isInteger(value)&&value>=0;
const isRows=(value,check=()=>true)=>Array.isArray(value)&&value.every(row=>isObject(row)&&check(row));
const validStatus=value=>isObject(value)&&['namespace','project_id','title'].every(key=>typeof value[key]==='string')&&(!identity||(value.namespace===identity.id&&value.project_id===identity.project_id));
const validRoster=value=>isRows(value,row=>typeof row.seat==='string'&&typeof row.team==='string');
const validObservation=value=>isObject(value)&&isCount(value.cursor)&&isCount(value.high_watermark)&&isRows(value.seats,row=>typeof row.node_id==='string')&&isRows(value.recent??[],row=>isCount(row.seq)&&typeof row.name==='string');
const validNative=value=>isObject(value)&&['transport','health','missions'].every(kind=>{const rows=value.payload?.[kind]?.rows;return rows===undefined||rows===null||isRows(rows);});
const validEvidence=value=>value?.schema_version==='2.0.0'&&validObservation(value.observation)&&validNative(value.native);
// Only fixed paths, status codes and these receiver reasons are ever displayed.
const SAFE_REASONS=new Set(['local requests only','journal unavailable','invalid query','not found','packaged UI unavailable']);
const RENDER_FAILURE='The view could not be rendered.';
const readError=(path,kind,extra)=>Object.assign(Error(kind),{path,kind,...extra});
function describeFailure(error){
 if(!error.path)return 'Observation read failed.';
 const cause=error.kind==='http'?'HTTP '+error.status+(error.reason?', '+error.reason:''):error.kind==='network'?'network error':'invalid response';
 return 'GET '+error.path+': '+cause+'.';
}
async function getJSON(path,signal,valid){
 const target=route(path),displayPath=(target||path).split('?')[0];
 if(target===null)throw readError(displayPath,'http',{status:404});
 let response,body;
 try{response=await fetch(target,{signal,cache:'no-store'});}
 catch(error){if(error.name==='AbortError')throw error;throw readError(displayPath,'network');}
 if(!response.ok){
  let reason;
  try{const failure=await response.json();if(SAFE_REASONS.has(failure?.error))reason=failure.error;}catch{}
  throw readError(displayPath,'http',{status:response.status,reason});
 }
 try{body=await response.json();}
 catch(error){if(error.name==='AbortError')throw error;throw readError(displayPath,'invalid_response');}
 if(!valid(body))throw readError(displayPath,'invalid_response');
 return body;
}
async function getEvidenceSnapshot(at,signal){
 const suffix=at===null?'':'?at='+encodeURIComponent(at);
 if(!v2Absent){
  try{return {...await getJSON('/api/v2/snapshot'+suffix,signal,validEvidence),nativeSupported:true};}
  catch(error){if(error.status!==404)throw error;v2Absent=true;}
 }
 return {observation:await getJSON('/api/v1/snapshot'+suffix,signal,validObservation),native:null,nativeSupported:false};
}
function clearSelectedEvent(){
 selectedEvent=null;
 const detail=ui.events.querySelector('details');detail.hidden=true;detail.open=false;
 for(const selector of ['summary','pre'])detail.querySelector(selector).textContent='';
}
function reconcileSelectedEvent(nextSnapshot,nextNative){
 if(!selectedEvent||selectedEvent.evidenceKey||selectedEvent.hookKey)return;
 const current=selectedEvent.nativeKey?nativeEntries(nextNative).get(selectedEvent.nativeKey):(nextSnapshot.recent||[]).find(row=>row.seq===selectedEvent.seq&&row.seq<=nextSnapshot.cursor);
 if(current?.nativeKey&&(current.record.provenance.config_digest!==selectedEvent.record.provenance.config_digest||current.record.provenance.source_boot!==selectedEvent.record.provenance.source_boot)){clearSelectedEvent();return;}
 if(!current){clearSelectedEvent();return;}
 selectedEvent=current;
 const detail=ui.events.querySelector('details'),wasOpen=detail.open;
 ui.events.inspect(current.nativeKey?current.record:current,current.nativeKey?current.label:'Observation #'+current.seq);detail.open=wasOpen;
}
const hasOnly=(value,keys)=>isObject(value)&&Object.keys(value).length===keys.length&&keys.every(key=>Object.hasOwn(value,key));
const isStamp=value=>typeof value==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(value)&&BigInt(value)<=18446744073709551615n;
// Optional v3 source evidence. Current provider/desktop reports only: never replay, seats, topology or acceptance.
const matches=pattern=>value=>typeof value==='string'&&pattern.test(value);
const oneOf=(...values)=>value=>values.includes(value);
const orNull=check=>value=>value===null||check(value);
const shape=checks=>value=>hasOnly(value,Object.keys(checks))&&Object.entries(checks).every(([key,check])=>check(value[key]));
const listOf=(check,max)=>value=>Array.isArray(value)&&value.length<=max&&value.every(check);
const isSafe=value=>Number.isSafeInteger(value)&&value>=0;
const within=(min,max)=>value=>Number.isSafeInteger(value)&&value>=min&&value<=max;
const setOf=(check,max,min=0)=>value=>listOf(check,max)(value)&&value.length>=min&&new Set(value).size===value.length;
const isEpoch=matches(/^[A-Za-z0-9._:-]{1,256}$/),isBindingEpoch=matches(/^[a-f0-9]{32}$/);
const isHash=matches(/^[a-f0-9]{64}$/),isId=matches(/^[1-9][0-9]{0,18}$/),isSlug=matches(/^[a-z][a-z0-9-]{0,62}$/),isWhen=matches(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
const isJobName=value=>typeof value==='string'&&value.length>=1&&value.length<=128&&!/[\x00-\x1f\x7f]/.test(value);
const RUN_STATUS=oneOf('completed','in_progress','pending','queued','requested','waiting');
const CONCLUSIONS=['action_required','cancelled','failure','neutral','skipped','stale','success','timed_out'];
const validBuild=shape({
 schema_version:oneOf('1.0.0'),provider:oneOf('github-actions'),config_digest:isHash,state:oneOf('available','disabled','partial','unavailable'),
 reason:oneOf('access_denied','ambiguous_jobs','binding_mismatch','complete','disabled','missing_jobs','not_found','rate_limited','redirect_rejected','request_refused','response_too_large','source_changed','source_invalid','source_unavailable','timeout','truncated','unsupported_state'),
 outcome:oneOf(...CONCLUSIONS,'pending','unknown'),collection_start_ns:isStamp,collection_end_ns:isStamp,
 binding:orNull(shape({project_id:isSlug,repository_id:isId,owner:matches(/^[A-Za-z0-9][A-Za-z0-9-]{0,38}$/),repository:value=>matches(/^[A-Za-z0-9_.-]{1,100}$/)(value)&&value!=='.'&&value!=='..',commit_sha:matches(/^[a-f0-9]{40}$/),workflow_id:isId,workflow_path:matches(/^\.github\/workflows\/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}\.ya?ml$/),event:oneOf('push','workflow_dispatch'),run_id:isId,required_jobs:setOf(isJobName,32,1)})),
 run:orNull(shape({id:isId,attempt:within(1,1000000),status:RUN_STATUS,conclusion:oneOf(null,...CONCLUSIONS),created_at:isWhen,updated_at:isWhen})),
 jobs:listOf(shape({id:isId,name:isJobName,status:RUN_STATUS,conclusion:oneOf(null,...CONCLUSIONS),started_at:orNull(isWhen),completed_at:orNull(isWhen)}),1000),
 coverage:shape({complete:oneOf(true,false),truncated:oneOf(true,false),jobs_seen:within(0,1000),pages:within(0,10),missing:setOf(isJobName,32),ambiguous:setOf(isJobName,32)}),
 retry_after_seconds:orNull(within(1,86400))});
const isNative=value=>value===null||(Number.isFinite(value)&&value>=0);
const isLooseNs=matches(/^[0-9]{1,20}$/),isToken=matches(/^[A-Za-z0-9._:-]{1,128}$/),isUuid=matches(/^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$/);
const validDesktop=shape({
 schema:oneOf('sentinel.desktop-evidence/1'),project_id:isSlug,host_id:isToken,epoch_id:isToken,policy_sha256:isHash,adapter_read_ns:isLooseNs,
 state:oneOf('waiting','observed','stale','unknown','unavailable'),reason:oneOf(null,'source_unavailable','source_size_or_type','source_changed_during_read','source_directory_changed','invalid_source_contract','duplicate_json_key','source_binding_changed','source_integrity_failure','duplicate_thread'),
 source_sha256:orNull(isHash),source:oneOf('codex.wait_threads'),ttl_seconds:within(10,600),
 coverage:shape({basis:oneOf('explicit_parent_successor_binding'),configured:oneOf(1,2),observed:oneOf(0,1,2),history_completeness:oneOf('unknown')}),
 threads:listOf(shape({thread_id:isUuid,turn_id:isUuid,reported_turn_status:oneOf('inProgress','completed','failed','interrupted'),turn_started_at:isNative,turn_completed_at:isNative,collector_observed_ns:orNull(isLooseNs),timestamp_precision:oneOf('unknown','one_second','nanosecond'),collector_age_ns:orNull(isLooseNs),freshness:oneOf('fresh','stale','unknown','future')}),2),
 claims:shape({task_execution:oneOf('unverified'),worker_process_liveness:oneOf('unknown'),automatic_wake:oneOf('unverified'),independent_task_acceptance:oneOf('unverified')})});
function validSource(source,validPayload,projectId){
 if(source===null)return true;
 if(!hasOnly(source,['binding_epoch','config_digest','selection_revision','revision','received_ns','observed_ns','ttl_seconds','state','admission','error','payload']))return false;
 if(!isBindingEpoch(source.binding_epoch)||!isHash(source.config_digest)||!isSafe(source.selection_revision)||!within(5,86400)(source.ttl_seconds))return false;
 if(source.state==='waiting')return [source.revision,source.received_ns,source.observed_ns,source.admission,source.error,source.payload].every(value=>value===null);
 if(!oneOf('current','stale','unknown')(source.state)||!oneOf('current','future_clock','clock_regression')(source.admission)||!isSafe(source.revision)||!isStamp(source.received_ns)||!orNull(isStamp)(source.observed_ns)||!oneOf(null,'source_unavailable','source_invalid')(source.error))return false;
 // A failed collection carries its error and no payload; a sample carries a payload and no error.
 if(source.error!==null)return source.payload===null&&source.state==='unknown';
 if(!validPayload(source.payload))return false;
 const bound=source.payload.binding?.project_id??source.payload.project_id;
 return bound===undefined||bound===projectId;
}
const validSources=value=>hasOnly(value,['schema_version','project_id','cursor','high_watermark','as_of_ns','mode','sources'])&&value.schema_version==='3.0.0'&&isSlug(value.project_id)&&(!identity||value.project_id===identity.project_id)&&(!status||value.project_id===status.project_id)&&
 isSafe(value.cursor)&&isSafe(value.high_watermark)&&isStamp(value.as_of_ns)&&value.mode==='current'&&hasOnly(value.sources,['github','desktop'])&&
 validSource(value.sources.github,validBuild,value.project_id)&&validSource(value.sources.desktop,validDesktop,value.project_id);
const sourceOf=name=>evidence&&(!status||evidence.project_id===status.project_id)?evidence.sources[name]:null;
const currency=()=>evidenceState!=='current'?'LAST READ':follow?'CURRENT':'CURRENT, not replay';
const evidenceLabel=()=>(evidenceState==='current'?'CURRENT':'LAST READ')+' source evidence'+(follow?'':' · not replay')+(evidenceState==='current'?'':evidenceState==='resuming'?' · refreshing':' · evidence read failed');
const passedJobs=payload=>(payload.binding?.required_jobs||[]).filter(name=>{const found=payload.jobs.filter(job=>job.name===name);return found.length===1&&found[0].status==='completed'&&found[0].conclusion==='success';}).length;
function buildCard(){
 const legacy={id:'builds',label:'Build verdict',value:'—',note:'Unsupported by native source'};
 if(!evidence)return evidenceState==='failed'?{...legacy,note:'Evidence unavailable · '+evidenceReason}:legacy;
 const source=sourceOf('github');
 if(!source)return {...legacy,note:'No GitHub build source selected'};
 const card=(value,tone,note)=>({id:'builds',label:'Selected GitHub build jobs',value,tone,note:currency()+' · '+note});
 const payload=source.payload;
 if(source.error)return card('unknown','amber','collection failed · '+source.error);
 if(!payload)return card('—','muted','waiting for first collection');
 if(evidenceState!=='current')return evidenceState==='resuming'?card('refreshing','amber','refreshing'):card('stale','amber','evidence read failed');
 if(source.state!=='current')return card(source.state,'amber',source.admission==='current'?'past its '+source.ttl_seconds+'s TTL':source.admission);
 if(payload.state!=='available')return card('unknown','amber',payload.state+' · '+payload.reason);
 const required=payload.binding?.required_jobs.length||0,passed=passedJobs(payload);
 // Green needs every selected job to agree with the summary, not the summary alone.
 const {coverage,run}=payload,whole=coverage.complete&&!coverage.truncated&&!coverage.missing.length&&!coverage.ambiguous.length;
 // The workflow conclusion may differ (unrelated jobs); the run itself must be the bound, completed one.
 if(payload.outcome==='success'&&!(required&&passed===required&&whole&&run&&run.id===payload.binding.run_id&&run.status==='completed'))return card('unknown','amber','inconsistent evidence');
 const tone=payload.outcome==='success'?'ok':['failure','timed_out'].includes(payload.outcome)?'alert':'amber';
 return card(payload.outcome,tone,passed+'/'+required+' jobs · '+(payload.binding?.commit_sha.slice(0,7)||'—')+' · run '+(payload.run?payload.run.id+'#'+payload.run.attempt:'—')+' · checked '+timeLabel(source.received_ns));
}
// Either level can withdraw confidence: the receiver wrapper first, then the payload.
const sourceState=source=>(source.state==='current'&&source.payload?source.payload.state:source.state).toUpperCase();
const noPayload=source=>source.error?'Collection failed · '+source.error:'Waiting for first collection';
function turnFreshness(source,turn){
 if(evidenceState!=='current'||source.state!=='current'||source.payload.state==='unavailable')return 'freshness unknown';
 return (turn.collector_age_ns===null?'capture age unknown':'captured '+(BigInt(turn.collector_age_ns)/1000000000n)+'s ago')+' · '+turn.freshness;
}
function evidenceEntries(){
 const entries=new Map();
 const add=(name,key,source,row,record)=>entries.set('evidence:'+name+':'+key,{name,epoch:source.binding_epoch,row:{id:'evidence:'+name+':'+key,...row},label:evidenceLabel()+' · '+row.type,record:{note:evidenceLabel()+'; not replay-anchored.',wrapper:{state:source.state,admission:source.admission,revision:source.revision,received_ns:source.received_ns,observed_ns:source.observed_ns,ttl_seconds:source.ttl_seconds},...record}});
 const doubt=source=>evidenceState!=='current'?' · last read':source.state==='current'?'':' · '+source.state;
 const build=sourceOf('github'),turns=sourceOf('desktop');
 if(build){
  const payload=build.payload;
  add('github','source',build,{time:timeLabel(build.received_ns),type:'SOURCE · '+sourceState(build),description:payload?payload.reason+' · selected jobs only; workflow '+(payload.run?.conclusion||payload.run?.status||'unknown')+doubt(build):noPayload(build)},{binding:payload?.binding??null,run:payload?.run??null,coverage:payload?.coverage??null});
  for(const job of payload?.jobs||[])add('github','job:'+job.id,build,{time:timeLabel(build.received_ns),type:'JOB · '+(job.conclusion||job.status).toUpperCase(),description:job.name+doubt(build)},{commit_sha:payload.binding?.commit_sha??null,run:payload.run,job});
 }
 if(turns){
  const payload=turns.payload;
  add('desktop','source',turns,{time:timeLabel(turns.received_ns),type:'SOURCE · '+sourceState(turns),description:payload?payload.coverage.observed+' of '+payload.coverage.configured+' configured threads reported · history unknown'+doubt(turns):noPayload(turns)+' · coverage unknown'},{coverage:payload?.coverage??null,reason:payload?.reason??null,claims:payload?.claims??null});
  for(const turn of payload?.threads||[])add('desktop','turn:'+turn.thread_id,turns,{time:timeLabel(turn.collector_observed_ns),type:'REPORTED TURN · '+(turn.reported_turn_status==='inProgress'?'IN PROGRESS':turn.reported_turn_status.toUpperCase()),description:'thread '+turn.thread_id.slice(0,8)+' · '+turnFreshness(turns,turn)+' · acceptance unverified'},{turn,claims:payload.claims});
 }
 return entries;
}
const EVIDENCE_FILTERS={github:'GitHub build jobs',desktop:'Reported desktop turns'};
const evidenceFilters=()=>Object.entries(EVIDENCE_FILTERS).filter(([name])=>sourceOf(name)||eventFilter===name).map(([value,label])=>({label,value}));
function showEvidenceDetail(entry){selectedEvent={evidenceKey:entry.row.id,epoch:entry.epoch};ui.events.inspect(entry.record,entry.label);}
function reconcileEvidenceSelection(){
 if(!selectedEvent?.evidenceKey)return;
 const entry=evidenceEntries().get(selectedEvent.evidenceKey);
 if(!entry||entry.epoch!==selectedEvent.epoch){clearSelectedEvent();return;}
 const detail=ui.events.querySelector('details'),wasOpen=detail.open;
 showEvidenceDetail(entry);detail.open=wasOpen;
}
async function readEvidence(){
 if(evidenceState==='absent'||hidden())return;
 if(evidenceBusy){evidenceDirty=true;return;}
 evidenceBusy=true;evidenceDirty=false;
 const generationRead=evidenceGeneration;
 const request=requestController();let timeoutId,timedOut=false;
 const deadline=new Promise((_,reject)=>{timeoutId=setTimeout(()=>{timedOut=true;request.abort();reject(new Error('timeout'));},EVIDENCE_TIMEOUT_MS);});
 try{
  const next=await Promise.race([getJSON('/api/v3/evidence',request.signal,validSources),deadline]);
  if(generationRead===evidenceGeneration){evidence=next;evidenceState='current';}else evidenceDirty=true;
 }
 catch(error){
  if(generationRead!==evidenceGeneration)evidenceDirty=true;
  else if(!timedOut&&(error.status===404||error.status===405)){evidence=null;evidenceState='absent';}
  else{evidenceState='failed';evidenceReason=timedOut?'timed out.':describeFailure(error);}
 }
 finally{clearTimeout(timeoutId);requests.delete(request);evidenceBusy=false;}
 if(disposed)return;
 // Keep exactly one stream, on the route this receiver currently offers.
 if(stream&&streamPath!==wantedStream()){closeStream();openStream();}
 try{reconcileEvidenceSelection();render();}catch{}
 if(evidenceDirty)readEvidence();
}
// Hook receipts remain a separate current read. Neither their sequence nor their
// anonymous session reference is a native agent identity or a replay cursor.
const validHooks=shape({
 schema:oneOf('sentinel.hook-evidence/1'),source:oneOf('claude-code.project-hooks'),
 project_id:value=>isSlug(value)&&(!identity||value===identity.project_id)&&(!status||value===status.project_id),
 namespace:value=>isToken(value)&&(!identity||value===identity.id)&&(!status||value===status.namespace),
 read_ns:isStamp,state:oneOf('absent','current','stale','unknown','invalid'),
 reason:oneOf(null,'not_initialized','hooks_disabled','no_events','stale','future_clock','unsafe_source','invalid_source','binding_changed'),
 ttl_seconds:oneOf(90),retention_seconds:oneOf(604800),capacity:oneOf(2000),retained_count:within(0,2000),
 last_sequence:orNull(within(1,Number.MAX_SAFE_INTEGER)),last_captured_ns:orNull(isStamp),
 events:listOf(shape({sequence:within(1,Number.MAX_SAFE_INTEGER),captured_ns:isStamp,
 hook_event:oneOf('SessionStart','PostToolUse','PostToolUseFailure','Stop','SessionEnd'),session_ref:isHash,
 tool_category:oneOf('none','file_read','file_write','shell','search','network','other')}),250),
 claims:shape({agent_liveness:oneOf('unverified'),task_completion:oneOf('unverified'),openrig_identity:oneOf('unverified'),history_completeness:oneOf('unknown')})});
function hookLabel(){
 const prefix=hooksState==='current'?'CURRENT':'LAST READ';
 return prefix+' hook receipts'+(follow?'':' · not replay')+' · '+(hooks?.state||hooksState)+' · liveness and acceptance unverified';
}
function reconcileHookSelection(){
 if(!selectedEvent?.hookKey)return;
 const row=hooks?.events.find(row=>'hook:'+row.sequence===selectedEvent.hookKey);
 if(!row||row.session_ref!==selectedEvent.session_ref||row.captured_ns!==selectedEvent.captured_ns){clearSelectedEvent();return;}
 const detail=ui.events.querySelector('details'),wasOpen=detail.open;
 ui.events.inspect({note:hookLabel(),claims:hooks.claims,row},'Project hook receipt #'+row.sequence);detail.open=wasOpen;
}
async function readHooks(){
 if(!hooksEnabled||hooksBusy||hooksState==='absent'||hidden())return;
 hooksBusy=true;
 const mine=hooksGeneration,request=requestController();let timeoutId;
 try{
  const next=await Promise.race([getJSON('/api/v3/hooks',request.signal,validHooks),new Promise((_,reject)=>{timeoutId=setTimeout(()=>{request.abort();reject(new Error('timeout'));},5000);})]);
  if(!disposed&&mine===hooksGeneration){hooks=next;hooksState='current';}
 }catch(error){
  if(!disposed&&mine===hooksGeneration){if(error.status===404||error.status===405){hooks=null;hooksState='absent';}else hooksState='failed';}
 }finally{clearTimeout(timeoutId);requests.delete(request);hooksBusy=false;}
 if(disposed)return;
 try{reconcileHookSelection();render();}catch{}
}
// The event stream only says "something changed"; snapshot reads stay the data path.
const now=()=>performance.now();
const hidden=()=>disposed||unloaded||document.hidden===true;
const RECONNECT_MS=[2000,4000,8000,30000],SILENCE_MS=20000,THROTTLE_MS=1000,AGE_REFRESH_MS=10000;
// Each route has its own closed schema; anything else is a failed stream, not a change.
const noticeShape={schema_version:oneOf('1.0.0'),epoch:isEpoch,observation_cursor:isSafe,native_sample_id:orNull(isSafe)};
const scopedNoticeShape=identity?{...noticeShape,namespace:oneOf(identity.id)}:noticeShape;
const noticeShapes={'/api/v2/events':shape(scopedNoticeShape),'/api/v3/events':shape({...scopedNoticeShape,schema_version:oneOf('3.0.0'),evidence_revision:isSafe})};
const validNotice=value=>noticeShapes[streamPath](value);
function cancelRefresh(){clearTimeout(throttleTimer);throttleTimer=null;dirty=false;}
// Leading read, at most one per second, one trailing read. It never aborts a read in flight.
function requestRefresh(){
 if(!follow||hidden())return;
 if(loading){dirty=true;return;}
 if(throttleTimer!==null)return;
 const wait=lastRead+THROTTLE_MS-now();
 if(wait>0){throttleTimer=setTimeout(()=>{throttleTimer=null;requestRefresh();},wait);return;}
 pull();
}
function closeStream(){stream?.close();stream=null;streamLive=false;}
function leaveLive(){closeStream();cancelRefresh();}
function failStream(){closeStream();reconnectAt=now()+RECONNECT_MS[Math.min(failures++,RECONNECT_MS.length-1)];}
function onNotice(text){
 let notice;try{notice=JSON.parse(text);}catch{}
 if(!validNotice(notice)){failStream();return;}
 const reset=lastNotice&&(notice.epoch!==lastNotice.epoch||notice.observation_cursor<lastNotice.observation_cursor||(lastNotice.native_sample_id!==null&&!(notice.native_sample_id>=lastNotice.native_sample_id))||(evidenceRevision!==null&&notice.evidence_revision<evidenceRevision));
 lastNotice=notice;lastSignal=now();streamLive=true;failures=0;
 if(reset){marks=[];comparison=[];clearSelectedEvent();render();}
 requestRefresh();
 if(streamPath==='/api/v3/events'&&(reset||notice.evidence_revision!==evidenceRevision)){evidenceRevision=notice.evidence_revision;readEvidence();}
 else if(reset)evidenceRevision=null;
}
const wantedStream=()=>evidence&&!v3Failed?'/api/v3/events':'/api/v2/events';
function openStream(){
 if(!streamEnabled||stream||!follow||hidden()||!snapshot||!nativeSupported||typeof EventSource!=='function'||now()<reconnectAt)return;
 streamPath=wantedStream();
 const source=new EventSource(route(streamPath));stream=source;streamLive=false;lastSignal=now();
 source.addEventListener('snapshot',event=>{if(stream===source)onNotice(event.data);});
 source.addEventListener('ping',()=>{if(stream===source)lastSignal=now();});
 source.addEventListener('error',()=>{
  if(stream!==source)return;
  // EventSource hides the status: a v3 failure before any notice (404 or capacity) means v2 plus polling.
  // v3 is tried again only on explicit Follow; no probing and never a second stream.
  if(streamPath==='/api/v3/events'&&!streamLive){v3Failed=true;closeStream();reconnectAt=0;}else failStream();
 });
}
function tick(){
 if(disposed)return;
 if(stream&&now()-lastSignal>=SILENCE_MS)failStream();
 if(loading)return;
 if(!follow){if(retryAt!==undefined)pull(retryAt);return;}
 openStream();
 // Connected or hidden views only need a periodic read so that sample ages advance.
 if((streamLive||hidden())&&now()-lastRead<AGE_REFRESH_MS)return;
 pull();
}
function showFailure(detail){
 available=false;failureDetail=detail;
 try{render();}
 catch{ui.shell.data={source:'UNAVAILABLE',available:false,errorDetail:detail,notice:'The monitor view is unavailable. No current activity is inferred.',status:'Monitor unavailable.',controls:{}};}
}
// Install a validated read, or restore the previous view whole if it cannot be drawn.
function install(nextStatus,nextRoster,evidence){
 const prior={status,roster,snapshot,native,nativeSupported,marks,comparison,selectedEvent};
 const nextSnapshot=evidence.observation;
 try{
  if(status&&(status.namespace!==nextStatus.namespace||nextSnapshot.high_watermark<(snapshot?.high_watermark||0))){marks=[];comparison=[];clearSelectedEvent();}
  reconcileSelectedEvent(nextSnapshot,evidence.native);
  status=nextStatus;roster=nextRoster;snapshot=nextSnapshot;native=evidence.native;nativeSupported=evidence.nativeSupported;available=true;failureDetail='';render();
  return true;
 }catch{
  ({status,roster,snapshot,native,nativeSupported,marks,comparison,selectedEvent}=prior);
  showFailure(RENDER_FAILURE);
  return false;
 }
}
async function pull(at=null){
 if(disposed)return;
 const mine=++generation;controller?.abort();
 const requestController=new AbortController();controller=requestController;loading=true;
 cancelRefresh();lastRead=now();
 let timeoutId,timedOut=false;
 const deadline=new Promise((_,reject)=>{timeoutId=setTimeout(()=>{
  timedOut=true;requestController.abort();reject(new Error('Observation request timed out'));
 },8000);});
 try{
  const requests=Promise.all([getJSON('/api/v1/status',requestController.signal,validStatus),getJSON('/api/v1/roster',requestController.signal,validRoster),getEvidenceSnapshot(at,requestController.signal)]);
  // Race also bounds a stalled response body or fetch that does not settle on abort.
  const [nextStatus,nextRoster,evidence]=await Promise.race([requests,deadline]);
  if(mine!==generation)return;
  const rendered=install(nextStatus,nextRoster,evidence);
  retryAt=rendered||follow?undefined:at;
  if(rendered){if(nativeSupported)openStream();else closeStream();}
 }catch(error){
  if(mine!==generation||error.name==='AbortError'&&!timedOut)return;
  // A paused view keeps asking for its own cursor; a rejected cursor never becomes valid.
  retryAt=follow||error.status===400?undefined:at;
  showFailure(timedOut?'Observation read timed out.':describeFailure(error));
 }
 finally{
  // Each invocation owns its deadline; an older completion cannot clear a newer one.
  clearTimeout(timeoutId);
  if(mine===generation){loading=false;if(dirty){dirty=false;requestRefresh();}}
 }
}
function seek(cursor){follow=false;leaveLive();clearTimeout(seekTimer);pull(Math.max(0,Math.min(snapshot?.high_watermark||0,Number(cursor)||0)));}
function compare(){if(marks.length<2)return;const [a,b]=marks.slice(-2);comparison=['#'+a.cursor+' → #'+b.cursor,'Observed: '+a.observed+' → '+b.observed,'Working: '+a.working+' → '+b.working,'Idle: '+a.idle+' → '+b.idle,'Unknown: '+a.unknown+' → '+b.unknown,'Entire observed fleet at each marked cursor.'];render();}
function exportSnapshot(){if(!snapshot)return;const data={exported_at:new Date().toISOString(),provenance:'Sentinel observed metadata; no simulation data',status,roster,snapshot,native,native_supported:nativeSupported},url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'})),link=document.createElement('a');link.href=url;link.download='sentinel-'+(status?.project_id||'project')+'-'+snapshot.cursor+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
ui.legend.data={states:Object.keys(tones).map(id=>({id,glyph:glyphs[id]})),note:'Hollow = declared, unobserved. Hexagon = declared lead. Ring = observed needs-input. No communication links are inferred.'};
listen(ui.shell,'sentinel-control',({detail:d})=>{if(d.action==='live'){
 // Follow re-probes v2. Marks stay: only namespace or counter regression proves a reset.
 clearTimeout(seekTimer);follow=true;retryAt=undefined;v2Absent=false;reconnectAt=0;failures=0;pull();
 if(intakeState==='absent')intakeState='loading';readIntake();
 if(evidenceState==='absent')evidenceState='loading';v3Failed=false;readEvidence();
 if(hooksState==='absent')hooksState='loading';readHooks();
}if(d.action==='pause'){follow=false;leaveLive();generation++;controller?.abort();loading=false;pull(snapshot?snapshot.cursor:null);}if(d.action==='visibility')visibility=d.value;if(d.action==='motion')motion=!motion;if(d.action==='export')exportSnapshot();render();});
listen(ui.shell,'scope-change',({detail:d})=>{if(d.field==='search')query=d.value.toLowerCase().trim();if(d.field==='state')activityFilter=d.value;if(d.field==='runtime')runtimeFilter=d.value;render();});
listen(ui.shell,'team-select',({detail:d})=>{teamFilter=teamFilter===d.id?'all':d.id;render();});
listen(ui.shell,'seat-select',({detail:d})=>{if(itemMap.has(d.id))selected=d.id;render();});
listen(ui.shell,'event-filter',({detail:d})=>{eventFilter=d.value;render();});
listen(ui.shell,'event-select',({detail:d})=>{const hook=hooks?.events.find(row=>'hook:'+row.sequence===String(d.id));if(hook){selectedEvent={hookKey:'hook:'+hook.sequence,session_ref:hook.session_ref,captured_ns:hook.captured_ns};ui.events.inspect({note:hookLabel(),claims:hooks.claims,row:hook},'Project hook receipt #'+hook.sequence);render();return;}const sourced=evidenceEntries().get(String(d.id));if(sourced){showEvidenceDetail(sourced);render();return;}selectedEvent=nativeEntries().get(String(d.id))||(snapshot?.recent||[]).find(row=>row.seq===Number(d.id)&&row.seq<=snapshot.cursor);if(selectedEvent)ui.events.inspect(selectedEvent.nativeKey?selectedEvent.record:selectedEvent,selectedEvent.nativeKey?selectedEvent.label:'Observation #'+selectedEvent.seq);else clearSelectedEvent();render();});
listen(ui.shell,'time-control',({detail:d})=>{if(d.action==='mark'){if(snapshot){const c=counts(items);marks.push({cursor:snapshot.cursor,asOf:snapshot.as_of_ns,observed:c.observations.length,working:c.working,idle:c.idle,unknown:c.unknown});marks=marks.slice(-12);render();}return;}follow=false;leaveLive();if(d.action==='seek'){clearTimeout(seekTimer);seekTimer=setTimeout(()=>seek(d.value),100);}else seek((snapshot?.cursor||0)+(d.action==='previous'?-1:1));});
listen(ui.shell,'comparison-control',({detail:d})=>{if(d.action==='compare')compare();else seek(d.value);});
listen(motionPreference,'change',event=>{motion=!event.matches;render();});
// Withdraw confidence on leaving, so neither a restored paint nor an earlier read shows current success.
function withdrawEvidence(){
 evidenceGeneration++;
 hooksGeneration++;if(hooks&&hooksState==='current'){hooksState='resuming';try{reconcileHookSelection();render();}catch{}}
 if(evidence&&evidenceState==='current'){evidenceState='resuming';try{reconcileEvidenceSelection();render();}catch{}}
}
function resume(){
 reconnectAt=0;readIntake();readEvidence();readHooks();if(!follow)return;if(loading)dirty=true;else pull();}
listen(document,'visibilitychange',()=>{if(hidden()){leaveLive();withdrawEvidence();}else resume();});
listen(globalThis,'pagehide',()=>{unloaded=true;leaveLive();withdrawEvidence();});
listen(globalThis,'pageshow',event=>{if(!unloaded&&!event?.persisted)return;unloaded=false;resume();});
clearSelectedEvent();
for(const [selector,value] of [['#search',''],['#stateFilter','all'],['#runtime','all'],['#visibility','all']]){const control=ui.shell.querySelector?.(selector);if(control)control.value=value;}
render();pull();intervals.push(setInterval(tick,pollMs));readIntake();intervals.push(setInterval(readIntake,INTAKE_REFRESH_MS));readEvidence();intervals.push(setInterval(readEvidence,EVIDENCE_REFRESH_MS));
if(hooksEnabled){readHooks();intervals.push(setInterval(readHooks,10000));}
return {destroy(){
 if(disposed)return;
 disposed=true;generation++;evidenceGeneration++;hooksGeneration++;controller?.abort();for(const request of requests)request.abort();
 leaveLive();clearTimeout(seekTimer);for(const timer of intervals)clearInterval(timer);for(const remove of listeners)remove();
}};
}
if(!document.querySelector?.('sentinel-shell[namespace-managed]'))mountLiveAdapter();
