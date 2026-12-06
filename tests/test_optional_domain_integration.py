"""Synthetic optional-domain integration; no consumer journals or live sources."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_module import CFG, INSTANCE, NAMESPACE, log, s
from test_task_evidence import CFG as TASK_CFG, NOW, sample as task_sample, wire as task_wire
from test_fleet_evidence import config as fleet_config, payload as fleet_payload, envelope as fleet_wire
from test_recovery_evidence import receipt, INC, DIGEST
from test_namespaces import fetch
from test_namespace_sources import running
import namespaces


def declared_fleet():
    return {**fleet_config(), 'project_id': CFG['project_id'], 'namespace': NAMESPACE,
            'instance_id': INSTANCE, 'rig_id': TASK_CFG['rig_id'], 'rig_name': TASK_CFG['rig_name']}


def fleet_sample():
    config = declared_fleet()
    value = fleet_payload()
    value.update({key: config[key] for key in ('project_id', 'namespace', 'instance_id', 'rig_id', 'rig_name')})
    value.update(scope_revision=s.fleet_evidence.digest(s.fleet_evidence.validate_config(config)),
                 observed_ns=str(NOW - 1))
    return value


def combined():
    value = log(NOW - 1)
    scopes = value['resourceLogs'][0]['scopeLogs']
    scopes.extend(task_wire(task_sample())['resourceLogs'][0]['scopeLogs'])
    # Only the scope is appended; all three use the receiver's exact resource identity.
    scopes.extend(fleet_wire(fleet_sample())['resourceLogs'][0]['scopeLogs'])
    return value


@contextmanager
def single_receiver(store):
    """Run an ephemeral loopback fixture with source collection disabled."""
    created = threading.Event()
    holder = {}
    constructor = s.ThreadingHTTPServer
    def factory(address, handler):
        server = constructor(address, handler)
        holder['server'] = server
        created.set()
        return server
    no_collection = SimpleNamespace(start=lambda: None, close=lambda: None)
    with patch.object(s, 'ThreadingHTTPServer', factory):
        thread = threading.Thread(target=s.server, args=(store, 0),
                                  kwargs={'evidence_coordinator': no_collection}, daemon=True)
        thread.start()
        if not created.wait(3):
            raise AssertionError('fixture server construction timed out')
        server = holder['server']
        try:
            yield f'http://127.0.0.1:{server.server_port}', {'Host': '127.0.0.1:0'}
        finally:
            server.shutdown()
            thread.join(3)
            if thread.is_alive():
                raise AssertionError('fixture server did not stop')


class OptionalDomains(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        state = self.root / 'state.json'
        receipts = self.root / 'recovery-receipts.jsonl'
        state.write_text(json.dumps(dict(version=2, managerIncarnation=INC, receiptSequence=1,
                                        owned={}, subscriptions={}, requests={}, recovery={}, audit=[])))
        receipts.write_text(json.dumps(receipt(projectId=CFG['project_id'])) + '\n')
        self.recovery = dict(schema=s.recovery_store.source.CONFIG_SCHEMA, project_id=CFG['project_id'],
                             state_path=str(state), receipts_path=str(receipts), ttl_seconds=90,
                             services=[dict(service_id='api', declaration_sha256=DIGEST)])
        self.options = dict(task_config=TASK_CFG, fleet_config=declared_fleet(),
                            recovery_config=self.recovery, recovery_interval=15, metric_details=True)
        self.store = s.Store(self.root / 'source.sqlite3', CFG, **self.options)

    def read(self, base, path, headers=None):
        status, _, raw = fetch(base + path, headers)
        return status, json.loads(raw)

    def registry(self, **extra):
        return {'version': '1.1.0', 'namespaces': [
            {'id': NAMESPACE, 'display_name': 'Fixture', 'config': CFG, **self.options, **extra},
            {'id': 'second', 'display_name': 'Unconfigured',
             'config': {**CFG, 'namespace': 'second', 'project_id': 'second'}}]}

    def test_ordinary_task_fleet_batch_is_atomic_and_retry_is_idempotent(self):
        value = combined()
        self.store.ingest_payload('logs', value)
        self.store.ingest_payload('logs', value)
        self.assertEqual(self.store.status()['record_count'], 1)
        self.assertEqual(self.store.tasks.counters()['task_revision'], 1)
        self.assertEqual(self.store.fleet.counters()['fleet_revision'], 1)
        with self.store.db() as connection:
            stamps = [connection.execute(f'SELECT received_ns FROM {table}').fetchone()[0]
                      for table in ('records', 'task_samples', 'fleet_samples')]
        self.assertEqual(len(set(stamps)), 1)
        self.assertEqual(self.store.recovery.counters()['recovery_revision'], 0)

    def test_late_fleet_failure_rolls_back_ordinary_and_task_rows(self):
        with patch.object(self.store.fleet, 'ingest', side_effect=ValueError('fixture rejection')):
            with self.assertRaises(ValueError):
                self.store.ingest_payload('logs', combined())
        self.assertEqual(self.store.status()['record_count'], 0)
        self.assertEqual(self.store.tasks.counters()['task_revision'], 0)
        self.assertEqual(self.store.fleet.counters()['fleet_revision'], 0)
        # A later retry can commit all domains after the failed transaction.
        self.store.ingest_payload('logs', combined())
        self.assertEqual(self.store.fleet.counters()['fleet_revision'], 1)

    def test_foreign_fleet_rejected_before_any_domain_commits(self):
        value = combined()
        field = value['resourceLogs'][0]['scopeLogs'][-1]['logRecords'][0]['attributes'][0]['value']
        payload = json.loads(field['stringValue']); payload['namespace'] = 'second'
        field['stringValue'] = json.dumps(payload)
        with self.assertRaises(ValueError):
            self.store.ingest_payload('logs', value)
        self.assertEqual(self.store.status()['record_count'], 0)
        self.assertEqual(self.store.tasks.counters()['task_revision'], 0)
        self.assertEqual(self.store.fleet.counters()['fleet_revision'], 0)

    def test_single_routes_keep_domain_cursors_and_strict_queries(self):
        self.store.ingest_payload('logs', combined())
        with single_receiver(self.store) as (base, headers):
            for resource, revision in (('fleet', 1), ('recovery', 0)):
                with self.subTest(resource=resource):
                    status, value = self.read(base, '/api/v4/' + resource, headers)
                    self.assertEqual(status, 200)
                    self.assertEqual((value['namespace'], value['revision']), (NAMESPACE, revision))
                    self.assertEqual(self.read(base, '/api/v4/' + resource + '?at=0', headers)[1]['revision'], 0)
                    for query in ('?at=-1', '?at=1&at=2', '?after=0', '?at=00'):
                        self.assertEqual(self.read(base, '/api/v4/' + resource + query, headers)[0], 400)
            for resource in ('fleet-history', 'recovery-history'):
                self.assertEqual(self.read(base, '/api/v4/' + resource + '?after=0&limit=1', headers)[0], 200)
                self.assertEqual(self.read(base, '/api/v4/' + resource + '?limit=101', headers)[0], 400)
            self.assertEqual(self.read(base, '/api/v4/archive', headers)[0], 404)

    def test_shared_routes_are_isolated_and_do_not_publish_private_config(self):
        registry = namespaces.Registry(self.root / 'shared', self.registry())
        registry.store(NAMESPACE).ingest_payload('logs', combined())
        with running(registry) as base:
            for resource in ('fleet', 'fleet-history', 'recovery', 'recovery-history'):
                path = '/api/v4/namespaces/' + NAMESPACE + '/' + resource
                status, value = self.read(base, path)
                self.assertEqual(status, 200)
                self.assertEqual(value['namespace'], NAMESPACE)
                self.assertEqual(self.read(base, path + '?foreign=1')[0], 400)
                for other in ('second', 'missing'):
                    self.assertEqual(self.read(base, '/api/v4/namespaces/' + other + '/' + resource)[0], 404)
            self.assertEqual(self.read(base, '/api/v4/namespaces/' + NAMESPACE + '/archive')[0], 404)
            discovery = self.read(base, '/api/v1/namespaces')[1]
            for private in ('state_path', 'receipts_path', 'fleet_config', 'root_ids'):
                self.assertNotIn(private, json.dumps(discovery))

    def test_recovery_collection_is_explicit_and_uses_one_existing_coordinator(self):
        plain = s.Store(self.root / 'plain.sqlite3', CFG)
        self.assertEqual(plain.collection_jobs(), {})
        self.assertEqual(self.store.recovery.counters()['recovery_revision'], 0)
        jobs = self.store.collection_jobs()
        self.assertEqual(set(jobs), {'recovery'})
        self.assertEqual(jobs['recovery']['interval_seconds'], 15)
        jobs['recovery']['collect']()
        self.assertEqual(self.store.recovery.counters()['recovery_revision'], 1)
        registry = namespaces.Registry(self.root / 'coordinator', self.registry())
        starts, closes, created = [], [], []
        def factory(store, *, extra_jobs):
            created.append((store, extra_jobs))
            return SimpleNamespace(start=lambda: starts.append(1), close=lambda: closes.append(1))
        registry.start(factory); registry.start(factory)
        self.assertEqual(len(created), 1)
        self.assertEqual(set(created[0][1]), {'recovery'})
        self.assertEqual(starts, [1])
        registry.close()
        self.assertEqual(closes, [1])

    def test_archive_adoption_is_explicit_and_preserves_other_domains(self):
        try:
            import tiered_archive as archive
            import duckdb  # noqa: F401
        except ImportError:
            self.skipTest('install archive extra')
        missing = self.root / 'not-migrated'
        with self.assertRaises((ValueError, sqlite3.Error)):
            s.make_store(missing / 'journal.sqlite3', CFG, archive_directory=missing, **self.options)
        self.assertFalse(missing.exists())
        with self.assertRaises(ValueError):
            s.make_store(self.root / 'no-auto.sqlite3', CFG, archive_interval=30)
        self.assertFalse((self.root / 'no-auto.sqlite3').exists())
        self.store.ingest_payload('logs', combined())
        self.store.collection_jobs()['recovery']['collect']()
        destination = self.root / 'archived'
        migrated = archive.migrate(self.store.path, destination, CFG, offline=True, **self.options)
        adopted = s.make_store(migrated.path, CFG, archive_directory=destination, **self.options)
        self.assertEqual(adopted.fleet.counters()['fleet_revision'], 1)
        self.assertEqual(adopted.tasks.counters()['task_revision'], 1)
        self.assertEqual(adopted.recovery.counters()['recovery_revision'], 1)
        self.assertTrue(adopted.capture_metric_details)
        self.assertEqual(set(adopted.collection_jobs()), {'recovery'})
        scheduled = s.make_store(migrated.path, CFG, archive_directory=destination,
                                 archive_interval=300, **self.options)
        self.assertEqual(set(scheduled.collection_jobs()), {'recovery', 'archive'})
        self.assertEqual(scheduled.collection_jobs()['archive']['interval_seconds'], 300)
        with self.assertRaises(ValueError):
            s.make_store(self.root / 'wrong.sqlite3', CFG, archive_directory=destination, **self.options)
        with single_receiver(adopted) as (base, headers):
            self.assertEqual(self.read(base, '/api/v4/archive', headers)[0], 200)
            self.assertEqual(self.read(base, '/api/v4/archive?at=1', headers)[0], 400)
        registry = namespaces.Registry(self.root / 'archive-shared', self.registry(archive_directory=str(destination)))
        with running(registry) as base:
            status, value = self.read(base, '/api/v4/namespaces/' + NAMESPACE + '/archive')
            self.assertEqual(status, 200)
            self.assertEqual(value['project_id'], CFG['project_id'])
            self.assertEqual(self.read(base, '/api/v4/namespaces/second/archive')[0], 404)

    def test_binding_preview_accepts_legacy_journal_without_projection_table(self):
        import config_epochs
        legacy = self.root / 'pre-projection.sqlite3'
        config = self.root / 'legacy-config.json'
        config.write_text(json.dumps(CFG))
        with closing(sqlite3.connect(legacy)) as connection, connection:
            connection.execute('CREATE TABLE meta (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
            connection.execute('INSERT INTO meta VALUES(?,?)', ('config', s.digest(CFG)))
            connection.execute('CREATE TABLE records (seq INTEGER PRIMARY KEY AUTOINCREMENT, identity TEXT UNIQUE NOT NULL,received_ns TEXT NOT NULL,record TEXT NOT NULL,kind TEXT NOT NULL,node TEXT,name TEXT NOT NULL,label TEXT NOT NULL,observed_ns TEXT NOT NULL)')
            row = s.norm('logs', log(NOW - 1), NAMESPACE)[0]
            connection.execute('INSERT INTO records VALUES(?,?,?,?,?,?,?,?,?)',
                               (7, s.digest(row), str(NOW), s.canon(row), row['kind'], None,
                                row['name'], '', row['observed_ns']))
        before = legacy.read_bytes()
        operation = self.root / 'legacy-operation'
        plan = config_epochs.preview(legacy, config, {}, operation)
        self.assertEqual(plan['expected_generation'], 0)
        self.assertEqual(plan['start_seq'], 8)
        self.assertEqual(plan['new_config']['bindings'], {})
        self.assertEqual(legacy.read_bytes(), before)
        self.assertFalse(operation.exists())
        with closing(sqlite3.connect(legacy)) as connection:
            self.assertIsNone(connection.execute("SELECT name FROM sqlite_master WHERE name='sentinel_state'").fetchone())

    def test_interrupted_migration_keeps_original_fleet_admission_custody(self):
        try:
            import tiered_archive as archive
            import duckdb  # noqa: F401
        except ImportError:
            self.skipTest('install archive extra')
        # The source deliberately predates fleet adoption. The staging receipt,
        # rather than an existing fleet table, must pin the new admission policy.
        plain = s.Store(self.root / 'before-fleet.sqlite3', CFG)
        destination = self.root / 'fleet-migration'
        declared = declared_fleet()
        with patch.object(archive.sentinel, 'Store', side_effect=RuntimeError('fixture interruption before initialization')):
            with self.assertRaisesRegex(RuntimeError, 'before initialization'):
                archive.migrate(plain.path, destination, CFG, fleet_config=declared, offline=True)
        stage = destination.with_name('.' + destination.name + '.archive-migration')
        self.assertTrue((stage / 'migration.json').is_file())
        self.assertFalse((stage / 'initialized.json').exists())
        changed = {**declared, 'skill_ids': []}
        with self.assertRaisesRegex(archive.ArchiveUnavailable, 'staging ownership mismatch'):
            archive.migrate(plain.path, destination, CFG, fleet_config=changed, offline=True)
        self.assertFalse(destination.exists())
        resumed = archive.migrate(plain.path, destination, CFG, fleet_config=declared, offline=True)
        self.assertEqual(resumed.fleet.config, s.fleet_evidence.validate_config(declared))
        self.assertIsNone(s.Store(plain.path, CFG).fleet)


if __name__ == '__main__':
    unittest.main()
