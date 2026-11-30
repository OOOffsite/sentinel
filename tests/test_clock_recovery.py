"""Regression coverage for docs/design/future-clock-recovery.md.

Synthetic journals only, through the public Store interface. Temporary files
follow TMPDIR. No Git, host paths, exporter or network.
"""
from contextlib import closing
import pathlib
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import sentinel

T = 1_800_000_000_000_000_000
SEC = 10**9
DAY = 86_400 * SEC
UINT64_MAX = 2**64 - 1
PRESENCE = 'openrig.seat.presence'
ACTIVITY = 'openrig.seat.activity'
NEEDS = 'openrig.seat.needs_input'
# Every schema object a 0.5.0 journal holds. Anything else was added later.
LEGACY_OBJECTS = {
    'meta', 'records', 'record_series', 'record_log_seq', 'sentinel_state',
    'sentinel_metric_heads', 'sentinel_metric_winners', 'sentinel_receipt_highs',
    'sentinel_record_insert', 'native_samples', 'native_sample_time', 'native_epochs',
}
CONFIG = {
    'version': '1.1.0', 'project_id': 'clock-fixture', 'title': 'SYNTHETIC clock fixture',
    'namespace': 'clock-fixture', 'ttl_seconds': 90, 'bindings': {},
    'roster': [{'seat': 'a.one', 'team': 'a', 'runtime': 'stub'}],
}


def metric(name, observed, label=None, value='1', node='n1', runtime=None):
    data = {'node_id': node}
    if label:
        data['label'] = label
    if runtime:
        data['runtime'] = runtime
    return {'kind': 'metric', 'namespace': 'clock-fixture', 'instance': 'synthetic',
            'observed_ns': str(observed), 'name': name, 'value': value, 'data': data}


def sample(observed, activity='working', **extra):
    return [metric(PRESENCE, observed, 'running', **extra),
            metric(ACTIVITY, observed, activity, **extra),
            metric(NEEDS, observed, value='0', **extra)]


class Journal:
    def __init__(self, path):
        self.path = path
        self.store = sentinel.Store(path, CONFIG)

    def put(self, received, rows):
        with patch.object(sentinel.time, 'time_ns', return_value=received):
            self.store.ingest(rows)
        return self.store.status()['cursor']

    def view(self, now, at=None):
        with patch.object(sentinel.time, 'time_ns', return_value=now):
            return self.store.snapshot(at)

    def seat(self, now, at=None, node='n1'):
        return next((s for s in self.view(now, at)['seats'] if s['node_id'] == node), None)

    def reopen(self):
        self.store = sentinel.Store(self.path, CONFIG)

    def sql(self, statement, args=()):
        with closing(sqlite3.connect(self.path)) as connection, connection:
            return connection.execute(statement, args).fetchall()

    def objects(self):
        rows = self.sql("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'")
        return {name: kind for kind, name in rows}

    def downgrade(self):
        """Leave exactly the 0.5.0 schema, as a journal written before this change."""
        order = {'trigger': 0, 'index': 1, 'view': 2, 'table': 3}
        for name, kind in sorted(self.objects().items(), key=lambda item: order[item[1]]):
            if name not in LEGACY_OBJECTS:
                self.sql(f'DROP {kind.upper()} "{name}"')


class ClockCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='sentinel-clock-')
        self.addCleanup(folder.cleanup)
        self.folder = pathlib.Path(folder.name)
        self.journal = Journal(self.folder / 'journal.sqlite')

    def fields(self, seat):
        return seat['presence'], seat['activity'], seat['needs_input']


class Admission(ClockCase):
    def test_source_time_equal_to_receipt_is_admitted(self):
        self.journal.put(T, sample(T))
        self.assertEqual(self.fields(self.journal.seat(T)), ('running', 'working', 'no'))

    def test_one_nanosecond_after_receipt_stays_excluded(self):
        self.journal.put(T, sample(T + 1))
        # Wall time has passed the source time; admission was decided at receipt.
        self.assertEqual(self.fields(self.journal.seat(T + SEC)), ('unknown',) * 3)

    def test_future_then_new_valid_sample_recovers(self):
        for bad in (T + DAY, UINT64_MAX):
            with self.subTest(observed=bad):
                journal = Journal(self.folder / f'{bad}.sqlite')
                journal.put(T, sample(bad, 'idle'))
                journal.put(T + SEC, sample(T + SEC, 'working'))
                self.assertEqual(self.fields(journal.seat(T + 2 * SEC)), ('running', 'working', 'no'))

    def test_future_after_good_is_unknown_not_the_older_value(self):
        self.journal.put(T, sample(T))
        self.journal.put(T + SEC, sample(T + DAY, 'idle'))
        self.assertEqual(self.fields(self.journal.seat(T + 2 * SEC)), ('unknown',) * 3)

    def test_future_samples_are_still_accepted_into_history(self):
        self.journal.put(T, sample(T + DAY))
        self.assertEqual(len(self.journal.store.history(0, 10)['rows']), 3)


class Blocking(ClockCase):
    def test_exact_duplicate_does_not_clear_a_block(self):
        good = sample(T)
        self.journal.put(T, good)
        blocked_at = self.journal.put(T + SEC, sample(T + DAY, 'idle'))
        self.assertEqual(self.journal.put(T + 2 * SEC, good), blocked_at)
        self.assertEqual(self.fields(self.journal.seat(T + 3 * SEC)), ('unknown',) * 3)
        self.journal.put(T + 4 * SEC, sample(T + 4 * SEC, 'idle'))
        self.assertEqual(self.fields(self.journal.seat(T + 5 * SEC)), ('running', 'idle', 'no'))

    def test_blocking_is_per_field(self):
        self.journal.put(T, sample(T))
        self.journal.put(T + SEC, [metric(ACTIVITY, T + DAY, 'idle')])
        self.assertEqual(self.fields(self.journal.seat(T + 2 * SEC)), ('running', 'unknown', 'no'))

    def test_inserted_order_decides_when_receipt_times_disagree(self):
        self.journal.put(T + 10 * SEC, sample(T + 10 * SEC))
        # Inserted later but stamped with an earlier receipt, and ahead of that receipt.
        self.journal.put(T + 5 * SEC, sample(T + 6 * SEC, 'idle'))
        self.assertEqual(self.fields(self.journal.seat(T + 11 * SEC)), ('unknown',) * 3)

    def test_witness_comes_from_the_blocked_field_not_a_newer_healthy_one(self):
        self.journal.put(T, sample(T, runtime='codex'))
        self.journal.put(T + SEC, [metric(NEEDS, T + DAY, value='1', runtime='claude-code')])
        self.journal.put(T + 2 * SEC, [metric(ACTIVITY, T + 2 * SEC, 'idle', runtime='codex')])
        seat = self.journal.seat(T + 3 * SEC)
        self.assertEqual(self.fields(seat), ('running', 'idle', 'unknown'))
        self.assertEqual((seat['sample_ns'], seat['runtime']), (str(T + DAY), 'claude-code'))

    def test_only_future_node_stays_listed_and_unknown_after_wall_time_passes(self):
        self.journal.put(T, sample(T + SEC))
        seat = self.journal.seat(T + 2 * SEC)
        self.assertIsNotNone(seat)
        self.assertEqual(self.fields(seat), ('unknown',) * 3)
        self.assertEqual(seat['sample_ns'], str(T + SEC))


class Replay(ClockCase):
    def build(self, journal):
        return [
            journal.put(T, sample(T)),
            journal.put(T + SEC, sample(T + DAY, 'idle')),
            journal.put(T + 2 * SEC, sample(T + 2 * SEC, 'needs-input')),
            journal.put(T + 3 * SEC, sample(T + 3 * SEC, node='n2')),
        ]

    def test_replay_uses_only_rows_at_or_before_the_cursor(self):
        first, blocked, recovered, second_node = self.build(self.journal)
        now = T + 10 * SEC
        self.assertEqual(self.journal.seat(now, first)['activity'], 'working')
        self.assertEqual(self.journal.seat(now, blocked)['activity'], 'unknown')
        self.assertEqual(self.journal.seat(now, recovered)['activity'], 'needs-input')
        self.assertIsNone(self.journal.seat(now, recovered, node='n2'))
        self.assertIsNotNone(self.journal.seat(now, second_node, node='n2'))

    def test_replay_is_stable_across_reopen(self):
        cursors = self.build(self.journal)
        before = [self.journal.view(T + 10 * SEC, c) for c in cursors]
        self.journal.reopen()
        self.assertEqual([self.journal.view(T + 20 * SEC, c) for c in cursors], before)


class Migration(ClockCase):
    ROWS = [(T, sample(T)), (T + SEC, sample(T + DAY, 'idle')),
            (T + 2 * SEC, [metric(PRESENCE, T + 2 * SEC, 'running')]),
            (T + 3 * SEC, sample(UINT64_MAX, node='n2'))]

    def views(self, journal):
        high = journal.store.status()['cursor']
        return [journal.view(T + 10 * SEC, c) for c in range(high + 1)] + [journal.view(T + 10 * SEC)]

    def legacy_journal(self):
        """Ingest normally, then strip the added objects: a 0.5.0 journal with the same rows."""
        old = Journal(self.folder / 'legacy.sqlite')
        for received, rows in self.ROWS:
            old.put(received, rows)
        old.downgrade()
        return old

    def legacy_state(self, journal):
        """Read only tables a 0.5.0 journal has; no Store code runs."""
        return (journal.objects(),
                journal.sql('SELECT * FROM records ORDER BY seq'),
                journal.sql('SELECT version,record_count,cursor,last_received_ns FROM sentinel_state'),
                journal.sql('SELECT * FROM sentinel_metric_heads ORDER BY node,name,label'),
                journal.sql('SELECT * FROM sentinel_metric_winners ORDER BY node,name,label,seq'))

    def insert_as_0_5_0(self, journal, received, row):
        journal.sql('INSERT INTO records(identity,received_ns,record,kind,node,name,label,observed_ns) '
                    'VALUES(?,?,?,?,?,?,?,?)',
                    (sentinel.digest(row), str(received), sentinel.canon(row), row['kind'],
                     row['data']['node_id'], row['name'], row['data'].get('label', ''), row['observed_ns']))

    def test_migrated_journal_matches_a_fresh_one(self):
        for received, rows in self.ROWS:
            self.journal.put(received, rows)
        old = self.legacy_journal()
        records = old.sql('SELECT * FROM records ORDER BY seq')
        old.reopen()
        self.assertEqual(old.sql('SELECT * FROM records ORDER BY seq'), records)
        self.assertEqual(old.sql('SELECT version FROM sentinel_state'), [(1,)])
        self.assertEqual(self.views(old), self.views(self.journal))
        # The expected recovery, so that two equally wrong projections cannot pass.
        self.assertEqual(old.seat(T + 10 * SEC)['presence'], 'running')
        self.assertEqual(old.seat(T + 10 * SEC, node='n2')['presence'], 'unknown')

    def test_interrupted_migration_rolls_back_and_can_be_retried(self):
        # Old-wheel behaviour is accepted outside this suite. This checks the
        # on-disk contract with SQL only until a migration has succeeded.
        old = self.legacy_journal()
        before = self.legacy_state(old)
        real_connect = sqlite3.connect
        denied = []

        def interrupted(*args, **kwargs):
            connection = real_connect(*args, **kwargs)

            def authorize(action, table, *_):
                if action == sqlite3.SQLITE_INSERT and table == 'sentinel_admitted_state':
                    denied.append(table)
                    return sqlite3.SQLITE_DENY
                return sqlite3.SQLITE_OK

            connection.set_authorizer(authorize)
            return connection

        with patch.object(sentinel.sqlite3, 'connect', interrupted):
            with self.assertRaises(sqlite3.DatabaseError):
                old.reopen()
        self.assertTrue(denied, 'the interruption never reached the marker write')
        self.assertEqual(self.legacy_state(old), before)

        # The 0.5.0 insert path and its trigger still work after the rollback.
        probe = metric(ACTIVITY, T + 20 * SEC, 'idle', node='n3')
        self.insert_as_0_5_0(old, T + 20 * SEC, probe)
        count, cursor = before[2][0][1], before[2][0][2]
        self.assertEqual(old.sql('SELECT record_count,cursor FROM sentinel_state'), [(count + 1, cursor + 1)])
        self.assertEqual(old.sql("SELECT seq FROM sentinel_metric_heads WHERE node='n3'"), [(cursor + 1,)])

        # A later open migrates, including the row written in between.
        old.reopen()
        self.assertIn('sentinel_admitted_state', old.objects())
        self.assertEqual(old.seat(T + 21 * SEC, node='n3')['activity'], 'unknown')  # presence unsampled
        self.assertEqual(old.seat(T + 21 * SEC)['presence'], 'running')
        self.assertEqual(old.view(T + 21 * SEC)['cursor'], cursor + 1)

    def test_unknown_marker_version_is_refused_without_changes(self):
        self.journal.put(T, sample(T))
        self.assertIn('sentinel_admitted_state', self.journal.objects())
        self.journal.sql('UPDATE sentinel_admitted_state SET version=99')
        before = (self.journal.objects(), self.journal.sql('SELECT * FROM records'))
        with self.assertRaises(ValueError):
            self.journal.reopen()
        self.assertEqual((self.journal.objects(), self.journal.sql('SELECT * FROM records')), before)


class UnaffectedJournal(ClockCase):
    """Guards that must pass before and after: no row is ahead of its receipt."""

    def test_late_equal_null_and_stale_behaviour_is_unchanged(self):
        self.journal.put(T + 5 * SEC, sample(T + 5 * SEC, 'working', runtime='codex'))
        self.journal.put(T + 6 * SEC, sample(T + SEC, 'idle'))  # late arrival does not win
        seat = self.journal.seat(T + 7 * SEC)
        self.assertEqual(seat, {
            'node_id': 'n1', 'seat': None, 'team': 'unmapped', 'runtime': 'codex',
            'presence': 'running', 'activity': 'working', 'needs_input': 'no',
            'sample_ns': str(T + 5 * SEC)})
        self.journal.put(T + 8 * SEC, [metric(NEEDS, T + 8 * SEC, value=None)])
        self.assertEqual(self.journal.seat(T + 9 * SEC)['needs_input'], 'unknown')
        self.assertEqual(self.fields(self.journal.seat(T + 200 * SEC)), ('unknown',) * 3)


if __name__ == '__main__':
    unittest.main()
