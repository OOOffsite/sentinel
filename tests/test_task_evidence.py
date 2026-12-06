"""New task domains preserve source identity and never widen legacy schemas."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import task_evidence as t
from jsonschema import Draft202012Validator
from test_module import envelope, kv, NAMESPACE, INSTANCE
from test_source_coverage import histogram_payload

ROOT = Path(__file__).resolve().parents[1]
NOW = 1796520000000000000
CFG = dict(schema_version=t.CONFIG_VERSION, project_id='test-project', namespace=NAMESPACE,
           instance_id=INSTANCE, rig_id='rig-one', rig_name='test-rig', root_ids=['qitem-root'],
           max_nodes=16, max_depth=8, max_pages=2, ttl_seconds=30, collect_events=True, collect_tenures=True)


def task(identity='qitem-root', parent=None):
    return dict(id=identity, root_id='qitem-root', handed_off_from=parent, owner_address='a'*32,
                state='done', created_ns=str(NOW-1000), updated_ns=str(NOW-1), claimed_ns=None,
                proof_status='unsupported_by_compact_source')


def sample():
    empty = dict(state='available', reason='history_unknown', pages=1, has_more=False, rows=[])
    return dict(schema_version=t.PAYLOAD_VERSION, project_id=CFG['project_id'], namespace=NAMESPACE, instance_id=INSTANCE,
                scope_revision=t.digest(t.validate_config(CFG)), source_version='0.7.21', source_boot='boot-a',
                observed_ns=str(NOW-1), state='available', reasons=['bounded_source_window'], roots=['qitem-root'],
                tasks=[task(), task('qitem-child', 'qitem-root')], events=deepcopy(empty), tenures=deepcopy(empty), transitions=deepcopy(empty))


def wire(value):
    return {'resourceLogs':[{'resource':{'attributes':[kv('service.name','openrig-telemetry-exporter'),kv('openrig.source.namespace',NAMESPACE),kv('service.instance.id',INSTANCE)]},
                            'scopeLogs':[{'scope':{'name':'sentinel.openrig.tasks','version':'1'},'logRecords':[
                                {'body':{'stringValue':'sentinel.task.snapshot'},'observedTimeUnixNano':value['observed_ns'],
                                 'attributes':[kv('sentinel.task.payload',json.dumps(value))]}]}]}]}


class TaskEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.now=NOW
        self.store=t.TaskStore(Path(self.temp.name)/'task.sqlite', CFG, now_ns=lambda:self.now)

    def test_contracts_and_replay(self):
        p=sample()
        Draft202012Validator(json.loads((ROOT/'contracts/task-evidence-config.schema.json').read_text())).validate(CFG)
        Draft202012Validator(json.loads((ROOT/'contracts/task-evidence.schema.json').read_text())).validate(p)
        revision=self.store.ingest(p)
        self.assertEqual(revision,self.store.ingest(p))
        self.assertEqual(self.store.counters()['task_revision'],1)
        self.now+=60*10**9
        self.assertEqual(self.store.snapshot()['state'],'stale')
        old=self.store.snapshot(revision)
        self.assertEqual(old['state'],'available')
        self.assertEqual(old['payload']['tasks'][0]['proof_status'],'unsupported_by_compact_source')
        Draft202012Validator(json.loads((ROOT/'contracts/task-evidence-snapshot.schema.json').read_text())).validate(old)

    def test_wrong_binding_and_unproven_membership_reject_before_write(self):
        for change in ({'project_id':'other'},{'namespace':'other'},{'instance_id':'other'},{'scope_revision':'a'*64},{'roots':['other']}):
            with self.subTest(change=change),self.assertRaises(ValueError):self.store.ingest({**sample(),**change})
        for parent in ('foreign','qitem-child'):
            p=sample();p['tasks'][1]['handed_off_from']=parent
            with self.subTest(parent=parent),self.assertRaises(ValueError):self.store.ingest(p)
        self.assertEqual(self.store.counters()['task_revision'],0)

    def test_duplicate_cycles_depth_and_root_disclosure(self):
        p=sample();p['tasks'].append(task())
        with self.assertRaises(ValueError):self.store.ingest(p)
        p=sample();p['tasks'][0]['handed_off_from']='foreign'
        with self.assertRaises(ValueError):self.store.ingest(p)
        p=sample();p['tasks'][1]['root_id']='foreign'
        with self.assertRaises(ValueError):self.store.ingest(p)
        p=sample()
        for i in range(10):p['tasks'].append(task(f'qitem-{i}','qitem-child' if i==0 else f'qitem-{i-1}'))
        with self.assertRaises(ValueError):self.store.ingest(p)

    def test_multiple_roots_isolated(self):
        cfg={**CFG,'root_ids':['qitem-z','qitem-root']}
        store=t.TaskStore(Path(self.temp.name)/'multi.sqlite',cfg,now_ns=lambda:NOW)
        p=sample();p['scope_revision']=t.digest(t.validate_config(cfg));p['roots']=['qitem-root','qitem-z']
        p['tasks'].append({**task('qitem-z'),'root_id':'qitem-z'})
        store.ingest(p)
        self.assertEqual(len(store.snapshot()['payload']['tasks']),3)
        with self.assertRaises(ValueError):t.TaskStore(store.path,CFG)

    def test_new_failure_does_not_fall_back(self):
        self.store.ingest(sample());p=sample();p.update(state='unavailable',reasons=['source_unavailable'],tasks=[],observed_ns=str(NOW))
        for key in ('events','tenures','transitions'):p[key]=dict(state='unavailable',reason='source_unavailable',pages=0,has_more=False,rows=[])
        self.store.ingest(p)
        self.assertEqual(self.store.snapshot()['state'],'unavailable')
        self.assertEqual(self.store.snapshot()['payload']['tasks'],[])

    def test_future_clock_does_not_retire_active_boot(self):
        self.store.ingest(sample());p=sample();p.update(source_boot='boot-future',observed_ns=str(NOW+10))
        self.store.ingest(p)
        self.assertEqual(self.store.snapshot()['admission'],'future_clock')
        p=sample();p['observed_ns']=str(NOW)
        self.store.ingest(p)
        self.assertEqual(self.store.snapshot()['admission'],'current')

    def test_boot_change_and_retired_boot(self):
        self.store.ingest(sample());p=sample();p.update(source_boot='boot-b',observed_ns=str(NOW))
        self.store.ingest(p)
        self.assertEqual(self.store.snapshot()['admission'],'boot_changed')
        p=sample();p['observed_ns']=str(NOW)
        self.store.ingest(p)
        self.assertEqual(self.store.snapshot()['admission'],'retired_boot')
        self.assertEqual(self.store.snapshot()['state'],'stale')

    def test_timestamp_regression_and_unqualified_source(self):
        self.store.ingest(sample());p=sample();p['observed_ns']=str(NOW-2)
        self.store.ingest(p)
        self.assertEqual(self.store.snapshot()['admission'],'clock_regression')
        for value in ({'source_boot':None},{'source_version':'0.7.26'}):
            with self.assertRaises(ValueError):self.store.ingest({**sample(),**value})

    def test_undeclared_and_sensitive_fields_rejected(self):
        for key in ('body','summary','evidenceRef','accepted','terminal'):
            p=sample();p['tasks'][0][key]='secret'
            with self.subTest(key=key),self.assertRaises(ValueError):self.store.ingest(p)
        p=sample();p['tasks'][0]['proof_status']='accepted'
        with self.assertRaises(ValueError):self.store.ingest(p)

    def test_scoped_transition_provenance(self):
        p=sample();row=dict(id='1',qitem_id='qitem-child',state='done',actor_address='b'*32,identity_provenance='transport:v1',closure_reason='handed_off_to',closure_target_id='qitem-root',recorded_ns=str(NOW-1))
        p['transitions']['rows']=[row];self.store.ingest(p)
        for change in ({'qitem_id':'foreign'},{'closure_target_id':'foreign'},{'actor_address':'raw@rig'}):
            broken=deepcopy(p);broken['transitions']['rows']=[{**row,**change}]
            with self.assertRaises(ValueError):self.store.ingest(broken)

    def test_wire_split_and_bound_identity(self):
        p=sample();ordinary,values=t.split_task_logs(wire(p),CFG)
        self.assertEqual(ordinary,{'resourceLogs':[]});self.assertEqual(values,[p])
        for kind in ('identity','duplicate','clock'):
            raw=wire(p)
            if kind=='identity':raw['resourceLogs'][0]['resource']['attributes'][1]=kv('openrig.source.namespace','other')
            elif kind=='duplicate':raw['resourceLogs'][0]['resource']['attributes'].append(kv('service.instance.id',INSTANCE))
            else:raw['resourceLogs'][0]['scopeLogs'][0]['logRecords'][0]['observedTimeUnixNano']='1'
            with self.subTest(kind=kind),self.assertRaises(ValueError):t.split_task_logs(raw,CFG)

    def test_history_after_restart_and_limit(self):
        for i in range(3):
            p=sample();p['observed_ns']=str(NOW-3+i);self.store.ingest(p)
        reopened=t.TaskStore(self.store.path,CFG,now_ns=lambda:NOW)
        page=reopened.history(limit=2)
        self.assertTrue(page['has_more']);self.assertEqual(page['next_after'],2)
        self.assertEqual(reopened.history(page['next_after'])['rows'][0]['revision'],3)
        self.assertEqual(reopened.snapshot(0)['state'],'waiting')
        with self.assertRaises(ValueError):reopened.history(limit=101)

    def test_shared_transaction_atomicity_and_receipt_time(self):
        c=sqlite3.connect(self.store.path);self.addCleanup(c.close)
        with self.assertRaises(ValueError):self.store.ingest(sample(),_connection=c)
        c.execute('BEGIN IMMEDIATE')
        self.store.ingest(sample(),_connection=c,_received_ns=NOW+10)
        self.assertTrue(c.in_transaction)
        self.assertEqual(self.store.counters()['task_revision'],0)
        c.rollback()
        self.assertEqual(self.store.counters()['task_revision'],0)
        c.execute('BEGIN IMMEDIATE')
        self.store.ingest(sample(),_connection=c,_received_ns=NOW+20)
        c.commit()
        self.assertEqual(self.store.snapshot()['received_ns'],str(NOW+20))
        other=t.TaskStore(Path(self.temp.name)/'other.sqlite',{**CFG,'project_id':'other'})
        c.execute('BEGIN IMMEDIATE')
        p=sample();p['project_id']='other';p['scope_revision']=t.digest(other.config)
        with self.assertRaises(ValueError):other.ingest(p,_connection=c)
        c.rollback()

    def test_histogram_lossless_and_global_scope(self):
        fast=t.metric_details('metrics',histogram_payload(9,[0,3,0,0,0,0,0,0,0,0,0]),NAMESPACE,INSTANCE)[0]
        slow=t.metric_details('metrics',histogram_payload(180,[0,0,0,3,0,0,0,0,0,0,0]),NAMESPACE,INSTANCE)[0]
        self.assertNotEqual(fast,slow)
        self.assertEqual(fast['scope'],'source_global')
        self.assertEqual(fast['sum'],9);self.assertEqual(fast['unit'],'s');self.assertEqual(fast['bucket_counts'][1],'3')
        bad=histogram_payload(9,[0,2,0,0,0,0,0,0,0,0,0])
        with self.assertRaises(ValueError):t.metric_details('metrics',bad,NAMESPACE,INSTANCE)

    def test_failure_categories_remain_distinct(self):
        points=[dict(attributes=[kv('openrig.failure.stage','source'),kv('openrig.failure.category',category)],startTimeUnixNano='1',timeUnixNano='2',asInt='2') for category in ('source_request_failed','source_invalid_json')]
        batch=envelope('metrics',[dict(name='openrig.telemetry.failure',unit='{failure}',sum=dict(aggregationTemporality=2,isMonotonic=True,dataPoints=points))])
        rows=t.metric_details('metrics',batch,NAMESPACE,INSTANCE)
        self.assertEqual(len({t.digest(x) for x in rows}),2)
        self.assertEqual(sum(int(x['count']) for x in rows),4)
        with self.assertRaises(ValueError):t.metric_details('metrics',batch,NAMESPACE,'wrong')


if __name__=='__main__':unittest.main(verbosity=2)
