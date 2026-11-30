/* Pure deterministic reducer for simulation contract 1.0.0 recordings. */
export const eventKind = event => event.type.slice(6,-3);
export function createModel(roster,backlog) {return {agents:new Map(roster.map(r=>[r.team+'.'+r.seat,{state:'unknown',mission:null,heartbeat:null,tx:0,rx:0,last:null,lastPulse:-Infinity}])),tasks:new Map(backlog.map(t=>[t.id,'queued'])),incidents:new Map(),sent:[],delivered:[],builds:[],events:[],gaps:0,cursor:0};}
export function applyEvent(model,event) {
 const data=event.data,kind=eventKind(event),agent=model.agents.get(data.agent);
 if(agent&&kind!=='agent.heartbeat'){agent.last=event;agent.lastPulse=event.atlasoffset;}
 switch(kind) {
 case 'agent.state': agent.state=data.state;agent.mission=data.mission??agent.mission;break;
 case 'agent.heartbeat': agent.heartbeat=event.atlasoffset;break;
 case 'message.sent': agent.tx++;model.sent.push(event);break;
 case 'message.delivered': model.agents.get(data.target).rx++;model.delivered.push(event);break;
 case 'task.transition': model.tasks.set(data.mission,data.state);break;
 case 'build.completed': model.builds.push(event);break;
 case 'incident.opened': model.incidents.set(data.incident_id,event);break;
 case 'incident.resolved': model.incidents.delete(data.incident_id);break;
 case 'coverage.gap': model.gaps++;for(const agent of model.agents.values())agent.state='unknown';break;
 }
 model.events.push(event);model.cursor=event.atlasseq;return model;
}
export function advanceModel(model,time,recording) {while(model.cursor<recording.events.length&&recording.events[model.cursor].atlasoffset<=time)applyEvent(model,recording.events[model.cursor]);return model;}
