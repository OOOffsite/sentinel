"""Synthetic contract and legacy-parity checks for the current binding read."""
import copy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import binding_state
import sentinel

NOW = 1_800_000_000_000_000_000
CONFIG = {'version': '1.1.0', 'project_id': 'binding-fixture', 'title': 'Fixture',
          'namespace': 'alpha', 'ttl_seconds': 90,
          'bindings': {'node-a': 'team.lead', 'node-b': 'team.review'},
          'roster': [{'seat': 'team.lead', 'team': 'team', 'runtime': 'codex'},
                     {'seat': 'team.review', 'team': 'team', 'runtime': 'stub'}]}


def metric(field, label=None, value='1', observed=NOW - 1, node='node-a', runtime='codex'):
    return {'kind': 'metric', 'namespace': 'alpha', 'instance': 'producer-fixture',
            'observed_ns': str(observed), 'name': 'openrig.seat.' + field,
            'value': value, 'data': {'node_id': node,
                                   **({'label': label} if label is not None else {}),
                                   **({'runtime': runtime} if runtime is not None else {})}}


class BindingStateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = sentinel.Store(Path(self.temp.name) / 'journal.sqlite3', CONFIG)
        self.clock = patch.object(sentinel.time, 'time_ns', return_value=NOW)
        self.clock.start(); self.addCleanup(self.clock.stop)
        self.validator = Draft202012Validator(json.loads(
            (ROOT / 'contracts/binding-state.schema.json').read_text()))

    def read(self):
        frame = self.store.binding_state('receiver-fixture', '0.8.1a0')
        self.validator.validate(frame)
        return frame

    def test_empty_returns_all_configured_bindings_without_observations(self):
        frame = self.read()
        self.assertEqual(frame['observation_cursor'], 0)
        self.assertEqual(frame['configuration'], {
            'schema_version': '1.1.0', 'generation': 0, 'digest': sentinel.digest(CONFIG),
            'effective_from_seq': 0, 'origin': 'startup_baseline', 'operation_id': None,
            'ttl_seconds': 90})
        self.assertEqual(frame['producer'], {'state': 'absent', 'instance': None,
                                             'metric_source_boot': None})
        self.assertEqual([row['node_id'] for row in frame['bindings']], ['node-a', 'node-b'])
        for row in frame['bindings']:
            self.assertFalse(row['observed'])
            self.assertIsNone(row['runtime']); self.assertIsNone(row['sample_ns'])
            for field in row['fields'].values():
                self.assertEqual(field['value'], 'unknown')
                self.assertEqual(field['reason'], 'no_sample')
                self.assertEqual(field['support'], [])
                self.assertIsNone(field['source_ns']); self.assertIsNone(field['blocker'])

    def test_support_retains_full_cohorts_and_original_runtime(self):
        rows = [metric('presence', label, '1' if label == 'running' else '0', runtime='pi')
                for label in sorted(sentinel.PRES)]
        rows += [metric('activity', label, '1' if label == 'working' else '0', runtime='pi')
                 for label in sorted(sentinel.ACT)]
        rows += [metric('needs_input', value='0', runtime='pi')]
        self.store.ingest(rows)
        frame = self.read(); bound = frame['bindings'][0]
        self.assertEqual(bound['declared_runtime'], 'codex')
        self.assertEqual(bound['runtime'], 'pi')
        self.assertEqual(bound['presence'], 'running')
        self.assertEqual(bound['activity'], 'working')
        self.assertEqual(bound['needs_input'], 'no')
        for field, count in [('presence', 5), ('activity', 4), ('needs_input', 1)]:
            view = bound['fields'][field]
            self.assertEqual(len(view['support']), count)
            self.assertEqual(view['support_freshness'], 'fresh')
            for point in view['support']:
                self.assertEqual(point['observed_ns'], str(NOW - 1))
                self.assertEqual(point['received_ns'], str(NOW))
                self.assertEqual(point['instance'], 'producer-fixture')
                self.assertTrue(point['received_under_current_config'])
        summary = {key: bound[key] for key in self.store.snapshot()['seats'][0]}
        self.assertEqual(summary, self.store.snapshot()['seats'][0])

    def test_independent_field_freshness_and_activity_dependency(self):
        self.store.ingest([metric('presence', 'running', observed=NOW - 91 * 10**9),
                           metric('activity', 'working')])
        row = self.read()['bindings'][0]
        self.assertEqual(row['presence'], 'unknown')
        self.assertEqual(row['activity'], 'unknown')
        self.assertEqual(row['fields']['presence']['reason'], 'stale')
        self.assertEqual(row['fields']['activity']['reason'], 'fresh')
        self.assertTrue(row['fields']['activity']['suppressed_by_presence'])
        self.assertEqual(row['fields']['activity']['support'][0]['label'], 'working')

    def test_blocker_remains_distinct_from_admitted_support_and_legacy_parity(self):
        self.store.ingest([metric('presence', 'running'), metric('activity', 'working')])
        self.store.ingest([metric('activity', 'idle', observed=NOW + 1)])
        row = self.read()['bindings'][0]
        field = row['fields']['activity']
        self.assertEqual(field['reason'], 'future_at_receipt')
        self.assertEqual(field['support'][0]['label'], 'working')
        self.assertEqual(field['blocker']['label'], 'idle')
        self.assertEqual(field['blocker']['observed_ns'], str(NOW + 1))
        self.assertEqual(field['value'], 'unknown')
        self.assertEqual({key: row[key] for key in self.store.snapshot()['seats'][0]},
                         self.store.snapshot()['seats'][0])

    def test_external_authority_is_not_collected_and_contract_is_closed(self):
        frame = self.read()
        self.assertEqual(frame['external_lineage'], {
            'state': 'unavailable', 'reason': 'not_collected', 'declaration_digest': None,
            'source_map_digest': None, 'owner_witness': None})
        paths = [(), ('configuration',), ('producer',), ('external_lineage',),
                 ('bindings', 0), ('bindings', 0, 'fields'),
                 ('bindings', 0, 'fields', 'presence')]
        for path in paths:
            bad = copy.deepcopy(frame); target = bad
            for key in path: target = target[key]
            target['bindingAuthorized'] = True
            self.assertFalse(self.validator.is_valid(bad), path)

    def test_response_limit_is_an_encoded_byte_refusal(self):
        frame = self.read(); encoded_size = len(sentinel.canon(frame).encode())
        with patch.object(binding_state, 'MAX_RESPONSE_BYTES', encoded_size):
            self.assertEqual(self.read(), frame)
        with patch.object(binding_state, 'MAX_RESPONSE_BYTES', encoded_size - 1):
            with self.assertRaises(sqlite3.OperationalError): self.read()

    def test_corrupt_same_generation_legacy_digest_refuses(self):
        with sqlite3.connect(self.store.path) as connection:
            connection.execute("UPDATE meta SET value=? WHERE key='config'", ('0' * 64,))
        with self.assertRaises(sqlite3.OperationalError): self.read()

    def test_unsafe_integer_cursor_refuses_without_rounding(self):
        with sqlite3.connect(self.store.path) as connection:
            connection.execute('UPDATE sentinel_state SET cursor=? WHERE id=1',
                               (sentinel.MAX_SAFE + 1,))
        with self.assertRaises(sqlite3.OperationalError): self.read()


if __name__ == '__main__':
    unittest.main()
