import {schema, freshExample, initialValue, pointer, validateManifest} from './model.js';

const labels = {
  schema_version:'Schema version', project_id:'Project ID', title:'Project title', summary:'Summary',
  teams:'Teams', id:'ID', label:'Display label', lead:'Lead seat', pilot_seats:'Pilot seats',
  roster:'Fleet registry', missions:'Mission registry', briefs:'Briefs directory', guidance:'Guidance file',
  context_dirs:'Context directories', source_repositories:'Source repositories', url:'Repository URL', path:'Snapshot path', kind:'Source kind',
  policy:'Preparation policy', max_seats:'Maximum seats', initial_seats:'Initial seats', permission_policy:'Permission policy',
  approval_required:'Approval required', live_execution_allowed:'Live execution allowed', require_clean_repo:'Require a clean repository',
  sentinel:'Sentinel settings', enabled:'Enabled', ttl_seconds:'Freshness window (seconds)', default_port:'Receiver port',
  exporter_commit:'Pinned exporter commit', start:'Read starting point', poll_ms:'Reconciliation interval (ms)',
  seat_poll_ms:'Seat sampling interval (ms)', pseudonymize_seats:'Pseudonymize seats',
};
const descriptions = {
  project_id:'Lowercase identifier used in preparation output and branch names.',
  summary:'Describe the pilot’s purpose and intended result.',
  teams:'Define team IDs, their lead and the seats used for the initial pilot. The fleet registry must declare each team.seat identity.',
  lead:'Use one of this team’s pilot seat names, without the team prefix.',
  pilot_seats:'Unique seat names within this team. The total across teams must equal Initial seats.',
  roster:'Path to the fleet JSON file, relative to project.json.',
  missions:'Path to the mission JSON file, relative to project.json.',
  briefs:'Relative directory containing a Markdown brief for every mission.',
  guidance:'Relative path to project invariants and working guidance.',
  context_dirs:'Relative directories copied into preparation output. Their existence is checked by the CLI.',
  source_repositories:'Declarations only. Preparation does not clone or fetch repositories.',
  max_seats:'Upper bound for the full fleet. The browser cannot count rows in your fleet registry.',
  initial_seats:'Must equal the sum of the pilot seat entries across all teams.',
  ttl_seconds:'Age after which retained observation becomes stale; it does not prove an agent stopped.',
  default_port:'A proposed local receiver port; this form does not check availability or open a listener.',
  start:'Latest starts with new evidence; retained requests the supported retained window.',
  poll_ms:'Exporter reconciliation interval; 5000 ms is the fictional example’s five-second setting.',
  seat_poll_ms:'Interval for bounded seat evidence sampling.',
  pseudonymize_seats:'Keep exporter seat labels pseudonymous where supported.',
};
const groups = [
  ['Identity', ['schema_version','project_id','title','summary']],
  ['Teams and pilot seats', ['teams']],
  ['Project files', ['roster','missions','briefs','guidance','context_dirs']],
  ['Source declarations', ['source_repositories']],
  ['Preparation policy', ['policy']],
  ['Sentinel settings', ['sentinel']],
];
const text = (tag, value, className) => {const el=document.createElement(tag); el.textContent=value; if(className) el.className=className; return el;};
const button = (label, handler, className='pg-button') => {const el=text('button',label,className); el.type='button'; el.addEventListener('click',handler); return el;};
const title = key => labels[key] || key.replaceAll('_',' ').replace(/^./, value => value.toUpperCase());
const idFor = parts => 'pg-field-' + parts.map(String).join('-');

export function mountGenerator(host) {
  let state=freshExample();
  let result=validateManifest(state);
  const controls=new Map();
  const sections=new Map();
  host.classList.add('project-generator');
  host.replaceChildren();
  const heading=text('div','', 'pg-heading');
  heading.append(text('p',`LOCAL ONLY · SCHEMA ${schema.properties.schema_version.const}`,'pg-eyebrow'),text('h3','Build your project manifest'),text('p','Edit the fictional example, review validation, then copy or download project.json. Your values stay in this page; nothing is saved between visits.'));
  const boundary=text('p','Schema and local preparation rules are checked here. File existence, fleet identities, mission dependencies, clean Git state and service readiness require the CLI. This page starts no processes and retrieves no repository data.','pg-boundary');
  const schemaLink=document.createElement('a');
  schemaLink.href=host.dataset.schema; schemaLink.textContent='View the canonical JSON Schema';
  const status=text('p','', 'pg-validation-status'); status.setAttribute('role','status'); status.setAttribute('aria-live','polite');
  const form=document.createElement('form');form.noValidate=true;form.addEventListener('submit',event=>{event.preventDefault(); reviewErrors();});
  const nav=text('nav','', 'pg-sections');nav.setAttribute('aria-label','Manifest sections');
  const errors=text('section','', 'pg-errors');errors.id='pg-errors';errors.tabIndex=-1; errors.setAttribute('aria-label','Manifest validation issues');
  const output=text('section','', 'pg-output');
  output.append(text('h3','Review and export'));
  const outputLabel=text('label','Generated project.json');outputLabel.htmlFor='pg-json';
  const preview=document.createElement('textarea');preview.id='pg-json';preview.readOnly=true;preview.spellcheck=false;preview.rows=12;preview.setAttribute('aria-describedby','pg-export-limits');
  const limits=text('p','After saving, run: sentinel-project validate path/to/project.json. Keep the referenced fleet, missions, briefs, guidance and context beside the manifest.','pg-hint');limits.id='pg-export-limits';
  const actions=text('div','', 'pg-actions');
  const actionStatus=text('p','', 'pg-action-status');actionStatus.setAttribute('role','status');actionStatus.setAttribute('aria-live','polite');
  const copy=button('Copy JSON',async()=>{
    if(!refresh().valid)return;
    const serialized=preview.value;
    try {await navigator.clipboard.writeText(serialized);actionStatus.textContent='Copied project.json to the clipboard.';}
    catch {preview.focus();preview.select();actionStatus.textContent='Clipboard access was unavailable. JSON is selected; use your browser’s Copy command.';}
  },'pg-button pg-primary');
  const download=button('Download JSON',()=>{
    if(!refresh().valid)return;
    const url=URL.createObjectURL(new Blob([preview.value],{type:'application/json;charset=utf-8'}));
    const link=document.createElement('a');link.href=url;link.download='project.json';link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    actionStatus.textContent='Downloaded project.json. Next, run CLI validation with the referenced files.';
  },'pg-button pg-primary');
  actions.append(button('Review validation',reviewErrors),copy,download);
  const reset=button('Reset fictional example',()=>{
    if(!confirm('Replace the current form values with the fictional Orbit example?'))return;
    state=freshExample();renderSections();refresh();actionStatus.textContent='Fictional Orbit example restored. Nothing was saved.';
    controls.get('/project_id')?.focus();
  });
  output.append(outputLabel,preview,actions,actionStatus,limits,reset);
  host.append(heading,boundary,schemaLink,status,nav,form,errors,output);

  function get(parts) {return parts.reduce((value,key)=>value[key],state);}
  function set(parts,value) {let target=state; for(const key of parts.slice(0,-1))target=target[key];target[parts.at(-1)]=value;actionStatus.textContent='';refresh();}
  function focusPath(path) {
    let target=controls.get(path) || [...controls].find(([key])=>key.startsWith(path+'/'))?.[1];
    while(!target && path.includes('/')) {path=path.slice(0,path.lastIndexOf('/'));target=controls.get(path);}
    if(!target)target=errors;
    for(let node=target.parentElement;node && node!==host;node=node.parentElement)if(node.tagName==='DETAILS')node.open=true;
    target.focus();target.scrollIntoView({block:'center',behavior:'auto'});
  }
  function reviewErrors() {refresh(); if(result.valid){actionStatus.textContent='Schema and local rules pass. CLI validation is still required before preparation.';copy.focus();}else{errors.focus();errors.scrollIntoView({block:'center'});}}
  function constraints(rule) {
    if(Object.hasOwn(rule,'const'))return `Fixed by the schema: ${JSON.stringify(rule.const)}.`;
    const hints=[];
    if(rule.type)hints.push(rule.type);
    if(rule.minimum!==undefined)hints.push(`minimum ${rule.minimum}`);
    if(rule.maximum!==undefined)hints.push(`maximum ${rule.maximum}`);
    if(rule.minLength!==undefined)hints.push(`at least ${rule.minLength} character${rule.minLength===1?'':'s'}`);
    if(rule.maxLength!==undefined)hints.push(`at most ${rule.maxLength} characters`);
    if(rule.pattern)hints.push(`pattern ${rule.pattern}`);
    if(rule.minItems!==undefined)hints.push(`at least ${rule.minItems} item${rule.minItems===1?'':'s'}`);
    if(rule.maxItems!==undefined)hints.push(`at most ${rule.maxItems} items`);
    if(rule.uniqueItems)hints.push('unique items');
    return hints.join(' · ');
  }
  function field(rule,parts,key) {
    const value=get(parts), path=pointer(parts), id=idFor(parts);
    if(rule.oneOf) {
      const wrapper=text('fieldset','', 'pg-variant');wrapper.append(text('legend','Source type'));
      const label=text('label','Declaration type');label.htmlFor=id;
      const select=document.createElement('select');select.id=id;select.dataset.path=path+'/kind';
      rule.oneOf.forEach((choice,index)=>{const opt=text('option',title(choice.properties.kind.const));opt.value=String(index);select.append(opt);});
      select.value=String(Math.max(0,rule.oneOf.findIndex(choice=>choice.properties.kind.const===value.kind)));
      select.addEventListener('change',()=>{const previousID=value.id;set(parts,initialValue(rule.oneOf[Number(select.value)]));get(parts).id=previousID;renderSections();refresh();controls.get(path+'/kind')?.focus();});
      controls.set(path+'/kind',select);wrapper.append(label,select,field(rule.oneOf[Number(select.value)],parts,key));return wrapper;
    }
    if(rule.type==='object') {
      const wrapper=text('fieldset','', 'pg-object');wrapper.append(text('legend',title(key)));
      for(const [name,child] of Object.entries(rule.properties)) {
        // The oneOf selector already renders the branch discriminator.
        if(name==='kind' && parts[0]==='source_repositories')continue;
        wrapper.append(field(child,[...parts,name],name));
      }
      return wrapper;
    }
    if(rule.type==='array') {
      const wrapper=text('fieldset','', 'pg-array');wrapper.append(text('legend',title(key)));
      wrapper.append(text('p',[descriptions[key],constraints(rule)].filter(Boolean).join(' '),'pg-hint'));
      value.forEach((_item,index)=>{
        const row=text('div','', 'pg-array-item');row.append(text('p',`${title(key)} · ${index+1}`,'pg-item-label'));
        row.append(field(rule.items,[...parts,index],key));
        row.append(button(`Remove ${title(key).toLowerCase()} item ${index+1}`,()=>{get(parts).splice(index,1);renderSections();refresh();controls.get(path)?.focus();},'pg-button pg-remove'));
        wrapper.append(row);
      });
      if(!value.length)wrapper.append(text('p',rule.minItems?'No entries. Add the required item'+(rule.minItems>1?'s':'')+' to make this list valid.':'No entries. This list may remain empty.','pg-hint'));
      const add=button(`Add ${title(key).toLowerCase()} item`,()=>{get(parts).push(initialValue(rule.items));renderSections();refresh();focusPath(pointer([...parts,get(parts).length-1]));});
      add.id=id;add.dataset.path=path;add.disabled=rule.maxItems!==undefined && value.length>=rule.maxItems;
      controls.set(path,add);wrapper.append(add);return wrapper;
    }
    const row=text('div','', 'pg-field');
    const label=text('label',title(key));label.htmlFor=id;
    const hint=text('p',[descriptions[key],constraints(rule)].filter(Boolean).join(' '),'pg-hint');hint.id=id+'-hint';
    const issue=text('p','', 'pg-field-error');issue.id=id+'-error';
    let input;
    if(rule.enum || (rule.type==='boolean' && !Object.hasOwn(rule,'const'))) {
      input=document.createElement('select');
      for(const choice of rule.enum || [true,false]){const option=text('option',typeof choice==='boolean'?(choice?'Yes':'No'):String(choice));option.value=String(choice);input.append(option);}
      input.value=String(value);
      input.addEventListener('change',()=>set(parts,rule.type==='boolean'?input.value==='true':input.value));
    } else {
      input=document.createElement(key==='summary'?'textarea':'input');
      if(input.tagName==='INPUT')input.type=rule.type==='integer'?'number':'text';
      if(rule.type==='integer') {input.min=rule.minimum??'';input.max=rule.maximum??'';input.step='1';}
      input.value=String(value ?? '');input.spellcheck=false;input.autocomplete='off';
      if(Object.hasOwn(rule,'const'))input.readOnly=true;
      else input.addEventListener('input',()=>set(parts,rule.type==='integer'?(input.value===''?null:Number(input.value)):input.value));
    }
    input.id=id;input.dataset.path=path;input.setAttribute('aria-describedby',hint.id+' '+issue.id);input.setAttribute('aria-required','true');
    controls.set(path,input);row.append(label,input,hint,issue);return row;
  }
  function renderSections() {
    const opened=new Set([...sections].filter(([_name,section])=>section.open).map(([name])=>name));
    const first=sections.size===0;controls.clear();sections.clear();form.replaceChildren();nav.replaceChildren();
    const remaining=new Set(Object.keys(schema.properties));
    const allGroups=groups.map(([name,keys])=>[name,keys.filter(key=>remaining.delete(key))]);
    if(remaining.size)allGroups.push(['Additional schema fields',[...remaining]]);
    for(const [index,[name,keys]] of allGroups.entries()) {
      const section=document.createElement('details');section.className='pg-section';section.id='pg-section-'+index;
      section.open=first?index<2:opened.has(name);section.append(text('summary',`${index+1}. ${name}`));
      const content=text('div','', 'pg-section-body');for(const key of keys)content.append(field(schema.properties[key],[key],key));
      section.append(content);sections.set(name,section);form.append(section);
      const link=document.createElement('a');link.href='#'+section.id;link.textContent=name;link.addEventListener('click',event=>{event.preventDefault();section.open=true;section.querySelector('summary').focus();section.scrollIntoView({block:'start'});});nav.append(link);
    }
  }
  function refresh() {
    result=validateManifest(state);
    preview.value=JSON.stringify(state,null,2)+'\n';copy.disabled=download.disabled=!result.valid;
    status.textContent=result.valid?'Schema and local rules pass · CLI validation still required':`${result.errors.length} issue${result.errors.length===1?'':'s'} to resolve before export`;
    status.dataset.valid=String(result.valid);
    for(const [path,control] of controls) {
      const issues=result.errors.filter(error=>error.path===path);
      control.setAttribute('aria-invalid',String(issues.length>0));
      const detail=host.querySelector('#'+control.id+'-error');if(detail)detail.textContent=issues.map(error=>error.message).join('; ');
    }
    errors.hidden=result.valid;errors.replaceChildren();
    if(!result.valid) {
      errors.append(text('h4','Resolve these issues to enable export'));
      const list=document.createElement('ul');
      for(const issue of result.errors.slice(0,30)) {const item=document.createElement('li');item.append(button(`${issue.path}: ${issue.message}`,()=>focusPath(issue.path),'pg-error-link'));list.append(item);}
      errors.append(list);if(result.errors.length>30)errors.append(text('p','Showing the first 30 issues. Fix these to continue.'));
    }
    return result;
  }
  renderSections();refresh();
}
for(const host of document.querySelectorAll('[data-project-generator]'))mountGenerator(host);
