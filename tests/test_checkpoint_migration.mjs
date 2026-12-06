import test from 'node:test';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {mkdtempSync,readFileSync,rmSync,realpathSync,writeFileSync,chmodSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {prepare,commit} from '../exporter/checkpoint-migration.mjs';

const available=Boolean(process.env.SENTINEL_UPSTREAM_PATH);
async function fixture(){
 const u=await import(pathToFileURL(process.env.SENTINEL_UPSTREAM_PATH).href),dir=realpathSync(mkdtempSync(join(tmpdir(),'sentinel-transition-')));
 const old={sourceUrl:'http://127.0.0.1:7310',endpointUrl:'http://127.0.0.1:7311/v1/logs',namespace:'fixture',checkpointPath:join(dir,'old.json'),signals:['logs','metrics'],rigs:['rig']};
 const next={...old,endpointUrl:'https://sentinel.example/namespaces/fixture/v1/logs',checkpointPath:join(dir,'new.json')};
 const cfg=u.normalizeConfig(old),state=u.readCheckpoint(cfg);u.writeCheckpointAtomically(cfg.checkpointPath,state);
 return {u,dir,old,next,state,close:()=>rmSync(dir,{recursive:true,force:true})};
}
test('endpoint transition preserves salt/instance/cursors and original bytes; commit is repeatable', {skip:!available},async()=>{
 const f=await fixture();try{
  const before=readFileSync(f.old.checkpointPath),op=join(f.dir,'operation');
  prepare(f.u,f.old,f.next,op,{stoppedWriters:true});
  assert.throws(()=>commit(f.u,op,{stoppedWriters:true}),/receiver/);
  const a=commit(f.u,op,{stoppedWriters:true,receiverHistoryReady:true});
  assert.deepEqual(commit(f.u,op,{stoppedWriters:true,receiverHistoryReady:true}),a);
  const after=f.u.readCheckpoint(f.u.normalizeConfig(f.next));
  for(const key of ['hmacSalt','instanceId','cursor','queue','seats','source','ledger','coverage','metricsStartUnixNano'])assert.deepEqual(after[key],f.state[key],key);
  assert.deepEqual(readFileSync(f.old.checkpointPath),before);
 }finally{f.close();}
});
test('new epoch cannot smuggle original identity through a rehashed plan', {skip:!available},async()=>{
 const f=await fixture();try{
  const op=join(f.dir,'operation');prepare(f.u,f.old,{...f.next,rigs:['different']},op,{stoppedWriters:true,mode:'new-epoch'});
  const candidate=JSON.parse(readFileSync(join(op,'candidate.checkpoint.json')));
  candidate.instanceId=f.state.instanceId;
  const bytes=JSON.stringify(candidate,null,2)+'\n';writeFileSync(join(op,'candidate.checkpoint.json'),bytes);
  const plan=JSON.parse(readFileSync(join(op,'plan.json')));plan.candidate_sha256=createHash('sha256').update(bytes).digest('hex');writeFileSync(join(op,'plan.json'),JSON.stringify(plan));
  assert.throws(()=>commit(f.u,op,{stoppedWriters:true,receiverHistoryReady:true}),/reuses prior identity/);
 }finally{f.close();}
});
test('scope change refuses old cursor reuse; explicit new epoch retains old checkpoint', {skip:!available},async()=>{
 const f=await fixture();try{
  const next={...f.next,rigs:['different']};
  assert.throws(()=>prepare(f.u,f.old,next,join(f.dir,'bad'),{stoppedWriters:true}),/cannot change/);
  const op=join(f.dir,'fresh');prepare(f.u,f.old,next,op,{stoppedWriters:true,mode:'new-epoch'});commit(f.u,op,{stoppedWriters:true,receiverHistoryReady:true});
  const state=f.u.readCheckpoint(f.u.normalizeConfig(next));assert.notEqual(state.instanceId,f.state.instanceId);assert.equal(state.cursor,null);assert.notEqual(state.hmacSalt,f.state.hmacSalt);
 }finally{f.close();}
});
test('changed source and existing destination fail without overwrites', {skip:!available},async()=>{
 const f=await fixture();try{
  const op=join(f.dir,'operation');prepare(f.u,f.old,f.next,op,{stoppedWriters:true});
  writeFileSync(f.next.checkpointPath,'foreign',{mode:0o600});
  assert.throws(()=>commit(f.u,op,{stoppedWriters:true,receiverHistoryReady:true}));assert.equal(readFileSync(f.next.checkpointPath,'utf8'),'foreign');
  rmSync(f.next.checkpointPath);writeFileSync(f.old.checkpointPath,JSON.stringify({...f.state,updatedAt:'2026-12-05T00:00:00Z'}));
  assert.throws(()=>commit(f.u,op,{stoppedWriters:true,receiverHistoryReady:true}),/changed/);
  chmodSync(f.old.checkpointPath,0o644);assert.throws(()=>prepare(f.u,f.old,f.next,join(f.dir,'public'),{stoppedWriters:true}),/private/);
 }finally{f.close();}
});
