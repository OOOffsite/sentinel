"""Atomic optional-domain intake, routing and legacy compatibility."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_module import CFG, NAMESPACE, log, sample as metric_sample, s
from test_task_evidence import CFG as TASK_CFG, NOW, sample, wire
from test_source_coverage import histogram_payload
from tools import namespaces


class TaskIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.store=s.Store(self.path/'journal.sqlite',CFG,task_config=TASK_CFG,metric_details=True)

    def test_same_batch_and_retry_have_one_commit_per_domain(self):
        payload=log(NOW-1)
        payload['resourceLogs'][0]['scopeLogs']+=wire(sample())['resourceLogs'][0]['scopeLogs']
        self.store.ingest_payload('logs',payload);self.store.ingest_payload('logs',payload)
        self.assertEqual(self.store.status()['record_count'],1)
        self.assertEqual(self.store.tasks.counters()['task_revision'],1)
        with self.store.db() as c:
            self.assertEqual(c.execute('SELECT received_ns FROM records').fetchone(),c.execute('SELECT received_ns FROM task_samples').fetchone())

    def test_task_commit_failure_rolls_back_ordinary_rows(self):
        payload=log(NOW-1);payload['resourceLogs'][0]['scopeLogs']+=wire(sample())['resourceLogs'][0]['scopeLogs']
        with patch.object(self.store.tasks,'ingest',side_effect=ValueError('fixture rejection')):
            with self.assertRaises(ValueError):self.store.ingest_payload('logs',payload)
        self.assertEqual(self.store.status()['record_count'],0)
        self.assertEqual(self.store.tasks.counters()['task_revision'],0)

    def test_unconfigured_scope_and_foreign_task_reject_without_commits(self):
        legacy=s.Store(self.path/'legacy.sqlite',CFG)
        with self.assertRaises(ValueError):legacy.ingest_payload('logs',wire(sample()))
        foreign=sample();foreign['namespace']='other'
        with self.assertRaises(ValueError):self.store.ingest_payload('logs',wire(foreign))
        self.assertEqual(self.store.status()['record_count'],0)
        legacy.ingest_payload('metrics',metric_sample(NOW-1))
        self.assertEqual(legacy.status()['record_count'],9)

    def test_metric_detail_dedupe_preserves_old_projection(self):
        body=histogram_payload(8,[1,2]+[0]*9)
        self.store.ingest_payload('metrics',body);self.store.ingest_payload('metrics',body)
        detail=self.store.metric_details()['rows'][0]
        self.assertEqual(detail['sum'],8);self.assertEqual(detail['scope'],'source_global')
        self.assertEqual(self.store.status()['record_count'],1)
        self.assertEqual(len(self.store.metric_details()['rows']),1)
        self.assertNotIn('sum',self.store.history(0,10)['rows'][0]['data'])

    def test_shared_registry_retains_binding_without_disclosing_private_config(self):
        registry={'version':'1.1.0','namespaces':[{'id':NAMESPACE,'display_name':'Test','config':CFG,'task_config':TASK_CFG,'metric_details':True},
                 {'id':'second','display_name':'Second','config':{**CFG,'project_id':'second','namespace':'second'}}]}
        bound=namespaces.Registry(self.path/'shared',registry)
        bound.store(NAMESPACE).ingest_payload('logs',wire(sample()))
        self.assertEqual(bound.store(NAMESPACE).tasks.snapshot()['revision'],1)
        self.assertNotIn('task_config',str(bound.describe()))
        wrong=deepcopy(registry);wrong['namespaces'][0]['task_config']['project_id']='second'
        with self.assertRaises(ValueError):namespaces.validate_registry(wrong)


if __name__=='__main__':unittest.main()
