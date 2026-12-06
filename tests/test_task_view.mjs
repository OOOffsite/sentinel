import test from 'node:test';
import assert from 'node:assert/strict';
import {taskReader,taskView} from '../web/assets/task-view.js';
const frame={schema_version:'sentinel.task-evidence-snapshot/1',project_id:'p',namespace:'alpha',state:'waiting',revision:0,payload:null};
const settle=async()=>{for(let i=0;i<8;i++)await Promise.resolve();};
test('task view rejects a foreign project or namespace before rendering',()=>{
 assert.equal(taskView(frame,{project_id:'p',id:'alpha'}),frame);
 assert.throws(()=>taskView(frame,{project_id:'p',id:'bravo'}));
 assert.throws(()=>taskView({...frame,payload:{project_id:'p',namespace:'bravo',tasks:[],reasons:[]}}));
});
test('disposed task reader ignores late namespace response',async()=>{
 const changes=[];let answer;
 const reader=taskReader({identity:{project_id:'p',id:'alpha'},fetchImpl:()=>new Promise(r=>answer=r),onChange:x=>changes.push(x)});
 reader.destroy();answer({ok:true,text:async()=>JSON.stringify(frame)});await settle();assert.equal(changes.length,0);
});
test('independent replay supersedes pending live read and rejects foreign response',async()=>{
 const changes=[],calls=[];
 const reader=taskReader({identity:{project_id:'p',id:'alpha'},fetchImpl:url=>new Promise(r=>calls.push({url,r})),onChange:x=>changes.push(x)});
 try{
  reader.seek(4);assert.equal(calls[1].url,'/api/v4/tasks?at=4');
  calls[0].r({ok:true,text:async()=>JSON.stringify(frame)});await settle();assert.equal(changes.at(-1).state,'loading');
  calls[1].r({ok:true,text:async()=>JSON.stringify({...frame,namespace:'bravo'})});await settle();assert.equal(changes.at(-1).state,'failed');
 }finally{reader.destroy();}
});
