
/* Shared native Sentinel components. Data origin and semantics belong to adapters.
 * Light DOM intentionally preserves the original stylesheet and accessible controls.
 */
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const byId = id => document.getElementById(id);
const setText = (el,value) => { if(el && el.textContent!==String(value)) el.textContent=String(value); };
const emit = (element,type,detail) => element.dispatchEvent(new CustomEvent(type,{detail,bubbles:true}));
const focusKey = () => document.activeElement?.dataset.focusKey;
const restoreFocus = key => {if(key)[...document.querySelectorAll('[data-focus-key]')].find(el=>el.dataset.focusKey===key)?.focus({preventScroll:true});};
const head = (title,extra='') => '<div class="head"><h2>'+title+'</h2>'+extra+'</div>';
const empty = (title,note='') => '<div class="empty"><strong>'+esc(title)+'</strong>'+esc(note)+'</div>';
const MESH_INSET={top:58,bottom:30};
const colorAlpha=(color,a)=>'rgba('+parseInt(color.slice(1,3),16)+','+parseInt(color.slice(3,5),16)+','+parseInt(color.slice(5,7),16)+','+a+')';
class SentinelElement extends HTMLElement {
  connectedCallback(){if(this.mounted)return;this.mounted=true;this.mount();if(this._data)this.update(this._data);}
  set data(value){this._data=value;if(this.mounted)this.update(value);}
  get data(){return this._data;}
  mount(){}
  update(){}
  $(selector){return this.querySelector(selector);}
}
class SentinelShell extends SentinelElement {
  mount(){
    const simulated=this.getAttribute('mode')==='simulation';this.simulated=simulated;
    const icon=(id,label,glyph,pressed)=>'<button data-control="'+id+'" data-icon="'+glyph+'" id="'+id+'" aria-label="'+label+'" title="'+label+'"'+(pressed===undefined?'':' aria-pressed="'+pressed+'"')+(pressed?' class="active"':'')+'>'+glyph+'</button>';
    const toolbar=simulated?
      '<nav class="toolbar" aria-label="View controls"><button data-control="live" id="live" class="active">Simulated live</button><button data-control="replay" id="replay">Playback</button><button data-control="play" id="play">Ⅱ Pause</button><select data-control="scenario" id="scenario" aria-label="Scenario"></select><select data-control="speed" id="speed" aria-label="Playback speed"><option>.25×</option><option>.5×</option><option selected>1×</option><option>2×</option><option>4×</option><option>8×</option><option>16×</option></select><select data-control="density" id="density" aria-label="Visible fleet size"><option>8</option><option>16</option><option>32</option><option>64</option><option selected>128</option></select><span class="small muted">visible seats</span><div class="spacer"></div><button data-control="motion" id="motion">Motion: on</button><button data-control="connect" id="connect">Connect mock WS</button><button data-control="export" id="export">Export snapshot</button><a href="./">Observed view ↗</a></nav>':
      '<nav class="toolbar footer-controls" aria-label="View controls">'+icon('live','Follow live','◉',true)+icon('pause','Pause / inspect','Ⅱ',false)+'<select data-control="visibility" id="visibility" aria-label="Seat visibility" title="Seat visibility"><option value="all">Declared + observed</option><option value="observed">Observed identities</option></select>'+icon('motion','Motion: on','∿',true)+icon('export','Export snapshot','↓')+'<a class="icon-link" href="simulation.html" aria-label="Open separate simulation" title="Open separate simulation">◇</a><span class="sr-only" id="viewSummary">Waiting for roster</span></nav>';
    this.innerHTML='<header class="top"><div class="brand"><div class="mark" aria-hidden="true"><svg viewBox="0 0 32 32" fill="none" stroke="#64e9e0"><path d="M16 2 29 9v14l-13 7L3 23V9Z M3 9l13 7 13-7 M16 16v14 M16 2v14"/><circle cx="16" cy="16" r="4" fill="#64e9e0"/></svg></div><div><div class="caps" id="projectTitle">OPENRIG / OPERATIONS</div><h1 class="word">SENTINEL <span>//</span></h1></div></div><div class="top-right"><div><div class="caps" id="clockLabel">'+(simulated?'Recording clock':'Snapshot clock')+' · UTC</div><div class="clock" id="clock">—</div></div><div class="source" id="source" role="status">'+(simulated?'SIMULATED · LIVE':'CONNECTING')+'</div><span class="tag" id="version">—</span></div></header>'+
    (simulated?toolbar:'')+'<sentinel-kpi-strip class="kpis"></sentinel-kpi-strip>'+
    '<section class="utility" aria-label="Scope and signal reference"><sentinel-scope-filter class="panel"></sentinel-scope-filter><sentinel-legend class="panel"></sentinel-legend></section>'+
    '<main class="layout"><aside class="stack left-rail"><sentinel-pod-rail class="panel"></sentinel-pod-rail></aside><sentinel-constellation class="panel mesh" id="meshPanel"></sentinel-constellation><aside class="stack right-rail"><sentinel-inspector class="panel"></sentinel-inspector><sentinel-event-stream class="panel"></sentinel-event-stream></aside></main>'+
    '<sentinel-analytics mode="'+(simulated?'simulation':'observed')+'"></sentinel-analytics>'+
    '<footer class="notice control-footer">'+(!simulated?toolbar:'')+'<div class="footer-status"><span class="source-note" id="connectionNote" role="status" hidden></span><span id="status" role="status"></span></div><span id="namespace">SENTINEL / TELEMETRY</span></footer>'+
    (simulated?'<dialog id="wsDialog"><form method="dialog"><h2>Connect to mock telemetry stream</h2><p class="muted" id="wsHelp">Requires a compatible external local mock server, which is optional and not included or started by this package. This is a simulated WebSocket feed, not OpenRig. Connecting starts a new view from sequence zero. Disconnect to return to the embedded recordings.</p><label>Local endpoint<input id="wsUrl" type="url" value="ws://127.0.0.1:8765" aria-describedby="wsHelp wsError" aria-invalid="false"></label><p id="wsError" class="alert small" role="alert" hidden></p><div class="row"><button value="cancel" formnovalidate>Cancel</button><button type="button" id="wsStart">Connect</button></div></form></dialog>':'');
    const nav=this.$('.toolbar');
    nav.addEventListener('click',e=>{const button=e.target.closest('button[data-control]');if(button)emit(this,'sentinel-control',{action:button.dataset.control});});
    nav.addEventListener('change',e=>{if(e.target.dataset.control)emit(this,'sentinel-control',{action:e.target.dataset.control,value:e.target.value});});
    this.$('#wsStart')?.addEventListener('click',()=>emit(this,'sentinel-control',{action:'ws-connect',value:this.$('#wsUrl').value}));
  }
  update(d){
    for(const [id,value] of Object.entries({projectTitle:d.title,clock:d.clock,clockLabel:d.clockLabel,source:d.source,version:d.version,status:d.status,namespace:d.namespace,viewSummary:d.viewSummary}))if(value!==undefined)setText(this.$('#'+id),value);
    this.$('#source').classList.toggle('observed',!this.simulated&&d.available!==false);
    this.$('#source').classList.toggle('unavailable',d.available===false);
    const notice=this.$('#connectionNote');notice.hidden=!d.notice;
    const observedStatus=d.available===false?'Monitor unavailable · last view unverified.'+(d.errorDetail?' '+d.errorDetail:''):d.source?.includes('WAITING')?'Waiting for telemetry · activity unknown.':d.source?.includes('CONNECTING')?'Connecting to monitor.':d.source?.includes('REPLAY')?'Replay snapshot · unknown is not idle.':'Observed metadata · unknown is not idle.';
    setText(notice,d.notice?(this.simulated?d.notice:observedStatus):'');notice.title=d.notice||'';
    setText(this.$('#status'),this.simulated?(d.status||'Simulation only · all outcomes fictional.'):observedStatus);this.$('#status').hidden=!!d.notice;this.$('#status').title=d.status||'';this.$('#namespace').title=d.namespace||'';
    for(const [id,config] of Object.entries(d.controls||{})){const control=this.$('#'+id);if(!control)continue;if(config.label!==undefined){setText(control,control.dataset.icon||config.label);if(control.dataset.icon){control.setAttribute('aria-label',config.label);control.title=config.label;}}if(config.disabled!==undefined)control.disabled=config.disabled;if(config.active!==undefined){control.classList.toggle('active',config.active);control.setAttribute('aria-pressed',String(config.active));}}
  }
  setScenarios(scenarios){this.$('#scenario').replaceChildren(...scenarios.map(s=>new Option(s.label,s.id)));}
}
class SentinelKpis extends SentinelElement {
  mount(){this.setAttribute('aria-label','Fleet summary');}
  update(cards){
    const signature=cards.map(c=>c.id).join('|');
    if(this.signature!==signature){this.signature=signature;this.innerHTML=cards.map(c=>'<div class="kpi" data-kpi="'+esc(c.id)+'"><div class="caps"></div><b></b><div class="small muted"></div></div>').join('');}
    cards.forEach((card,index)=>{const element=this.children[index];setText(element.children[0],card.label);setText(element.children[1],card.value);setText(element.children[2],card.note||'');element.children[1].className=card.tone||'';});
  }
}
class SentinelPodRail extends SentinelElement {
  mount(){this.innerHTML=head('Fleet / pods','<button id="allTeams" class="mini">All</button>')+'<div id="teams"></div>';this.addEventListener('click',e=>{if(e.target.closest('#allTeams'))emit(this,'team-select',{id:'all'});const button=e.target.closest('[data-team]');if(button)emit(this,'team-select',{id:button.dataset.team});});}
  update(d){
    const focus=focusKey();setText(this.$('h2'),'Fleet / '+String(d.groups.filter(t=>!t.unmapped).length).padStart(2,'0')+' pods');this.$('#allTeams').setAttribute('aria-pressed',String(d.selected==='all'));
    this.$('#teams').innerHTML=d.groups.map(t=>'<button class="team '+(d.selected===t.id?'selected':'')+'" style="--c:'+t.color+'" data-team="'+esc(t.id)+'" data-focus-key="team:'+esc(t.id)+'" aria-pressed="'+(d.selected===t.id)+'"><div class="teamtop"><span class="teamname"><i class="dot" style="--c:'+t.color+'"></i>'+esc(t.name)+'</span><span class="mono" style="color:'+t.color+'">'+esc(t.count)+'</span></div><div class="strip" aria-hidden="true">'+t.seats.map(s=>'<i class="seat '+(s.observed===false?'unobserved':'')+'" title="'+esc(s.id+' · '+s.state)+'" style="--c:'+(s.color||t.color)+';--o:'+s.opacity+'"></i>').join('')+'</div><span class="small muted">'+esc(t.note)+'</span></button>').join('')||empty('No roster available.');
    if(focus?.startsWith('team:'))restoreFocus(focus);
  }
}
class SentinelLegend extends SentinelElement {
  mount(){this.innerHTML=head('Signal dictionary')+'<div class="pad legend"></div><div class="pad small muted" style="border-top:1px solid #203342"></div>';}
  update(d){this.$('.legend').innerHTML=d.states.map(s=>'<span><i>'+esc(s.glyph)+'</i>'+esc(s.label||s.id)+'</span>').join('');setText(this.$('.small.muted'),d.note);}
}
class SentinelScope extends SentinelElement {
  mount(){this.innerHTML=head('Scope filter')+'<div class="pad"><input type="search" id="search" class="filter" placeholder="Seat / role / mission" aria-label="Search agents"><select id="stateFilter" class="filter" aria-label="Activity filter"></select><select id="runtime" class="filter" aria-label="Harness filter"></select><div id="scope" class="statusline" style="margin-top:8px"></div></div>';this.$('#search').oninput=e=>emit(this,'scope-change',{field:'search',value:e.target.value});this.$('#stateFilter').onchange=e=>emit(this,'scope-change',{field:'state',value:e.target.value});this.$('#runtime').onchange=e=>emit(this,'scope-change',{field:'runtime',value:e.target.value});}
  update(d){
    for(const [id,options] of [['stateFilter',d.states],['runtime',d.runtimes]])if(options){const control=this.$('#'+id),signature=JSON.stringify(options);if(control.dataset.signature!==signature){const value=control.value;control.replaceChildren(...options.map(o=>new Option(o.label,o.value)));control.dataset.signature=signature;if(options.some(o=>o.value===value))control.value=value;}}
    if(d.placeholder)this.$('#search').placeholder=d.placeholder;setText(this.$('#scope'),d.note||'');
  }
}
class SentinelInspector extends SentinelElement {
  mount(){this.innerHTML=head('02 / Agent inspector','<span id="selectedTag" class="tag">NONE</span>')+'<div class="pad detail"><select id="seatSelect" aria-label="Select an agent"></select><div id="detail"></div></div>';this.$('#seatSelect').onchange=e=>emit(this,'seat-select',{id:e.target.value});}
  update(d){
    const signature=JSON.stringify(d.groups);if(this.signature!==signature){this.signature=signature;this.$('#seatSelect').replaceChildren(...d.groups.map(group=>{const element=document.createElement('optgroup');element.label=group.label;for(const item of group.options)element.append(new Option(item.label,item.value));return element;}));}
    this.$('#seatSelect').value=d.selected||'';setText(this.$('#selectedTag'),d.tag||'NONE');
    this.$('#detail').innerHTML=d.title?'<strong>'+esc(d.title)+'</strong><div class="small muted">'+esc(d.subtitle||'')+'</div><dl>'+(d.fields||[]).map(f=>'<dt>'+esc(f.label)+'</dt><dd'+(f.title?' title="'+esc(f.title)+'"':'')+'>'+esc(f.value)+'</dd>').join('')+'</dl><div class="small muted hint">'+esc(d.note||'')+'</div>':empty('Select a seat to inspect.');
  }
}
class SentinelEvents extends SentinelElement {
  mount(){this.innerHTML=head('03 / Event stream','<select id="eventType" aria-label="Event filter"></select>')+'<div id="feed" class="feed"></div><div id="feedNote" class="pad statusline"></div><details class="event-detail" id="eventDetail" hidden><summary></summary><pre></pre></details>';this.$('#eventType').onchange=e=>emit(this,'event-filter',{value:e.target.value});this.$('#feed').onclick=e=>{const row=e.target.closest('[data-event]');if(row)emit(this,'event-select',{id:row.dataset.event});};}
  update(d){
    const focus=focusKey(),signature=JSON.stringify(d.filters);if(this.signature!==signature){this.signature=signature;this.$('#eventType').replaceChildren(...d.filters.map(f=>new Option(f.label,f.value)));}if(d.filter)this.$('#eventType').value=d.filter;
    this.$('#feed').innerHTML=d.rows.map(row=>'<button class="event" data-event="'+esc(row.id)+'" data-focus-key="event:'+esc(row.id)+'" aria-pressed="'+(d.selected===row.id)+'"><span class="time">'+esc(row.time)+'</span><span><b style="color:'+(row.color||'#cde9f1')+'">'+esc(row.type)+'</b><br><span class="muted">'+esc(row.description)+'</span></span></button>').join('')||empty(d.emptyTitle||'No retained log observations.',d.emptyNote||'');
    setText(this.$('#feedNote'),d.note||'');if(focus?.startsWith('event:'))restoreFocus(focus);
  }
  inspect(record,label){const details=this.$('#eventDetail');details.hidden=false;details.open=true;setText(details.querySelector('summary'),label);setText(details.querySelector('pre'),JSON.stringify(record,null,2));}
}
class SentinelIncidents extends SentinelElement {
  mount(){this.innerHTML=head('04 / Incident radar','<span id="incidentTag" class="tag"></span>')+'<div id="incidents" class="pad scroll"></div>';this.$('#incidents').onclick=e=>{const row=e.target.closest('[data-incident]');if(row)emit(this,'event-select',{id:row.dataset.incident});};}
  update(d){
    const focus=focusKey();setText(this.$('h2'),d.title||'04 / Incident radar');setText(this.$('#incidentTag'),d.tag||(d.available?d.rows.length+' OPEN':'UNAVAILABLE'));
    const rows=d.rows.map(row=>'<button class="event" data-incident="'+esc(row.id)+'" data-focus-key="incident:'+esc(row.id)+'"><span class="time">'+esc(row.time)+'</span><span><b class="'+esc(row.tone||'alert')+'">'+esc(row.title)+'</b><br>'+esc(row.description)+'</span></button>').join('');
    this.$('#incidents').innerHTML=!d.available?'<div class="chart-empty" style="height:90px">—<br>'+esc(d.emptyTitle||'Incident evidence unavailable')+'</div><p class="unavailable-note">'+esc(d.note)+'</p>':rows+(d.note&&rows?'<p class="unavailable-note">'+esc(d.note)+'</p>':'')||(d.emptyTitle?empty(d.emptyTitle,d.emptyNote||d.note||''):'<span class="ok small">No open incidents in visible scope.</span>');
    if(focus?.startsWith('incident:'))restoreFocus(focus);
  }

}
class SentinelTimeline extends SentinelElement {
  mount(){this.classList.add('timeline');this.innerHTML='<div class="row"><div><span class="caps">Time machine</span> <span id="position" class="mono" style="color:var(--cyan)">—</span></div><div class="time-controls"><button id="prev" class="mini" data-time="previous">−10s</button><button id="next" class="mini" data-time="next">+10s</button><button id="bookmark" class="mini" data-time="mark">+ Mark</button></div></div><input type="range" id="scrub" min="0" max="0" step="1" value="0" aria-label="Recording time"><div class="ticks" id="ticks"></div><div id="timelineEvents" class="row mini muted"></div><div class="timeline-note" id="timelineNote"></div>';this.$('#scrub').oninput=e=>emit(this,'time-control',{action:'seek',value:Number(e.target.value)});this.onclick=e=>{const target=e.target.closest('[data-time]');if(target)emit(this,'time-control',{action:target.dataset.time});};}
  update(d){const focus=focusKey();setText(this.$('#position'),d.position);const range=this.$('#scrub');range.max=d.max;range.step=d.step||1;range.value=d.value;range.disabled=!!d.disabled;range.setAttribute('aria-label',d.label||'Recording time');this.$('#prev').disabled=!!d.previousDisabled;this.$('#next').disabled=!!d.nextDisabled;this.$('#bookmark').disabled=!!d.markDisabled;setText(this.$('#prev'),d.previousLabel||'−10s');setText(this.$('#next'),d.nextLabel||'+10s');this.$('#ticks').innerHTML=(d.ticks||[]).map(t=>'<span>'+esc(t)+'</span>').join('');this.$('#timelineEvents').innerHTML='<span class="'+(d.alert?'alert':'')+'">'+esc(d.eventNote||'')+'</span>'+(d.jump?'<button class="mini" data-time="jump" data-focus-key="timeline:jump" '+(d.disabled?'disabled':'')+'>Jump to incident</button>':'<span>'+esc(d.seed||'')+'</span>');setText(this.$('#timelineNote'),d.note||'');if(focus?.startsWith('timeline:'))restoreFocus(focus);}
}
class SentinelConstellation extends SentinelElement {
  mount(){
    this.layout='orbital';this.trace=false;this.zoom=1;this.pan={x:0,y:0};this.points=new Map();this.hover=null;this.drag=null;this.expanded=false;
    this.innerHTML=head('01 / Live constellation','<div class="mesh-tools"><button id="topology" data-view="layout">Orbital</button><button id="trace" data-view="trace">Trace: all</button><button id="minus" data-view="minus" aria-label="Zoom out">−</button><button id="plus" data-view="plus" aria-label="Zoom in">+</button><button id="fit" data-view="fit">Fit</button><button id="expand" data-view="expand" aria-expanded="false">Expand</button></div>')+'<div class="meshstage"><canvas id="mesh" tabindex="0" role="img" aria-label="SENTINEL MESH. Interactive agent mesh; use the seat selector for keyboard access, arrow keys to pan, plus/minus to zoom, and Home to fit."></canvas><div class="meshinfo"><div class="caps" id="meshLabel">PEER MESH</div><div class="small muted" id="graphStatus"></div></div><div class="meshfoot"><span class="caps">SELECT NODE TO INSPECT</span><span class="caps" id="edgeCount"></span></div></div><sentinel-time-machine></sentinel-time-machine>';
    this.canvas=this.$('canvas');this.ctx=this.canvas.getContext('2d');
    this.$('.mesh-tools').onclick=e=>{const action=e.target.closest('[data-view]')?.dataset.view;if(!action)return;
      if(action==='layout'){this.layout=this.layout==='orbital'?'grid':'orbital';setText(this.$('#topology'),this.layout==='grid'?'Grid':'Orbital');}
      if(action==='trace'){this.trace=!this.trace;setText(this.$('#trace'),this.trace?'Trace: selected':'Trace: all');emit(this,'trace-change',{enabled:this.trace});}
      if(action==='plus')this.zoom=Math.min(3,this.zoom*1.2);if(action==='minus')this.zoom=Math.max(.6,this.zoom/1.2);
      if(action==='fit'){this.zoom=1;this.pan={x:0,y:0};}if(action==='expand')this.expand();this.draw();
    };
    const canvas=this.canvas;
    canvas.onpointerdown=e=>{if(e.button!==0)return;this.drag={x:e.clientX,y:e.clientY,pan:{...this.pan},id:this.hit(e),moved:false};canvas.setPointerCapture(e.pointerId);canvas.classList.add('dragging');};
    canvas.onpointermove=e=>{if(this.drag&&Math.hypot(e.clientX-this.drag.x,e.clientY-this.drag.y)>5){this.drag.moved=true;this.pan={x:this.drag.pan.x+e.clientX-this.drag.x,y:this.drag.pan.y+e.clientY-this.drag.y};}else this.hover=this.hit(e);this.draw();};
    canvas.onpointerup=e=>{if(this.drag&&!this.drag.moved&&this.drag.id)emit(this,'seat-select',{id:this.drag.id});this.drag=null;canvas.classList.remove('dragging');if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId);};
    canvas.onpointercancel=()=>{this.drag=null;canvas.classList.remove('dragging');};canvas.onpointerleave=()=>{this.hover=null;this.draw();};
    canvas.onkeydown=e=>{if(e.key==='ArrowLeft')this.pan.x+=25;else if(e.key==='ArrowRight')this.pan.x-=25;else if(e.key==='ArrowUp')this.pan.y+=25;else if(e.key==='ArrowDown')this.pan.y-=25;else if(e.key==='+'||e.key==='=')this.zoom=Math.min(3,this.zoom*1.2);else if(e.key==='-')this.zoom=Math.max(.6,this.zoom/1.2);else if(e.key==='Home'){this.zoom=1;this.pan={x:0,y:0};}else return;e.preventDefault();this.draw();};
    canvas.onwheel=e=>{if(!e.ctrlKey&&!e.metaKey)return;e.preventDefault();this.zoom=Math.max(.6,Math.min(3,this.zoom*(e.deltaY<0?1.1:1/1.1)));this.draw();};
    this.onkeydown=e=>{if(!this.expanded)return;if(e.key==='Escape'){e.preventDefault();this.expand();}else if(e.key==='Tab'){const list=[...this.querySelectorAll('button:not([disabled]),input:not([disabled]),canvas')],first=list[0],last=list.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}}};
    this.resizeObserver=new ResizeObserver(()=>this.draw());this.resizeObserver.observe(canvas.parentElement);
  }
  disconnectedCallback(){this.resizeObserver?.disconnect();}
  update(d){this.canvas.setAttribute('aria-label',(d.origin==='simulated'?'SIMULATED MESH':'OBSERVED MESH')+'. Interactive agent mesh; use the seat selector for keyboard access, arrow keys to pan, plus/minus to zoom, and Home to fit.');setText(this.$('#meshLabel'),d.label);setText(this.$('#graphStatus'),d.summary);this.$('#trace').disabled=!d.linksAvailable;this.draw();}
  expand(){
    this.expanded=!this.expanded;this.classList.toggle('full',this.expanded);setText(this.$('#expand'),this.expanded?'Close':'Expand');this.$('#expand').setAttribute('aria-expanded',String(this.expanded));
    for(const el of document.querySelectorAll('.top,.toolbar,.kpis,.utility,.source-note,.left-rail,.right-rail,.bottom,.notice'))el.inert=this.expanded;
    if(this.expanded){this.priorFocus=document.activeElement;this.setAttribute('role','dialog');this.setAttribute('aria-modal','true');this.setAttribute('aria-label','Expanded fleet constellation');this.$('#expand').focus();}
    else{this.removeAttribute('role');this.removeAttribute('aria-modal');this.removeAttribute('aria-label');this.priorFocus?.focus();}
    requestAnimationFrame(()=>this.draw());
  }
  positions(w,h){
    const d=this.data;this.points=new Map();if(!d?.teams.length)return;
    const four=d.teams.length===4,columns=Math.ceil(Math.sqrt(d.teams.length)),rows=Math.ceil(d.teams.length/columns),contentHeight=Math.max(100,h-MESH_INSET.top-MESH_INSET.bottom),centerY=MESH_INSET.top+contentHeight/2;
    for(let ti=0;ti<d.teams.length;ti++){
      const team=d.teams[ti],list=d.roster.filter(r=>r.team===team.id),x=four?w/2+(ti%2?w*.28:-w*.28):w/columns*(ti%columns+.5),y=four?centerY+(ti>1?contentHeight*.27:-contentHeight*.27):MESH_INSET.top+contentHeight/rows*(Math.floor(ti/columns)+.5),rad=four?Math.min(w*.205,contentHeight*.215):Math.min(w/columns*.35,contentHeight/rows*.36);
      const leadIndex=list.findIndex(r=>r.lead),ordered=leadIndex<0?list:[list[leadIndex],...list.filter((_,i)=>i!==leadIndex)];
      for(let j=0;j<ordered.length;j++){
        const seat=ordered[j],lead=seat.lead;let px=x,py=y;
        if(!lead){const k=leadIndex>=0?j-1:j;
          if(this.layout==='grid'){const cols=Math.min(8,Math.ceil(Math.sqrt(Math.max(1,list.length))*1.35)),step=rad*.235;px=x+(k%cols-(cols-1)/2)*step;py=y+(Math.floor(k/cols)+.8)*step-rad*.35;}
          else{const count=ordered.length-(leadIndex>=0?1:0),inner=Math.min(10,Math.ceil(count/3)),first=k<inner,n=first?inner:Math.max(1,count-inner),index=first?k:k-inner,angle=2*Math.PI*index/n-Math.PI/2+ti*.25,rr=rad*(count<=10?.7:first?.52:.91);px=x+Math.cos(angle)*rr;py=y+Math.sin(angle)*rr;}
        }
        this.points.set(seat.id,{x:px,y:py,team:team.id,color:team.color,lead,label:seat.label,center:{x,y},rad});
      }
    }
  }
  draw(){
    const d=this.data;if(!d||!this.ctx)return;const canvas=this.canvas,r=canvas.getBoundingClientRect(),w=r.width,h=r.height;if(!w||!h)return;
    const density=Math.min(devicePixelRatio||1,2);if(canvas.width!==Math.round(w*density)||canvas.height!==Math.round(h*density)){canvas.width=Math.round(w*density);canvas.height=Math.round(h*density);}
    const ctx=this.ctx;ctx.setTransform(density,0,0,density,0,0);this.positions(w,h);const cx=w/2,cy=h/2,sceneY=MESH_INSET.top+Math.max(100,h-MESH_INSET.top-MESH_INSET.bottom)/2;ctx.clearRect(0,0,w,h);ctx.save();ctx.translate(cx+this.pan.x,cy+this.pan.y);ctx.scale(this.zoom,this.zoom);ctx.translate(-cx,-cy);ctx.lineWidth=.6;ctx.strokeStyle='#1b3644';
    for(let x=0;x<w;x+=28){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();}for(let y=0;y<h;y+=28){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke();}
    ctx.strokeStyle='#244e60';ctx.setLineDash([2,7]);for(let radius=35;radius<Math.min(w,h)*.53;radius+=48){ctx.beginPath();ctx.arc(cx,sceneY,radius,0,Math.PI*2);ctx.stroke();}ctx.setLineDash([]);
    for(const team of d.teams){const p=[...this.points.values()].find(p=>p.team===team.id);if(!p)continue;ctx.strokeStyle=colorAlpha(team.color,.17);ctx.setLineDash([4,7]);ctx.beginPath();ctx.arc(p.center.x,p.center.y,p.rad,0,Math.PI*2);ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=colorAlpha(team.color,.8);ctx.font='600 10px monospace';ctx.textAlign='center';ctx.fillText(team.name.toUpperCase(),p.center.x,Math.max(MESH_INSET.top-10,p.center.y-p.rad-10));}
    let edgeN=0,anim=0;
    for(const edge of d.links||[]){if(!d.visible.has(edge.from)||!d.visible.has(edge.to)||(this.trace&&edge.from!==d.selected&&edge.to!==d.selected))continue;const p=this.points.get(edge.from),q=this.points.get(edge.to);if(!p||!q)continue;ctx.strokeStyle=colorAlpha(p.color,edge.alpha??.16);ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke();edgeN++;}
    // Only adapter-provided dispatch records can produce a streak. There is no synthetic fallback.
    for(const event of d.messages||[]){const age=d.time-event.at;if(age<0||age>2200||!d.visible.has(event.from)||!d.visible.has(event.to)||(this.trace&&event.from!==d.selected&&event.to!==d.selected))continue;const p=this.points.get(event.from),q=this.points.get(event.to);if(!p||!q)continue;const f=d.motion?Math.min(1,age/1100):.65,x=p.x+(q.x-p.x)*f,y=p.y+(q.y-p.y)*f;ctx.strokeStyle=colorAlpha(p.color,Math.max(.12,.7-age/3500));ctx.lineWidth=1.2;ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(q.x,q.y);ctx.stroke();ctx.beginPath();ctx.moveTo(p.x+(q.x-p.x)*Math.max(0,f-.13),p.y+(q.y-p.y)*Math.max(0,f-.13));ctx.lineTo(x,y);ctx.lineWidth=2.1;ctx.strokeStyle=p.color;ctx.stroke();ctx.fillStyle='#e8ffff';ctx.beginPath();ctx.arc(x,y,2.2,0,Math.PI*2);ctx.fill();anim++;}
    ctx.lineWidth=1;
    for(const [id,p] of this.points){const a=d.agents.get(id)||{state:'unobserved',observed:false},show=d.visible.has(id),active=a.state,rad=p.lead?8.5:4.4,tone=d.tones[active]??.35,alpha=show?tone:.065,known=a.observed!==false;
      if(show&&known&&!['idle','offline','unknown','unobserved'].includes(active)){const glow=ctx.createRadialGradient(p.x,p.y,rad*.4,p.x,p.y,rad*3);glow.addColorStop(0,colorAlpha(p.color,.26));glow.addColorStop(1,colorAlpha(p.color,0));ctx.fillStyle=glow;ctx.beginPath();ctx.arc(p.x,p.y,rad*3,0,Math.PI*2);ctx.fill();}
      ctx.fillStyle=colorAlpha(p.color,known?alpha:.08);ctx.beginPath();if(p.lead){for(let i=0;i<6;i++){const angle=Math.PI/3*i-Math.PI/2,x=p.x+Math.cos(angle)*rad,y=p.y+Math.sin(angle)*rad;i?ctx.lineTo(x,y):ctx.moveTo(x,y);}ctx.closePath();}else ctx.arc(p.x,p.y,rad,0,Math.PI*2);ctx.fill();
      if(show){ctx.strokeStyle=colorAlpha(p.color,known?.9:.68);ctx.stroke();if(known){ctx.font=(p.lead?10:7)+'px monospace';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=active==='idle'?'#b7c7d0':'#061019';ctx.fillText(p.lead&&d.origin==='simulated'?'L':d.glyphs[active]||'?',p.x,p.y+.3);}
        if(d.incidents?.has(id)||a.needsInput){ctx.strokeStyle=d.origin==='simulated'?'#ff637e':'#ffc47b';ctx.lineWidth=1.7;ctx.beginPath();ctx.arc(p.x,p.y,rad+4,0,Math.PI*2);ctx.stroke();ctx.lineWidth=1;}
        const age=d.time-(a.lastPulse??-Infinity);if(d.motion&&age>=0&&age<1000){ctx.strokeStyle=colorAlpha(p.color,(1-age/1000)*.7);ctx.beginPath();ctx.arc(p.x,p.y,rad+3+age*.014,0,Math.PI*2);ctx.stroke();}
        if(id===d.selected||id===this.hover){ctx.strokeStyle='#fff';ctx.lineWidth=1.6;ctx.beginPath();ctx.arc(p.x,p.y,rad+6,0,Math.PI*2);ctx.stroke();ctx.lineWidth=1;ctx.fillStyle='#e5f6ff';ctx.font='10px monospace';ctx.textBaseline='alphabetic';ctx.textAlign='center';ctx.fillText(p.label,p.x,p.y+rad+17);}
      }
    }
    ctx.fillStyle='#93e1df';ctx.font='600 10px monospace';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(d.centerTitle||'',cx,sceneY-7);ctx.fillStyle='#698a9a';ctx.font='9px monospace';ctx.fillText(d.centerSubtitle||'',cx,sceneY+8);ctx.restore();setText(this.$('#edgeCount'),d.linksAvailable?edgeN+' LINKS / '+anim+' SIGNALS':'MESSAGE LINKS UNAVAILABLE');
  }
  hit(event){if(!this.data)return null;const r=this.canvas.getBoundingClientRect(),x=(event.clientX-r.left-r.width/2-this.pan.x)/this.zoom+r.width/2,y=(event.clientY-r.top-r.height/2-this.pan.y)/this.zoom+r.height/2;let best=null,d=12;for(const [id,p] of this.points){const delta=Math.hypot(p.x-x,p.y-y);if(delta<d&&this.data.visible.has(id)){d=delta;best=id;}}return best;}
}
class SentinelTraffic extends SentinelElement {
  mount(){this.innerHTML=head('05 / Traffic · trailing minute','<span class="tag">5s bins</span>')+'<div class="pad"><div id="trafficChart"></div><div class="chartlegend"><span style="color:#64e9e0">● Sent</span><span style="color:#7f9fe8">● Delivered</span></div><div class="traffic-summary small muted"></div><p class="unavailable-note"></p></div>';}
  update(d){
    setText(this.$('h2'),d.title||'05 / Traffic · trailing minute');setText(this.$('.tag'),d.tag||'5s bins');setText(this.$('.traffic-summary'),d.summary||'');
    this.$('.chartlegend').innerHTML='<span style="color:#64e9e0">● '+esc(d.seriesLabels?.[0]||'Sent')+'</span><span style="color:#7f9fe8">● '+esc(d.seriesLabels?.[1]||'Delivered')+'</span>';
    if(!d.available){this.$('#trafficChart').innerHTML='<div class="chart-empty" role="img" aria-label="'+esc(d.emptyLabel||'Message dispatch and delivery unavailable')+'">—<br>'+esc(d.emptyTitle||'No directed transport evidence')+'</div>';setText(this.$('.unavailable-note'),d.note);return;}
    const max=Math.max(5,...d.bins.flat()),x=i=>28+i*26.5,y=v=>92-v/max*70,paths=[0,1].map(j=>d.bins.map((b,i)=>(i?'L':'M')+x(i)+','+y(b[j])).join(' '));
    this.$('#trafficChart').innerHTML='<svg id="traffic" class="chart" viewBox="0 0 340 110" role="img" aria-label="'+esc(d.ariaLabel||'Message dispatch and delivery chart')+'"><path d="M28 22H330 M28 57H330 M28 92H330" stroke="#263d49" stroke-dasharray="3 4" fill="none"/><text x="0" y="25" fill="#8397a8" font-size="10">'+max+'</text><text x="10" y="95" fill="#8397a8" font-size="10">0</text><path d="'+paths[0]+' L'+x(11)+',92 L28,92 Z" fill="#64e9e0" opacity=".08"/><path d="'+paths[1]+'" fill="none" stroke="#7f9fe8" stroke-width="1.8"/><path d="'+paths[0]+'" fill="none" stroke="#64e9e0" stroke-width="2"/><text x="28" y="107" fill="#8397a8" font-size="9">'+esc(d.startLabel||'−60s')+'</text><text x="295" y="107" fill="#8397a8" font-size="9">'+esc(d.endLabel||'now')+'</text></svg>';setText(this.$('.unavailable-note'),d.note||'');
  }
}
class SentinelActivity extends SentinelElement {
  mount(){this.innerHTML=head('06 / Activity mix','<span class="tag">VISIBLE</span>')+'<div class="pad bars"></div><p class="pad unavailable-note"></p>';}
  update(d){this.$('.bars').innerHTML=d.rows.map(row=>'<div class="barrow"><span>'+esc(row.label)+'</span><div class="bar"><div style="width:'+(d.total?row.value/d.total*100:0)+'%;background:'+(row.color||'#64e9e0')+'"></div></div><span>'+esc(row.value)+'</span></div>').join('');setText(this.$('.unavailable-note'),d.note||'');}
}
class SentinelComparison extends SentinelElement {
  mount(){this.innerHTML=head('07 / Time comparison','<button id="compare" class="mini">Compare last 2</button>')+'<div class="pad"><div id="bookmarks" class="bookmarks small muted"></div><div id="comparison" class="compare muted" style="margin-top:9px"></div></div>';this.$('#compare').onclick=()=>emit(this,'comparison-control',{action:'compare'});this.$('#bookmarks').onclick=e=>{const button=e.target.closest('[data-mark]');if(button)emit(this,'comparison-control',{action:'seek',value:Number(button.dataset.mark)});};}
  update(d){const focus=focusKey();this.$('#bookmarks').innerHTML=d.marks.map((mark,i)=>'<button data-mark="'+esc(mark.value)+'" data-focus-key="mark:'+esc(i)+'" '+(d.disabled?'disabled':'')+'>'+esc(mark.label)+'</button>').join('')||'Mark two moments to compare.';this.$('#compare').disabled=d.marks.length<2||!!d.disabled;this.$('#comparison').innerHTML=(d.lines||[]).map(esc).join('<br>');if(focus?.startsWith('mark:'))restoreFocus(focus);}
}
class SentinelMatrix extends SentinelElement {
  mount(){this.innerHTML=head('08 / Cross-pod traffic matrix','<span class="tag">TRAILING 60S</span>')+'<div class="pad matrix"></div><p class="pad unavailable-note"></p>';}
  update(d){setText(this.$('.tag'),d.tag||'TRAILING 60S');const max=d.available?Math.max(1,...d.values.flat()):1,n=d.teams.length;this.$('.matrix').style.gridTemplateColumns='repeat('+(n+1)+',1fr)';this.$('.matrix').innerHTML='<div class="matrixcell muted">TX/RX</div>'+d.teams.map(t=>'<div class="matrixcell" style="color:'+t.color+'">'+esc(t.name.slice(0,3).toUpperCase())+'</div>').join('')+d.teams.map((t,i)=>'<div class="matrixcell" style="color:'+t.color+'">'+esc(t.name.slice(0,3).toUpperCase())+'</div>'+d.teams.map((to,j)=>'<div class="matrixcell" title="'+esc(t.name+' → '+to.name+': '+(d.available?d.values[i][j]+' messages':'unavailable'))+'" style="background:'+colorAlpha(t.color,d.available?.06+d.values[i][j]/max*.45:.04)+'">'+(d.available?d.values[i][j]:'—')+'</div>').join('')).join('');setText(this.$('.unavailable-note'),d.note||'');}
}
class SentinelMissions extends SentinelElement {
  mount(){this.innerHTML=head('09 / Mission convergence','<span class="tag">FULL FLEET</span>')+'<div class="pad" id="missionPlot"></div><p class="pad unavailable-note"></p>';}
  update(d){
    setText(this.$('h2'),d.title||'09 / Mission convergence');setText(this.$('.tag'),d.tag||'FULL FLEET');
    if(d.coverage){this.$('#missionPlot').innerHTML='<dl class="mission-coverage"><dt>Declared</dt><dd>'+esc(d.coverage.declared)+'</dd><dt>Indexed</dt><dd>'+esc(d.coverage.indexed??'—')+'</dd><dt>Acceptance</dt><dd>Unavailable</dd></dl>';setText(this.$('.unavailable-note'),d.note||'Authored status is not acceptance.');return;}
    if(!d.available){this.$('#missionPlot').innerHTML='<div class="chart-empty" role="img" aria-label="Mission acceptance evidence unavailable">—<br>'+esc(d.emptyTitle||'Mission and build outcomes unavailable')+'</div>';setText(this.$('.unavailable-note'),d.note);return;}
    let progress=0;const path=['M28,90'];for(const at of d.accepted){const x=28+at/Math.max(1,d.duration)*302,y=90-progress/d.total*70;progress++;path.push('L'+x+','+y,'L'+x+','+(90-progress/d.total*70));}path.push('L'+(28+d.time/Math.max(1,d.duration)*302)+','+(90-progress/d.total*70));
    this.$('#missionPlot').innerHTML='<svg id="missionChart" class="chart" viewBox="0 0 340 110" role="img" aria-label="Cumulative accepted missions"><path d="M28 20H330 M28 55H330 M28 90H330" stroke="#263d49" stroke-dasharray="3 4" fill="none"/><text x="0" y="23" fill="#8397a8" font-size="10">'+d.total+'</text><text x="10" y="94" fill="#8397a8" font-size="10">0</text><path d="'+path.join(' ')+'" stroke="#49e7ad" stroke-width="2" fill="none"/><text x="28" y="106" fill="#8397a8" font-size="9">00:00</text><text x="300" y="106" fill="#8397a8" font-size="9">'+esc(d.endLabel)+'</text></svg>';setText(this.$('.unavailable-note'),d.note||'');}
}
class SentinelCoverage extends SentinelElement {
  mount(){this.innerHTML=head('Observation coverage','<span class="tag" title="Running and needs-input counts include known samples only">PARTIAL</span>')+'<div class="pad"><dl class="coverage-list"></dl><p class="hint"></p><div class="unmapped-list"></div></div>';this.$('.unmapped-list').onclick=e=>{const row=e.target.closest('[data-node]');if(row)emit(this,'seat-select',{id:row.dataset.node});};}
  update(d){const focus=focusKey();this.$('dl').innerHTML=d.fields.map(row=>'<dt>'+esc(row.label)+'</dt><dd>'+esc(row.value)+'</dd>').join('');setText(this.$('.hint'),d.note);this.$('.unmapped-list').innerHTML=(d.unmapped||[]).map(row=>'<button data-node="'+esc(row.id)+'" data-focus-key="unmapped:'+esc(row.id)+'">'+esc(row.label)+'</button>').join('');if(focus?.startsWith('unmapped:'))restoreFocus(focus);}
}
class SentinelAnalytics extends SentinelElement {
  mount(){this.innerHTML='<section class="bottom analytics-grid" aria-label="Fleet analytics"><sentinel-traffic-chart class="panel"></sentinel-traffic-chart><sentinel-activity-mix class="panel"></sentinel-activity-mix><sentinel-comparison class="panel"></sentinel-comparison><sentinel-traffic-matrix class="panel"></sentinel-traffic-matrix><sentinel-mission-chart class="panel"></sentinel-mission-chart><sentinel-incident-radar class="panel"></sentinel-incident-radar>'+(this.getAttribute('mode')==='observed'?'<sentinel-coverage class="panel"></sentinel-coverage>':'')+'</section>';}

}
for(const [name,Constructor] of Object.entries({'sentinel-shell':SentinelShell,'sentinel-kpi-strip':SentinelKpis,'sentinel-pod-rail':SentinelPodRail,'sentinel-legend':SentinelLegend,'sentinel-scope-filter':SentinelScope,'sentinel-constellation':SentinelConstellation,'sentinel-inspector':SentinelInspector,'sentinel-event-stream':SentinelEvents,'sentinel-incident-radar':SentinelIncidents,'sentinel-time-machine':SentinelTimeline,'sentinel-traffic-chart':SentinelTraffic,'sentinel-activity-mix':SentinelActivity,'sentinel-comparison':SentinelComparison,'sentinel-traffic-matrix':SentinelMatrix,'sentinel-mission-chart':SentinelMissions,'sentinel-coverage':SentinelCoverage,'sentinel-analytics':SentinelAnalytics}))customElements.define(name,Constructor);
export function components(root=document){
  const q=name=>root.querySelector(name);
  return {shell:q('sentinel-shell'),kpis:q('sentinel-kpi-strip'),pods:q('sentinel-pod-rail'),legend:q('sentinel-legend'),scope:q('sentinel-scope-filter'),mesh:q('sentinel-constellation'),inspector:q('sentinel-inspector'),events:q('sentinel-event-stream'),incidents:q('sentinel-incident-radar'),timeline:q('sentinel-time-machine'),traffic:q('sentinel-traffic-chart'),activity:q('sentinel-activity-mix'),comparison:q('sentinel-comparison'),matrix:q('sentinel-traffic-matrix'),missions:q('sentinel-mission-chart'),coverage:q('sentinel-coverage')};
}
