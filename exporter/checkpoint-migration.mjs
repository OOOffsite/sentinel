/** Offline exporter transitions. Always produce a new checkpoint; preserve the old one. */
import {createHash,randomUUID} from 'node:crypto';
import {constants,closeSync,fsyncSync,fstatSync,lstatSync,mkdirSync,openSync,readFileSync,realpathSync,writeSync,linkSync,unlinkSync} from 'node:fs';
import {dirname,resolve,join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';

const PIN='c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7';
const MAX=4*1024*1024;
const hash=x=>createHash('sha256').update(x).digest('hex');
const encode=x=>Buffer.from(JSON.stringify(x,null,2)+'\n');
const fail=message=>{throw new Error(message);};
function read(path){
 if(typeof path!=='string'||resolve(path)!==path||realpathSync(path)!==path)fail('require canonical absolute file');
 const st=lstatSync(path);if(!st.isFile()||st.nlink!==1||st.size>MAX||(st.mode&0o077)||(process.getuid&&st.uid!==process.getuid()))fail('require private unaliased owned file');
 const fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
 try{const opened=fstatSync(fd);if(opened.dev!==st.dev||opened.ino!==st.ino||opened.nlink!==1)fail('file changed during open');
  const data=readFileSync(fd),after=fstatSync(fd);if(data.length>MAX||after.size!==opened.size||after.mtimeMs!==opened.mtimeMs||after.ctimeMs!==opened.ctimeMs)fail('checkpoint changed during read');return data;
 }finally{closeSync(fd);}
}
function syncDir(path){const fd=openSync(path,'r');try{fsyncSync(fd);}finally{closeSync(fd);}}
function writeNew(path,bytes){
 const fd=openSync(path,constants.O_WRONLY|constants.O_CREAT|constants.O_EXCL,0o600);
 try{let n=0;while(n<bytes.length)n+=writeSync(fd,bytes,n);fsyncSync(fd);}finally{closeSync(fd);}
 syncDir(dirname(path));
}
function identity(config){return {stream:config.stream,namespace:config.namespace,sourceUrl:config.sourceUrl,endpointUrl:config.endpointUrl,start:config.start,qitemId:config.qitemId,includeQitemId:config.includeQitemId,signals:config.signals,rigs:config.rigs??null,pseudonymizeSeats:Boolean(config.pseudonymizeSeats)};}
export function prepare(upstream,oldOptions,newOptions,operationDirectory,{mode='endpoint',stoppedWriters=false}={}){
 if(!stoppedWriters)fail('owner must stop exporter writers before transition');
 if(!['endpoint','new-epoch'].includes(mode))fail('unsupported transition mode');
 const old=upstream.normalizeConfig(oldOptions),next=upstream.normalizeConfig(newOptions);
 if(old.checkpointPath===next.checkpointPath)fail('new checkpoint path required; original is retained');
 if(realpathSync(dirname(next.checkpointPath))!==dirname(next.checkpointPath))fail('destination parent must be canonical');
 try{lstatSync(next.checkpointPath);fail('destination already exists');}catch(e){if(e.code!=='ENOENT')throw e;}
 const before=read(old.checkpointPath),state=upstream.readCheckpoint(old);
 if(state.pending!==null)fail('drain pending delivery on the original target before migration');
 if(hash(read(old.checkpointPath))!==hash(before))fail('source changed during preparation');
 let candidate;
 if(mode==='endpoint'){
  const a=identity(old),b=identity(next);delete a.endpointUrl;delete b.endpointUrl;
  if(JSON.stringify(a)!==JSON.stringify(b))fail('endpoint migration cannot change source, namespace, filter or signal identity');
  if(old.endpointUrl===next.endpointUrl)fail('endpoint is unchanged');
  candidate={...state,configHash:next.configHash,config:identity(next)};
 }else{
  // Explicit discontinuity: never resume an old cursor under a changed scope.
  candidate=upstream.readCheckpoint(next);
 }
 const directory=resolve(operationDirectory);
 if(realpathSync(dirname(directory))!==dirname(directory))fail('operation parent must be canonical');
 mkdirSync(directory,{mode:0o700});
 const candidateBytes=encode(candidate),plan={schema_version:'sentinel.exporter-transition/1',operation_id:randomUUID(),mode,source:old.checkpointPath,destination:next.checkpointPath,source_sha256:hash(before),candidate_sha256:hash(candidateBytes),old_identity:identity(old),new_identity:identity(next),old_config_hash:old.configHash,new_config_hash:next.configHash,history:mode==='endpoint'?'preserved_original_journal_required':'original_checkpoint_retained_new_epoch',receiver_migration:'separate_required'};
 writeNew(join(directory,'original.checkpoint.json'),before);
 writeNew(join(directory,'candidate.checkpoint.json'),candidateBytes);
 writeNew(join(directory,'plan.json'),encode(plan));
 // Validate produced bytes through the exact upstream reader, not a copied schema.
 upstream.readCheckpoint({...next,checkpointPath:join(directory,'candidate.checkpoint.json')});
 return plan;
}
export function commit(upstream,operationDirectory,{stoppedWriters=false,receiverHistoryReady=false}={}){
 if(!stoppedWriters||!receiverHistoryReady)fail('stopped writer and reviewed receiver/history transition required');
 const directory=realpathSync(operationDirectory),plan=JSON.parse(read(join(directory,'plan.json')));
 if(plan.schema_version!=='sentinel.exporter-transition/1'||!['endpoint','new-epoch'].includes(plan.mode)||!/^[-a-f0-9]{36}$/.test(plan.operation_id)||resolve(plan.destination)!==plan.destination)fail('unsupported transition plan');
 const original=read(join(directory,'original.checkpoint.json')),candidate=read(join(directory,'candidate.checkpoint.json'));
 if(hash(original)!==plan.source_sha256||hash(candidate)!==plan.candidate_sha256||hash(read(plan.source))!==plan.source_sha256)fail('transition inputs changed');
 const cfg=upstream.normalizeConfig({...plan.new_identity,checkpointPath:plan.destination});
 if(cfg.configHash!==plan.new_config_hash)fail('transition identity changed');
 const oldCfg=upstream.normalizeConfig({...plan.old_identity,checkpointPath:join(directory,'original.checkpoint.json')});
 if(oldCfg.configHash!==plan.old_config_hash)fail('original identity changed');
 const oldState=upstream.readCheckpoint(oldCfg);
 if(oldState.pending!==null)fail('original pending delivery was not drained');
 if(plan.mode==='endpoint'){
  const a=identity(oldCfg),b=identity(cfg);delete a.endpointUrl;delete b.endpointUrl;
  if(JSON.stringify(a)!==JSON.stringify(b))fail('endpoint plan changes source scope');
  const expected={...oldState,configHash:cfg.configHash,config:identity(cfg)};
  if(hash(encode(expected))!==plan.candidate_sha256)fail('candidate did not preserve original state');
 }
 const candidateState=upstream.readCheckpoint({...cfg,checkpointPath:join(directory,'candidate.checkpoint.json')});
 if(plan.mode==='new-epoch'){
  const empty={queue:upstream.emptyQueueState(),seats:upstream.emptySeatsState(),ledger:upstream.emptyLedger(),cursor:null,source:{hostId:null,bootEpoch:null,sequenceSpaceId:null},coverage:{status:'retained_window',historyCompleteness:'unknown'},pending:null};
  for(const [key,value] of Object.entries(empty))if(JSON.stringify(candidateState[key])!==JSON.stringify(value))fail('new epoch contains inherited history');
  if(candidateState.instanceId===oldState.instanceId||candidateState.hmacSalt===oldState.hmacSalt)fail('new epoch reuses prior identity');
 }
 if(plan.source===plan.destination||realpathSync(dirname(plan.destination))!==dirname(plan.destination))fail('invalid transition destination');
 const tmp=join(dirname(plan.destination),'.sentinel-transition-'+plan.operation_id);
 // Recover the narrow crash window after publication but before unlinking our
 // temporary hardlink. Never unlink a file unless both identities match.
 try{
  const a=lstatSync(tmp),b=lstatSync(plan.destination);
  if(a.isFile()&&b.isFile()&&a.ino===b.ino&&a.dev===b.dev&&a.nlink===2&&hash(readFileSync(tmp))===plan.candidate_sha256){unlinkSync(tmp);syncDir(dirname(tmp));}
 }catch(e){if(e.code!=='ENOENT')throw e;}
 try{
  if(hash(read(plan.destination))!==plan.candidate_sha256)fail('destination differs from committed candidate');
 }catch(error){
  if(error.code!=='ENOENT')throw error;
  try{writeNew(tmp,candidate);}catch(e){if(e.code!=='EEXIST'||hash(read(tmp))!==plan.candidate_sha256)throw e;}
  // Link publishes an already-fsynced inode without replacing a competing file.
  linkSync(tmp,plan.destination);unlinkSync(tmp);syncDir(dirname(plan.destination));
 }
 return {schema_version:'sentinel.exporter-transition-receipt/1',operation_id:plan.operation_id,state:'committed',destination_sha256:plan.candidate_sha256,original_preserved:true,source_or_receiver_started:false,mode:plan.mode};
}
export async function main(args=process.argv.slice(2)){
 const [action,modulePath,documentPath,...flags]=args;
 if(!['prepare','commit'].includes(action)||!modulePath||!documentPath)fail('usage: checkpoint-migration.mjs prepare|commit PINNED_MODULE PRIVATE_REQUEST_OR_OPERATION_DIR [--stopped-writers] [--receiver-history-ready]');
 const path=realpathSync(modulePath);if(hash(readFileSync(path))!==PIN)fail('pinned upstream mismatch');
 const upstream=await import(pathToFileURL(path).href),stoppedWriters=flags.includes('--stopped-writers');
 if(flags.some(x=>!['--stopped-writers','--receiver-history-ready'].includes(x)))fail('unknown option');
 const result=action==='prepare'?(()=>{const req=JSON.parse(read(resolve(documentPath)));return prepare(upstream,req.old_options,req.new_options,req.operation_directory,{mode:req.mode,stoppedWriters});})():commit(upstream,documentPath,{stoppedWriters,receiverHistoryReady:flags.includes('--receiver-history-ready')});
 // Do not print checkpoint salts, pending data or private filesystem paths.
 process.stdout.write(JSON.stringify({schema_version:result.schema_version,operation_id:result.operation_id,mode:result.mode,state:result.state??'prepared'})+'\n');
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(()=>{process.stderr.write('[sentinel-transition] refused; inspect the private plan and preserve the original checkpoint\n');process.exitCode=1;});
