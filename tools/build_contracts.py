import json, pathlib, sys
sys.path.insert(0,str(pathlib.Path(__file__).parent));import sentinel as s
R=s.ROOT/'contracts'
def dump(n,o): (R/n).write_text(json.dumps(o,indent=2)+'\n')
def obj(props,req=None): return {'type':'object','additionalProperties':False,'properties':props,'required':list(props) if req is None else req}
def schema(n,o): dump(n,{'$schema':'https://json-schema.org/draft/2020-12/schema',**o})
def ref(n): return {'$ref':n}
def en(xs): return {'enum':sorted(xs)}
string={'type':'string'}; token={'type':'string','pattern':s.TOKEN.pattern}; dec={'type':'string','pattern':s.DEC.pattern}; integer={'type':'integer','minimum':0}; nullable=lambda x:{'anyOf':[x,{'type':'null'}]}
slug={'type':'string','pattern':s.SLUG.pattern}; seatid={'type':'string','pattern':'^[a-z][a-z0-9-]{0,62}\\.[a-z][a-z0-9-]{0,62}$'}
rosterrow=obj({'seat':seatid,'team':slug,'runtime':en(s.RUNTIME)})
config=obj({'version':{'const':'1.1.0'},'project_id':slug,'title':{'type':'string','minLength':1,'maxLength':160},'roster':{'type':'array','minItems':1,'maxItems':128,'items':rosterrow},'namespace':{**token,'maxLength':128},'ttl_seconds':{'type':'integer','minimum':10,'maximum':600},'bindings':{'type':'object','propertyNames':token,'additionalProperties':seatid,'maxProperties':128}});schema('module-config.schema.json',config)
manifest=obj({'name':{'const':'sentinel-openrig'},'version':{'const':'0.8.1a0'},'contract_version':{'const':'1.1.0'},'kind':{'const':'openrig-observability-companion'},'runtime':{'const':'python3.11+'},'source':obj({'project':{'const':'smota/openrig-telemetry'},'transport':{'const':'otlp-http-json'},'signals':{'const':['logs','metrics']},'scope_version':{'const':'1'}}),'entrypoint':{'const':'tools/sentinel.py'},'api':{'const':'contracts/openapi.json'},'skill':{'const':'plugin/skills/sentinel-monitor'},'authority':{'const':'read-only'},'local_only':{'const':True}});schema('module-manifest.schema.json',manifest)
base={'kind':en({'metric','log'}),'namespace':token,'instance':token,'observed_ns':dec,'name':string,'value':nullable(dec),'data':obj({'node_id':token,'runtime':en(s.RUNTIME),'label':string,'departure_state':en(s.QUEUE),'closure_reason':en(s.CLOSURE),'start_ns':dec,'boot_epoch':token,'transition_id':dec,'coverage':en({'retained_window','partial','unavailable'}),'prior_generation':token,'new_generation':token,'continuity':{'const':'intermediate_changes_unknown'},'occurred_ns':dec,'gap_id':dec,'gap_from':dec,'gap_through':dec,'identity_provenance':en({'transport:v1','relay:v1','claimed:v1','origin-unknown:v1','principal:v1'})},[])}
rec=obj(base);rec['allOf']=[{'if':{'properties':{'kind':{'const':'metric'}}},'then':{'properties':{'name':en(s.GAUGES|s.COUNTERS|{s.HIST})}}},{'if':{'properties':{'kind':{'const':'log'}}},'then':{'properties':{'name':en({'openrig.queue.transition','openrig.seat.tenure_change.observed','openrig.telemetry.gap','openrig.telemetry.failure'}),'value':{'type':'null'}}}}];schema('observation.schema.json',rec)
seat=obj({'node_id':token,'seat':nullable(seatid),'team':slug,'runtime':nullable(en(s.RUNTIME)),'presence':en(s.PRES),'activity':en(s.ACT),'needs_input':en({'yes','no','unknown'}),'sample_ns':dec});schema('seat-observation.schema.json',seat)
obsrow=obj({'seq':integer,**base});historyrow=obj({'seq':integer,'received_ns':dec,**base});snapshot=obj({'cursor':integer,'high_watermark':integer,'as_of_ns':dec,'mode':en({'observed','replay'}),'history_completeness':{'const':'unknown'},'ttl_seconds':integer,'seats':{'type':'array','items':seat},'recent':{'type':'array','items':obsrow},'communication_available':{'const':False}});schema('snapshot.schema.json',snapshot)
history=obj({'rows':{'type':'array','items':historyrow},'next_cursor':integer,'has_more':{'type':'boolean'}});schema('history.schema.json',history)
status=obj({'module':{'const':'sentinel-openrig'},'version':{'const':'0.8.1a0'},'project_id':slug,'title':string,'namespace':token,'record_count':integer,'cursor':integer,'last_received_ns':nullable(dec),'history_completeness':{'const':'unknown'},'bindings':integer,'scope':{'const':'local_metadata_only'}});schema('status.schema.json',status)
roster={'type':'array','items':obj({'seat':seatid,'team':slug,'runtime':en(s.RUNTIME)})};schema('roster.schema.json',roster)
api={'openapi':'3.1.0','info':{'title':'Sentinel local observation API','version':'0.8.1a0','description':'Trusted local user only. No agent control methods. OTLP/HTTP JSON subset for the existing exporter.'},'servers':[{'url':'http://127.0.0.1:8766'}],'paths':{}}
for path,name,params in [('/api/v1/status','status',[]),('/api/v1/roster','roster',[]),('/api/v1/snapshot','snapshot',['at']),('/api/v1/history','history',['after','limit'])]:
 api['paths'][path]={'get':{'operationId':name,'parameters':[{'name':p,'in':'query','schema':{'type':'integer','minimum':1 if p=='limit' else 0,**({'maximum':500} if p=='limit' else {})}} for p in params],'responses':{'200':{'description':'Observed metadata','content':{'application/json':{'schema':ref(name+'.schema.json')}}},'400':{'description':'Invalid cursor/query'},'403':{'description':'Non-local request'},'503':{'description':'Journal unavailable'}}}}
for sig,key in [('logs','resourceLogs'),('metrics','resourceMetrics')]: api['paths']['/v1/'+sig]={'post':{'operationId':'ingest'+sig.title(),'description':'Exporter scope v1; supported fields allowlisted, max 2 MiB. Atomic durable acknowledgement. Not a general OTLP receiver.','requestBody':{'required':True,'content':{'application/json':{'schema':{'type':'object','required':[key],'properties':{key:{'type':'array','items':{'type':'object'}}}}}}},'responses':{'200':{'description':'Accepted or exact normalized duplicates'},'400':{'description':'Invalid or unsupported batch'},'403':{'description':'Local exporter only'},'413':{'description':'Too large'},'415':{'description':'Unsupported encoding'},'503':{'description':'Journal unavailable'}}}}
dump('openapi.json',api)
# Optional independent evidence domains; legacy schemas above remain byte-compatible.
import evidence_sources as es
epoch_id={'type':'string','pattern':'^[a-f0-9]{32}$'}
safe_revision={'type':'integer','minimum':0,'maximum':s.MAX_SAFE}
source_digest={'type':'string','pattern':'^[a-f0-9]{64}$'}
# Current receiver facts only. This contract does not collect an owner witness
# or join native-wrapper boot identity to ordinary gauge samples.
binding_sample=lambda labels,one_hot:obj({'seq':{**safe_revision,'minimum':1},'received_ns':dec,'observed_ns':dec,
 'instance':token,'label':en(labels),'value':nullable(en({'0','1'}) if one_hot else dec),'runtime':nullable(en(s.RUNTIME)),
 'received_under_current_config':{'type':'boolean'}})
def binding_field(values,labels,maximum):
 sample=binding_sample(labels,maximum>1)
 return obj({'value':en(values),
  'reason':en({'no_sample','fresh','stale','future_at_read','null_value','ambiguous','future_at_receipt'}),
  'support_freshness':en({'no_sample','fresh','stale','future'}),'source_ns':nullable(dec),
  'support':{'type':'array','maxItems':maximum,'items':sample},'blocker':nullable(sample),
  'suppressed_by_presence':{'type':'boolean'}})
binding_fields=obj({'presence':binding_field(s.PRES,s.PRES,5),
 'activity':binding_field(s.ACT,s.ACT,4),'needs_input':binding_field({'yes','no','unknown'},[None],1)})
binding_config=obj({'schema_version':{'const':'1.1.0'},'generation':safe_revision,'digest':source_digest,
 'effective_from_seq':safe_revision,'origin':en({'startup_baseline','receiver_migration'}),
 'operation_id':nullable({'type':'string','pattern':'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'}),
 'ttl_seconds':{'type':'integer','minimum':10,'maximum':600}})
binding_config['allOf']=[{'if':{'properties':{'generation':{'const':0}}},
 'then':{'properties':{'effective_from_seq':{'const':0},'origin':{'const':'startup_baseline'},'operation_id':{'type':'null'}}},
 'else':{'properties':{'effective_from_seq':{'minimum':1},'origin':{'const':'receiver_migration'},'operation_id':{'type':'string'}}}}]
binding_producer=obj({'state':en({'absent','journal_pinned'}),'instance':nullable(token),'metric_source_boot':{'type':'null'}})
binding_producer['allOf']=[{'if':{'properties':{'state':{'const':'absent'}}},
 'then':{'properties':{'instance':{'type':'null'}}},'else':{'properties':{'instance':{'type':'string'}}}}]
schema('binding-state.schema.json',obj({'schema_version':{'const':'1.0.0'},
 'receiver_epoch':token,'module_version':token,'project_id':slug,'namespace':{**token,'maxLength':128},
 'captured_ns':dec,'observation_cursor':safe_revision,'configuration':binding_config,
 'producer':binding_producer,'external_lineage':obj({'state':{'const':'unavailable'},
  'reason':{'const':'not_collected'},'declaration_digest':{'type':'null'},
  'source_map_digest':{'type':'null'},'owner_witness':{'type':'null'}}),
 'bindings':{'type':'array','maxItems':128,'items':obj({'node_id':token,'seat':seatid,'team':slug,
  'declared_runtime':en(s.RUNTIME),'observed':{'type':'boolean'},'runtime':nullable(en(s.RUNTIME)),
  'presence':en(s.PRES),'activity':en(s.ACT),'needs_input':en({'yes','no','unknown'}),
  'sample_ns':nullable(dec),'fields':binding_fields})}}))
api['paths']['/api/v3/binding-state']={'get':{'operationId':'bindingState',
 'description':'Current configured bindings and original per-field metric cohorts in one guarded receiver transaction. No query parameters, replay, source reads or external owner attestation. Configuration generation is independent of receiver epoch and observation cursor. Sequence boundaries establish receipt order only. Maximum encoded response: 2 MiB.',
 'parameters':[],'responses':{
  '200':{'description':'Current receiver binding facts; not verified native identity','content':{'application/json':{'schema':ref('binding-state.schema.json')}}},
  '400':{'description':'Any query is invalid'},'403':{'description':'Non-local request'},
  '503':{'description':'Journal unavailable, stale configuration, corrupt state or response bound exceeded'}}}}
source_view=lambda payload:nullable(obj({'binding_epoch':epoch_id,'config_digest':source_digest,
 'selection_revision':safe_revision,'revision':nullable(safe_revision),'received_ns':nullable(dec),'observed_ns':nullable(dec),
 'ttl_seconds':{'type':'integer','minimum':5,'maximum':86400},'state':en({'waiting','current','stale','unknown'}),
 'admission':nullable(en({'current','future_clock','clock_regression'})),
 'error':nullable(en({'source_unavailable','source_invalid'})),'payload':nullable(ref(payload))}))
schema('evidence-v3.schema.json',obj({'schema_version':{'const':'3.0.0'},'project_id':slug,
 'cursor':safe_revision,'high_watermark':safe_revision,'as_of_ns':dec,'mode':en({'current','replay'}),
 'sources':obj({'github':source_view('github-build-evidence.schema.json'),'desktop':source_view('desktop-evidence.schema.json')})}))
schema('stream-event-v3.schema.json',obj({'schema_version':{'const':'3.0.0'},'epoch':token,
 'observation_cursor':safe_revision,'native_sample_id':nullable(safe_revision),'evidence_revision':safe_revision}))
domain=lambda source:obj({'id':{'const':source},'state':en(es.DOMAIN_STATES),'reason_code':nullable(en(es.DOMAIN_REASONS)),
 'revision':nullable(safe_revision),'last_observed_ns':nullable(dec),'last_received_ns':nullable(dec)})
schema('coverage-v3.schema.json',obj({'schema_version':{'const':'1.0.0'},'receiver_epoch':token,'module_version':token,
 'project_id':slug,'namespace':token,'captured_ns':dec,'ttl_seconds':safe_revision,'configured_roster_count':safe_revision,
 'configured_binding_count':safe_revision,'retained_observation_count':safe_revision,'observed_identity_count':safe_revision,
 'bound_observed_identity_count':safe_revision,'observation_cursor':safe_revision,'native_sample_id':nullable(safe_revision),
 'last_received_ns':nullable(dec),'evidence_revision':safe_revision,
 'domains':{'type':'array','minItems':2,'maxItems':2,'prefixItems':[domain('github'),domain('desktop')],'items':False}}))
desktop_config=obj({'project_id':slug,'host_id':{'type':'string','pattern':'^[A-Za-z0-9._:-]{1,128}$'},
 'epoch_id':{'type':'string','pattern':'^[A-Za-z0-9._:-]{1,128}$'},'policy_sha256':source_digest,
 'thread_ids':{'type':'array','minItems':1,'maxItems':2,'uniqueItems':True,'items':{'type':'string','pattern':'^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$'}},
 'snapshot_path':{'type':'string','minLength':2,'maxLength':4096,'pattern':'^/'}})
source_entry=lambda payload,minimum,maximum:obj({'interval_seconds':{'type':'integer','minimum':minimum,'maximum':maximum},
 'ttl_seconds':{'type':'integer','minimum':max(10,minimum),'maximum':maximum},'config':payload})
schema('evidence-sources-config.schema.json',obj({'schema_version':{'const':'1.0.0'},'project_id':slug,
 'sources':obj({'github':source_entry({'allOf':[ref('github-build-config.schema.json'),{'properties':{'enabled':{'const':True}}}]},180,86400),
                'desktop':source_entry(desktop_config,5,600)},[])}))
for path,name,version in [('/api/v3/evidence','evidence-v3','3.0.0'),('/api/v3/coverage','coverage-v3','1.0.0')]:
 api['paths'][path]={'get':{'operationId':name.replace('-','').replace('.',''),
  'description':'Guarded persisted metadata only; no source network reads. Coverage is always available; evidence is 404 when unconfigured. Evidence at uses its own independent revision.',
  'parameters':[{'name':'at','in':'query','schema':safe_revision}] if path.endswith('/evidence') else [],
  'responses':{'200':{'description':'Bound source metadata','content':{'application/json':{'schema':ref(name+'.schema.json')}}},
               '400':{'description':'Invalid evidence revision'},'403':{'description':'Non-local request'},
               '404':{'description':'Optional evidence disabled'},'503':{'description':'Journal unavailable'}}}}
api['paths']['/api/v3/events']={'get':{'operationId':'eventsV3','description':'Independent version3 invalidation notices with evidence revision; shares four slots and lifecycle limits with v2. 404 when optional sources are disabled.',
 'responses':{'200':{'description':'Event stream','content':{'text/event-stream':{'schema':ref('stream-event-v3.schema.json')}}},
 '403':{'description':'Non-local request'},'404':{'description':'Optional evidence disabled'},'503':{'description':'Shared capacity or journal unavailable'}}}}
dump('openapi.json',api)
# Additive native evidence: original observation/config schemas above are unchanged.
import native_evidence as ne
hash_id={'type':'string','pattern':ne.ID_HASH.pattern}
hash_digest={'type':'string','pattern':ne.HASH.pattern}
bool_schema={'type':'boolean'}
array=lambda item,maximum:{'type':'array','maxItems':maximum,'items':item}
count=lambda maximum:{'type':'integer','minimum':0,'maximum':maximum}
domain_base={'state':en(ne.STATES),'reason':en(ne.REASONS)}
transport_row=obj({'id':hash_id,'from_address':hash_id,'to_address':hash_id,'recorded_ns':nullable(dec),'delivery_ns':nullable(dec),'state':en(ne.DELIVERY)})
health_row=obj({'id':hash_id,'detector':token,'category':en({'behavioral','process','governance','epistemic','context'}),'severity':en({'info','warning','critical'}),'status':en({'active','cleared','indeterminate'}),'started_ns':nullable(dec),'last_ns':nullable(dec),'freshness':en({'fresh','stale','unknown'})})
coverage_row=obj({'source':token,'evaluated_ns':nullable(dec),'partial':bool_schema,'unavailable':bool_schema})
mission_row=obj({'id':token,'authored_status':nullable(en({'active','complete','planned','blocked','unknown'})),'readiness':nullable(en({'ready','not-ready','indeterminate','unknown'}))})
np=obj({'schema_version':{'const':'1.0.0'},'config_digest':hash_digest,'source_version':token,'source_boot':nullable(token),'observed_ns':dec,'transport':obj({**domain_base,'truncated':bool_schema,'rows':array(transport_row,100)}),'health':obj({**domain_base,'scope':{'const':'rig'},'coverage_scope':{'const':'source_global'},'evaluated_ns':{'type':'null'},'source_evaluated_ns':nullable(dec),'truncated':bool_schema,'coverage':array(coverage_row,32),'rows':array(health_row,100)}),'missions':obj({**domain_base,'declared_total':count(128),'indexed_count':count(128),'rows':array(mission_row,128)})})
schema('native-evidence.schema.json',np)
schema('native-evidence-config.schema.json',obj({'schema_version':{'const':'1.0.0'},'rig_id':token,'rig_name':token,'mission_ids':{**array(token,128),'uniqueItems':True}}))
native_view=obj({'state':en({'waiting','fresh','stale'}),'sample_id':nullable(integer),'received_ns':nullable(dec),'admission':nullable(en({'current','boot_changed','clock_regression','future_clock','unknown_boot','retired_boot'})),'payload':nullable(ref('native-evidence.schema.json'))})
schema('snapshot-v2.schema.json',obj({'schema_version':{'const':'2.0.0'},'observation':ref('snapshot.schema.json'),'native':native_view}))
api['paths']['/api/v2/snapshot']={'get':{'operationId':'snapshotV2','description':'Additive native snapshots. Legacy observation cursor replay requires a prior native sequence anchor and receipt-time cutoff; live native sample has its own ID. No immutable communication or mission acceptance is inferred.','parameters':[{'name':'at','in':'query','schema':integer}],'responses':{'200':{'description':'Observation plus native metadata','content':{'application/json':{'schema':ref('snapshot-v2.schema.json')}}},'400':{'description':'Invalid cursor'},'403':{'description':'Non-local request'},'503':{'description':'Journal unavailable'}}}}
api['paths']['/v1/logs']['post']['description']+=' Optional sentinel.openrig.native scope/version1 carries one strict metadata snapshot; source bodies and ownership joins are excluded.'
dump('openapi.json',api)
# Invalidation notices only; telemetry is still read through the snapshot routes.
schema('stream-event.schema.json',obj({'schema_version':{'const':'1.0.0'},'epoch':token,'observation_cursor':integer,'native_sample_id':nullable(integer)}))
api['paths']['/api/v2/events']={'get':{'operationId':'events','description':'Server-sent events. Named snapshot events (stream-event schema) on connect and after committed changes, named ping every 5 seconds. At most 4 streams, rotated by the receiver at about 300 seconds (checked between I/O operations, which have their own timeouts); reconnect normally. Not history replay; Last-Event-ID is ignored.','responses':{'200':{'description':'Event stream','content':{'text/event-stream':{'schema':ref('stream-event.schema.json')}}},'403':{'description':'Non-local request'},'503':{'description':'Stream capacity reached or journal unavailable'}}}}
# Receiver-process request counts; only the fixed outcome tuples are representable.
outcome=lambda code,stage,status:obj({'code':{'const':code},'stage':{'const':stage},'status':{'const':status},'retryable':{'const':status in s.RETRYABLE},'count':{'type':'integer','minimum':1,'maximum':s.MAX_SAFE},'last_ns':dec})
schema('intake.schema.json',obj({'schema_version':{'const':'1.0.0'},'epoch':token,'since_ns':dec,'outcomes':{'type':'array','maxItems':len(s.INTAKE_OUTCOMES),'items':{'oneOf':[outcome(*row) for row in sorted(s.INTAKE_OUTCOMES)]}}}))
api['paths']['/api/v2/intake']={'get':{'operationId':'intake','description':'Requests answered by this receiver process, by fixed outcome. Counts reset with the epoch, include duplicates and every local client, and are not telemetry, producer identity or delivery proof.','responses':{'200':{'description':'Intake outcome counts','content':{'application/json':{'schema':ref('intake.schema.json')}}},'403':{'description':'Non-local request'}}}}
# Additive intake diagnostics: fixed fields only, status codes and success bodies unchanged.
schema('intake-error.schema.json',obj({'error':string,'code':en(s.INTAKE_CODES),'stage':en(s.INTAKE_STAGES),'status':en({400,403,404,413,415,503}),'retryable':bool_schema}))
for sig in ('logs','metrics'):
 for status_code in ('400','403','413','415','503'): api['paths']['/v1/'+sig]['post']['responses'][status_code]['content']={'application/json':{'schema':ref('intake-error.schema.json')}}
api['paths']['/api/v3/hooks']={'get':{'operationId':'hookEvidence',
 'description':'Development: bounded independent Claude Code hook receipts from an explicitly configured project-local hook directory. No capture on read, native identity, liveness, task acceptance, replay or SSE invalidation. 404 when disabled.',
 'parameters':[{'name':'limit','in':'query','schema':{'type':'integer','minimum':1,'maximum':250,'default':100}}],
 'responses':{'200':{'description':'Independent hook metadata; current means recent receipt only','content':{'application/json':{'schema':ref('hook-evidence.schema.json')}}},
 '400':{'description':'Invalid query'},'403':{'description':'Non-local request'},'404':{'description':'Hook directory not configured'},
 '503':{'description':'Hook source invalid or binding changed','content':{'application/json':{'schema':ref('hook-evidence.schema.json')}}}}}}
# Shared MCP reads reuse existing wire contracts; registration and source
# collection are deliberately outside this additive read-only surface.
def namespace_ingest(signal,key):
 return {'post':{'operationId':'namespaceIngest'+signal.title(),
  'description':f'Development shared receiver: allowlisted OTLP JSON {signal} for one registered namespace. Configure the pinned exporter with /namespaces/{{namespace}}/v1/logs so it can derive the metrics sibling. Payload namespace must match the route and exporter instance remains journal-bound. Maximum 2 MiB; no protobuf, compression or traces. Query parameters, encoded IDs and extra path segments return 404. The original /v1/namespaces/{{namespace}}/{signal} remains an alias into the same journal. Error bodies contain an error string and may include a normalization code; they are not the single-project intake-error envelope.',
  'parameters':[{'name':'namespace','in':'path','required':True,
   'description':'Explicit registered stable namespace ID; no default or display-name lookup.',
   'schema':{'type':'string','pattern':'^[a-z][a-z0-9-]{0,62}$'},'example':'orbit'}],
  'requestBody':{'required':True,'content':{'application/json':{'schema':{
   'type':'object','required':[key],'properties':{key:{'type':'array','items':{'type':'object'}}}}}}},
  'responses':{code:{'description':description} for code,description in [
   ('200','Accepted, empty batch or exact normalized duplicates'),
   ('400','Malformed, unsupported or mismatched telemetry batch'),('403','Local exporter only'),
   ('404','Unknown namespace or invalid ingest route'),('413','Invalid batch length'),
   ('415','OTLP JSON only'),('503','Namespace journal unavailable')]}}}
for path,name,operation,params in [
 ('/api/v1/namespaces/{namespace}/status','status','namespaceStatus',[]),
 ('/api/v1/namespaces/{namespace}/roster','roster','namespaceRoster',[]),
 ('/api/v1/namespaces/{namespace}/history','history','namespaceHistory',['after','limit']),
 ('/api/v2/namespaces/{namespace}/snapshot','snapshot-v2','namespaceSnapshotV2',['at']),
 ('/api/v3/namespaces/{namespace}/coverage','coverage-v3','namespaceCoverage',[]),
 ('/api/v3/namespaces/{namespace}/binding-state','binding-state','namespaceBindingState',[]),
]:
 if name=='coverage-v3':
  for signal,key in [('logs','resourceLogs'),('metrics','resourceMetrics')]:
   api['paths']['/namespaces/{namespace}/v1/'+signal]=namespace_ingest(signal,key)
 parameters=[{'name':'namespace','in':'path','required':True,
  'description':'Explicit registered stable namespace ID; no default or display-name lookup. Unknown, missing or encoded IDs return 404.',
  'schema':{'type':'string','pattern':'^[a-z][a-z0-9-]{0,62}$'},'example':'orbit'}]
 parameters.extend({'name':p,'in':'query','schema':
  {'type':'integer','minimum':1,'maximum':500,'default':100} if p=='limit' else
  {**safe_revision,**({'default':0} if p=='after' else {})}} for p in params)
 api['paths'][path]={'get':{'operationId':operation,
  'description':'Shared-server development read for one explicitly registered namespace. Separate journals, cursors and exporter bindings; no implicit namespace, source configuration or collection. Namespaced intake, independent evidence and hooks are unavailable. Snapshot at uses this namespace\'s observation cursor. Unknown, missing or encoded namespace IDs return 404; unknown/repeated/invalid query parameters return 400.',
  'parameters':parameters,'responses':{
   '200':{'description':'Namespace-bound retained metadata','content':{'application/json':{'schema':ref(name+'.schema.json')}}},
   '400':{'description':'Invalid cursor/query'},'403':{'description':'Non-local request'},
   '404':{'description':'Unknown, missing or invalid namespace; no fallback'},
   '503':{'description':'Namespace journal unavailable'}}}}
api['paths']['/api/v3/namespaces/{namespace}/binding-state']['get']['description']=api['paths']['/api/v3/binding-state']['get']['description']+' Select one exact registered namespace; no default, discovery or fallback.'
dump('openapi.json',api)
