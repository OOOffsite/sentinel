import assert from 'node:assert/strict';
import test from 'node:test';
import {namespaceRoute,parseNamespaces,summaryRows} from '../web/assets/namespaces.js';

const registry={schema_version:'1.0.0',namespaces:[{id:'alpha',display_name:'Alpha',project_id:'project-a',config_digest:'a'.repeat(64)},{id:'bravo',display_name:'Bravo',project_id:'project-b',config_digest:'b'.repeat(64)}]};
test('namespace registry requires explicit unique stable identifiers',()=>{
 assert.equal(parseNamespaces(registry).length,2);
 assert.throws(()=>parseNamespaces({...registry,namespaces:[registry.namespaces[0],registry.namespaces[0]]}));
 assert.throws(()=>parseNamespaces({...registry,schema_version:'2.0.0'}));
});
test('only explicit namespace paths can be constructed',()=>{
 assert.equal(namespaceRoute('alpha'),'/api/v1/namespaces/alpha/status');
 assert.equal(namespaceRoute('bravo','events'),'/api/v1/namespaces/bravo/events');
 assert.throws(()=>namespaceRoute('../alpha'));assert.throws(()=>namespaceRoute('alpha','coverage'));
});
test('summary rejects mismatched project or namespace rather than rendering prior data',()=>{
 const entry=registry.namespaces[0];
 assert.equal(summaryRows(entry,{namespace:'alpha',project_id:'project-a',record_count:0,cursor:0}).length,6);
 assert.throws(()=>summaryRows(entry,{namespace:'bravo',project_id:'project-a'}));
 assert.throws(()=>summaryRows(entry,{namespace:'alpha',project_id:'project-b'}));
});
