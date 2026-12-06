"""Persisted continuity from isolated source files; no live manager calls."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import recovery_store as journal
import recovery_evidence as source
import evidence_sources as sources
from test_recovery_evidence import receipt, INC, OLD, NOW, DIGEST


class RecoveryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = dict(schema=source.CONFIG_SCHEMA, project_id='Atlas_Pilot.1', state_path=str(self.root/'state.json'),
                           receipts_path=str(self.root/'recovery-receipts.jsonl'),
                           services=[dict(service_id='api', declaration_sha256=DIGEST)], ttl_seconds=90)
        self.state = dict(version=2, managerIncarnation=INC, receiptSequence=1, owned={}, subscriptions={}, requests={}, recovery={}, audit=[])
        self.now = NOW
        self.save([receipt()])
        self.store = journal.RecoveryStore(self.root/'evidence.sqlite', self.config, namespace='atlas', now_ns=lambda:self.now)

    def save(self, rows=None):
        Path(self.config['state_path']).write_text(json.dumps(self.state))
        if rows is not None:
            Path(self.config['receipts_path']).write_text(''.join(json.dumps(r)+'\n' for r in rows))

    def view(self):
        self.store.collect_once()
        return self.store.snapshot()

    def test_constructor_and_reads_do_not_collect(self):
        with mock.patch.object(source, 'collect', side_effect=AssertionError('unexpected collection')):
            store = journal.RecoveryStore(self.store.path,self.config,namespace='atlas')
            self.assertEqual(store.snapshot()['state'],'waiting')
            self.assertEqual(store.history()['rows'],[])
            self.assertEqual(store.counters()['recovery_revision'],0)
        with self.assertRaises(ValueError):journal.RecoveryStore(self.store.path,self.config,namespace='other')
        with self.assertRaises(ValueError):journal.RecoveryStore(self.root/'state.json',self.config,namespace='atlas')
        with self.assertRaises(ValueError):journal.RecoveryStore(self.store.path,self.config,namespace='atlas',interval_seconds=0)

    def test_restart_replay_and_original_receipt_freshness(self):
        self.assertEqual(self.view()['continuity'],'baseline')
        self.now += 91*10**9
        self.assertEqual(self.store.snapshot()['state'],'stale')
        self.assertEqual(self.store.snapshot(1)['state'],'available')
        self.assertEqual(self.view()['state'],'stale')
        reopened = journal.RecoveryStore(self.store.path,self.config,namespace='atlas',now_ns=lambda:self.now)
        self.assertEqual(reopened.snapshot()['payload']['services'][0]['receipt']['observed_at_ns'],str(NOW))
        reopened.collect_once()
        self.assertEqual(reopened.snapshot()['continuity'],'continuous')
        self.assertEqual(reopened.history(limit=2)['next_after'],2)
        self.assertTrue(reopened.history(limit=2)['has_more'])
        self.assertEqual(reopened.history(after=2)['rows'][0]['revision'],3)
        self.assertEqual(reopened.snapshot(0)['state'],'waiting')
        with self.assertRaises(ValueError):reopened.history(limit=101)

    def test_latest_unavailable_never_falls_back_and_recovers(self):
        self.view()
        path=Path(self.config['state_path']);raw=path.read_bytes();path.unlink()
        failed=self.view()
        self.assertEqual((failed['state'],failed['continuity'],failed['payload']),('unavailable','source_unavailable',None))
        path.write_bytes(raw)
        self.assertEqual(self.view()['continuity'],'continuous')
        self.assertEqual(self.store.snapshot(1)['state'],'available')

    def test_rotation_and_truncation_require_explicit_new_journal(self):
        self.view()
        path=Path(self.config['receipts_path']);original=path.read_bytes()
        path.rename(self.root/'archive.jsonl');path.write_bytes(original)
        self.assertEqual(self.view()['continuity'],'receipt_file_rotated')
        self.assertEqual(self.view()['continuity'],'receipt_file_rotated')
        separate=journal.RecoveryStore(self.root/'new.sqlite',self.config,namespace='atlas',now_ns=lambda:self.now)
        separate.collect_once();self.assertEqual(separate.snapshot()['continuity'],'baseline')
        path.write_bytes(b'')
        separate.collect_once();self.assertEqual(separate.snapshot()['continuity'],'receipt_file_truncated')

    def test_restart_incarnation_and_reentry(self):
        self.view()
        self.state.update(managerIncarnation=OLD,receiptSequence=2)
        self.save([receipt(),receipt(2,incarnation=OLD)])
        changed=self.view()
        self.assertEqual((changed['continuity'],changed['state']),('manager_changed','partial'))
        self.assertEqual(self.view()['continuity'],'continuous')
        self.state.update(managerIncarnation=INC,receiptSequence=3)
        # Retain the same file and a valid bounded tail which omits the old INC
        # rows; persistent incarnation tracking still rejects its reentry.
        self.save([receipt(2,incarnation=OLD),receipt(3)])
        rejected=self.view();self.assertEqual(rejected['continuity'],'manager_incarnation_reentered')
        self.assertIsNone(rejected['payload'])

    def test_manager_watermark_regression_survives_reopen(self):
        self.state['receiptSequence']=5;self.save()
        self.view()
        self.store=journal.RecoveryStore(self.store.path,self.config,namespace='atlas',now_ns=lambda:self.now)
        self.state['receiptSequence']=4;self.save()
        self.assertEqual(self.view()['continuity'],'manager_sequence_regressed')

    def test_receipt_identity_and_sequence_identity_conflicts(self):
        self.view()
        # Same length avoids relying on the separate truncation guard.
        self.save([receipt(requestId='PRIVATE-request')])
        self.assertEqual(self.view()['continuity'],'receipt_identity_conflict')
        self.save([receipt(receiptId='f0000000-0000-4000-8000-000000000001')])
        self.assertEqual(self.view()['continuity'],'sequence_identity_conflict')

    def test_receipt_regression_disappearance_and_original_clock(self):
        self.state['receiptSequence']=9;self.save([receipt(9)])
        self.view()
        self.save([receipt(8)])
        self.assertEqual(self.view()['continuity'],'receipt_sequence_regressed')
        self.save([receipt(9,serviceId='other-service')])
        self.assertEqual(self.view()['continuity'],'receipt_disappeared')
        self.state['receiptSequence']=10
        self.save([receipt(10,observedAt='2026-11-30T12:00:00.122Z')])
        self.assertEqual(self.view()['continuity'],'receipt_clock_regressed')
        self.assertEqual(self.store.snapshot(1)['qualified_at_ns'],str(NOW))

    def test_declaration_mismatch_and_sensitive_fields_never_retained(self):
        self.view()
        self.save([receipt(declarationDigest='b'*64)])
        self.assertEqual(self.view()['source_reason'],'declaration_binding_changed')
        with self.store.db() as c:
            rows=str(c.execute('SELECT * FROM recovery_samples').fetchall())+str(c.execute('SELECT * FROM recovery_meta').fetchall())+str(c.execute('SELECT * FROM recovery_head').fetchall())
        for private in ('private-request',str(self.root),'unrelated-dependency','7434','stdout','cwd'):
            self.assertNotIn(private,rows)
        self.assertTrue(all(v=='unknown' for k,v in self.store.snapshot(1)['payload']['claims'].items() if k!='controls'))

    def test_future_clock_and_regression_do_not_poison_head(self):
        self.now=NOW-1
        self.assertEqual(self.view()['continuity'],'future_clock')
        self.now=NOW+100
        self.assertEqual(self.view()['continuity'],'baseline')
        self.now=NOW+10
        self.assertEqual(self.view()['continuity'],'clock_regression')
        self.now=NOW+200
        self.assertEqual(self.view()['continuity'],'continuous')

    def test_source_change_across_read_is_unavailable(self):
        original=source.collect
        def moving(*args,**kwargs):
            value=original(*args,**kwargs)
            self.state['receiptSequence']=2;self.save()
            return value
        with mock.patch.object(source,'collect',side_effect=moving):
            result=self.view()
        self.assertEqual(result['continuity'],'source_changed_during_collection')
        self.assertIsNone(result['payload'])

    def test_collection_outside_transaction_and_atomic_failure(self):
        original=source.collect
        def collect(*args,**kwargs):
            with self.store.db(write=True):pass
            return original(*args,**kwargs)
        with mock.patch.object(source,'collect',side_effect=collect):self.view()
        with self.store.db(write=True) as c:
            c.execute("CREATE TRIGGER reject_sample BEFORE INSERT ON recovery_samples BEGIN SELECT RAISE(ABORT,'fixture'); END")
        self.state['receiptSequence']=2;self.save([receipt(),receipt(2)])
        with self.assertRaises(sqlite3.IntegrityError):self.store.collect_once()
        with self.store.db() as c:
            self.assertEqual(json.loads(c.execute('SELECT value FROM recovery_head').fetchone()[0])['manager']['state_sequence'],1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM recovery_receipts').fetchone()[0],1)

    def test_contracts(self):
        from jsonschema import Draft202012Validator
        snapshot=json.loads((ROOT/'contracts/recovery-history-snapshot.schema.json').read_text())
        history=json.loads((ROOT/'contracts/recovery-history.schema.json').read_text())
        Draft202012Validator(snapshot).validate(self.store.snapshot())
        self.view();Draft202012Validator(snapshot).validate(self.store.snapshot())
        Draft202012Validator(history).validate(self.store.history())
        Path(self.config['state_path']).unlink();self.view()
        Draft202012Validator(snapshot).validate(self.store.snapshot())


class CoordinatorJobTests(unittest.TestCase):
    def test_explicit_jobs_share_existing_thread_when_sources_disabled(self):
        fake=SimpleNamespace(selections={},enabled=False)
        seen=[];done=threading.Event()
        def one():seen.append(threading.get_ident())
        def two():seen.append(threading.get_ident());done.set()
        c=sources.Coordinator(fake,extra_jobs={'first':dict(interval_seconds=5,collect=one),'second':dict(interval_seconds=5,collect=two)})
        c.start();self.assertTrue(done.wait(2));c.close()
        self.assertEqual(len(seen),2);self.assertEqual(len(set(seen)),1)
        self.assertNotEqual(seen[0],threading.get_ident());self.assertFalse(c.thread.is_alive())

    def test_failures_back_off_and_do_not_start_another_worker(self):
        def broken():raise OSError('PRIVATE')
        fake=SimpleNamespace(selections={},enabled=False)
        c=sources.Coordinator(fake,extra_jobs={'recovery':dict(interval_seconds=5,collect=broken)},monotonic=lambda:10)
        with self.assertRaises(OSError):c.once_extra('recovery')
        self.assertEqual(c.extra_due['recovery'],15)
        for jobs in ({'github':dict(interval_seconds=5,collect=broken)},{'x':dict(interval_seconds=True,collect=broken)},
                     {'x':dict(interval_seconds=5,collect=None)}):
            with self.assertRaises(ValueError):sources.Coordinator(fake,extra_jobs=jobs)
        c.close();c.once_extra('recovery')


if __name__=='__main__':unittest.main(verbosity=2)
