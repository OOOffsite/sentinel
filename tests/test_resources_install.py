"""Exclusive instruction adoption uses the existing project ownership transaction."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import onboarding as setup
import suite_install as suite


class ResourcesInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sentinel-resources-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'project with spaces'
        self.root.mkdir()

    def write(self, path, raw, root=None):
        target = (root or self.root) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        return target

    def snapshot(self, root=None):
        root = root or self.root
        return {path.relative_to(root).as_posix(): path.read_bytes()
                for path in root.rglob('*') if path.is_file()}

    def initial(self, **options):
        defaults = dict(project_id='example', namespace='example-local', port=8787,
                        skill_targets=['agents', 'claude'])
        defaults.update(options)
        return setup.plan_resources(self.root, **defaults)

    def install(self, **options):
        plan = self.initial(**options)
        setup.apply(plan)
        return plan

    def custom_files(self):
        files = {'config/sentinel-receiver.json': b'{"custom":true}\n',
                 'rosters/custom.json': b'[{"seat":"custom.observer"}]\n',
                 'exporter/checkpoint.json': b'{"immutable":"checkpoint"}\n',
                 '.unh/services.json': b'{"state":"explicitly-stopped"}\n',
                 setup.SETTINGS: b'{"permissions":{"deny":["Bash(unsafe)"]},"hooks":{"Stop":[]}}\n',
                 '.sentinel/journal.sqlite3': b'operator-owned journal',
                 '.agents/skills/custom/SKILL.md': b'foreign skill'}
        for path, content in files.items():
            self.write(path, content)
        return files

    def test_preview_is_pure_complete_and_has_no_receiver_startup_commands(self):
        before = self.custom_files()
        plan = self.initial()
        self.assertEqual(self.snapshot(), before)
        public = plan.public()
        inventory = public['suite_inventory']
        self.assertEqual(inventory['schema_version'], suite.RESOURCE_SCHEMA)
        self.assertEqual(inventory['profile'], 'resources-only')
        self.assertEqual(inventory['context'], {'project_id': 'example', 'namespace': 'example-local', 'port': 8787})
        self.assertEqual(inventory['skill_targets'], ['agents', 'claude'])
        self.assertEqual(len(inventory['files']), 24)
        paths = {row['destination'] for row in inventory['files']}
        self.assertEqual({c.path for c in plan.changes}, paths | {suite.INVENTORY, setup.RECEIPT})
        self.assertEqual({p for p, _ in plan.checks}, paths | {suite.INVENTORY, setup.RECEIPT})
        self.assertEqual(public['next_commands'], [])
        self.assertEqual(public['hook_changes'], {'add': {}, 'remove': {}})
        for flag in ('starts_services', 'receiver_verified', 'hooks_verified', 'executable_verified',
                     'runtime_verified', 'global_settings', 'binds_agents'):
            self.assertIs(public[flag], False)

    def test_lifecycle_preserves_custom_files_and_retains_only_profile_on_removal(self):
        custom = self.custom_files()
        plan = self.install()
        self.assertEqual(setup.plan_resources(self.root).changes, ())
        self.assertEqual(setup.plan_resources(self.root).suite_inventory, plan.suite_inventory)
        self.assertTrue(setup.verify_resources(self.root)['resources_valid'])
        self.assertEqual(setup.doctor(self.root), setup.verify_resources(self.root))
        for path in setup.DATA | {'.sentinel/hook_capture.py'}:
            self.assertFalse((self.root / path).exists())
        inventory = (self.root / suite.INVENTORY).read_bytes()
        removal = setup.plan_resources_remove(self.root)
        self.assertEqual(removal.public()['retained_metadata'], [suite.INVENTORY])
        setup.apply(removal)
        self.assertEqual((self.root / suite.INVENTORY).read_bytes(), inventory)
        receipt = setup.ledger(self.root)
        self.assertEqual(receipt['files'], {suite.INVENTORY: setup.sha(inventory)})
        self.assertEqual(receipt['state'], 'removed')
        self.assertEqual(setup.plan_resources_remove(self.root).changes, ())
        state = setup.verify_resources(self.root)
        self.assertTrue(state['resources_valid'])
        self.assertEqual(state['installation'], 'removed')
        self.assertEqual(state['retained_metadata'], [suite.INVENTORY])
        setup.apply(setup.plan_resources(self.root))
        self.assertTrue(setup.verify_resources(self.root)['resources_valid'])
        self.assertEqual(setup.ledger(self.root)['state'], 'installed')
        for path, raw in custom.items():
            self.assertEqual((self.root / path).read_bytes(), raw)

    def test_all_operations_read_only_resources_and_their_ownership_records(self):
        self.custom_files()
        for path in setup.DATA | {'.sentinel/hook_capture.py'}:
            self.write(path, b'not even valid receiver data')
        original = setup.read
        def guarded(root, path):
            self.assertIn(path, suite.OWNED | {setup.RECEIPT})
            return original(root, path)
        with patch.object(setup, 'read', side_effect=guarded), \
                patch.object(setup, 'setup_config', side_effect=AssertionError('receiver read')), \
                patch.object(setup, 'merge_hooks', side_effect=AssertionError('hook mutation')):
            self.install(skill_targets=['claude'])
            setup.plan_resources(self.root)
            setup.verify_resources(self.root)
            setup.doctor(self.root)
            setup.apply(setup.plan_resources_remove(self.root))
            setup.verify_resources(self.root)
            setup.apply(setup.plan_resources(self.root))

    def test_independent_targets_update_without_a_hook_harness(self):
        self.install(skill_targets=['claude'])
        self.assertFalse((self.root / '.agents').exists())
        self.assertEqual(len(list((self.root / '.claude/skills').glob('*/SKILL.md'))), 5)
        update = setup.plan_resources(self.root, skill_targets=['agents'])
        self.assertEqual(update.suite_inventory['skill_targets'], ['agents'])
        self.assertEqual(len(update.suite_inventory['files']), 19)
        setup.apply(update)
        self.assertEqual(len(list((self.root / '.agents/skills').glob('*/SKILL.md'))), 5)
        self.assertEqual(list((self.root / '.claude/skills').glob('*/SKILL.md')), [])
        self.assertFalse((self.root / setup.SETTINGS).exists())
        self.assertTrue(setup.verify_resources(self.root)['resources_valid'])

    def test_first_adoption_requires_explicit_valid_context_and_targets(self):
        invalid = [dict(project_id=None), dict(namespace=None), dict(port=None), dict(skill_targets=None),
                   dict(project_id='Not-a-slug'), dict(namespace='unsafe/namespace'), dict(port=True),
                   dict(port=1023), dict(port=65536), dict(skill_targets=[]), dict(skill_targets=['codex']),
                   dict(skill_targets=['agents', 'agents']), dict(skill_targets='agents')]
        for options in invalid:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.initial(**options)
        self.assertEqual(self.snapshot(), {})
        plan = self.initial(skill_targets=['claude', 'agents'])
        self.assertEqual(plan.suite_inventory['skill_targets'], ['agents', 'claude'])

    def test_mcp_selection_is_inert_explicit_and_preserved_with_context_changes(self):
        command = '/not installed/bin/sentinel-mcp'
        self.install(mcp_command=command, mcp_mode='shared')
        self.assertFalse(Path(command).exists())
        self.assertEqual(setup.plan_resources(self.root).changes, ())
        update = setup.plan_resources(self.root, port=9010, namespace='other-local', project_id='other')
        setup.apply(update)
        fragment = json.loads((self.root / suite.MCP).read_text())
        self.assertEqual(fragment, suite.mcp_fragment({'command': command, 'mode': 'shared'},
                                                     'other', 'other-local', 9010))
        update = setup.plan_resources(self.root, mcp_command='/new/bin/sentinel-mcp', mcp_mode='legacy')
        setup.apply(update)
        self.assertEqual(update.suite_inventory['mcp'], {'command': '/new/bin/sentinel-mcp', 'mode': 'legacy'})
        setup.apply(setup.plan_resources(self.root, no_mcp=True))
        self.assertFalse((self.root / suite.MCP).exists())
        self.assertIsNone(setup.plan_resources(self.root).suite_inventory['mcp'])
        self.assertFalse((self.root / '.mcp.json').exists())
        self.assertFalse((self.root / '.codex').exists())

    def test_mcp_validation_never_falls_back_to_path_or_receiver_defaults(self):
        for options in (dict(mcp_mode='shared'), dict(mcp_command='sentinel-mcp'),
                        dict(mcp_command='/bad/../bin/sentinel-mcp'), dict(mcp_command='/bad\ncommand'),
                        dict(mcp_command='/bin/sentinel-mcp', no_mcp=True),
                        dict(mcp_command='/bin/sentinel-mcp', mcp_mode='invalid'),
                        dict(mcp_command='/bin/sentinel-mcp', mcp_mode='shared', namespace='Legacy.Name')):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.initial(**options)
        self.assertEqual(self.snapshot(), {})

    def test_unselected_foreign_paths_are_ignored_and_selected_collisions_refused(self):
        outside = self.base / 'outside'
        outside.mkdir()
        (self.root / '.agents').symlink_to(outside, target_is_directory=True)
        foreign = self.write('foreign.json', b'foreign', root=outside)
        (self.root / '.sentinel').mkdir()
        (self.root / suite.MCP).hardlink_to(foreign)
        self.install(skill_targets=['claude'])
        self.assertTrue(setup.verify_resources(self.root)['resources_valid'])
        with self.assertRaisesRegex(ValueError, 'symlink'):
            setup.plan_resources(self.root, skill_targets=['agents'])
        with self.assertRaisesRegex(ValueError, 'linked'):
            setup.plan_resources(self.root, mcp_command='/bin/sentinel-mcp')
        setup.apply(setup.plan_resources_remove(self.root))
        self.assertEqual(foreign.read_bytes(), b'foreign')

    def test_fresh_collision_is_refused_even_for_identical_source_bytes(self):
        plan = self.initial()
        destination = '.agents/skills/sentinel-monitor/SKILL.md'
        content = next(c.after for c in plan.changes if c.path == destination)
        self.write(destination, content)
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'unmanaged resource'):
            self.initial()
        self.assertEqual(self.snapshot(), before)

    def test_legacy_installed_and_removed_ledgers_cannot_be_adopted(self):
        for options in ({}, {'suite': 'full'}, {'harness': 'claude-code', 'suite': 'full'}):
            for remove in (False, True):
                with self.subTest(options=options, removed=remove):
                    root = self.base / f'legacy-{len(list(self.base.iterdir()))}'
                    root.mkdir()
                    setup.apply(setup.plan_init(root, 'example', 'example-local', **options))
                    if remove:
                        setup.apply(setup.plan_remove(root))
                    before = self.snapshot(root)
                    with self.assertRaisesRegex(ValueError, 'legacy or mixed'):
                        setup.plan_resources(root, 'example', 'example-local', 8787, ['agents'])
                    with self.assertRaises(ValueError):
                        setup.plan_resources_remove(root)
                    self.assertEqual(self.snapshot(root), before)

    def test_orphan_and_unmarked_removed_ownership_are_refused(self):
        inventory = setup.packed(self.initial().suite_inventory)
        self.write(suite.INVENTORY, inventory)
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'orphan'):
            self.initial()
        self.assertEqual(self.snapshot(), before)
        (self.root / suite.INVENTORY).unlink()
        self.write(setup.RECEIPT, setup.packed({'schema_version': '1.0.0', 'state': 'removed', 'files': {}, 'hooks': {}}))
        with self.assertRaisesRegex(ValueError, 'legacy or mixed'):
            self.initial()

    def test_legacy_init_and_remove_refuse_installed_and_removed_resource_profiles(self):
        self.install()
        for removed in (False, True):
            if removed:
                setup.apply(setup.plan_resources_remove(self.root))
            before = self.snapshot()
            with patch.object(setup, 'setup_config', side_effect=AssertionError('receiver read')):
                with self.assertRaisesRegex(ValueError, 'sentinel-project resources'):
                    setup.plan_init(self.root, 'example', 'example-local')
                with self.assertRaisesRegex(ValueError, 'sentinel-project resources --remove'):
                    setup.plan_remove(self.root)
            self.assertEqual(self.snapshot(), before)

    def test_legacy_doctor_still_reports_tampered_non_json_v1_inventory(self):
        setup.apply(setup.plan_init(self.root, 'example', 'example-local', suite='full'))
        self.write(suite.INVENTORY, b'not valid JSON')
        state = setup.doctor(self.root)
        self.assertFalse(state['configuration_valid'])
        self.assertIsNone(state['suite_inventory'])

    def test_mixed_resource_ownership_fails_before_any_changes(self):
        self.install()
        original = setup.ledger(self.root)
        variants = []
        data = copy.deepcopy(original)
        data['files']['.sentinel/config.json'] = 'a' * 64
        variants.append(data)
        hooks = copy.deepcopy(original)
        hooks['hooks'] = {'Stop': {'hooks': [{'type': 'command', 'command': 'foreign', 'timeout': 2}]}}
        variants.append(hooks)
        missing = copy.deepcopy(original)
        del missing['files']['.agents/skills/sentinel-monitor/SKILL.md']
        variants.append(missing)
        for receipt in variants:
            with self.subTest(receipt=receipt):
                self.write(setup.RECEIPT, setup.packed(receipt))
                before = self.snapshot()
                for action in (setup.plan_resources, setup.plan_resources_remove, setup.verify_resources):
                    with self.assertRaises(ValueError):
                        action(self.root)
                self.assertEqual(self.snapshot(), before)

    def test_payload_edit_or_deletion_is_reported_and_never_silently_repaired(self):
        self.install()
        target = self.root / '.claude/skills/sentinel-monitor/SKILL.md'
        for contents in (b'operator edit', None):
            if contents is None:
                target.unlink()
            else:
                target.write_bytes(contents)
            before = self.snapshot()
            for operation in (setup.plan_resources, setup.plan_resources_remove):
                with self.assertRaisesRegex(ValueError, 'edited or is missing'):
                    operation(self.root)
            self.assertFalse(setup.verify_resources(self.root)['resources_valid'])
            self.assertFalse(setup.doctor(self.root)['resources_valid'])
            self.assertEqual(self.snapshot(), before)

    def test_inventory_edits_are_not_used_as_saved_selection(self):
        self.install()
        self.write(suite.INVENTORY, b'{"context":{"port":9999}}')
        for operation in (setup.plan_resources, setup.plan_resources_remove, setup.verify_resources, setup.doctor):
            with self.assertRaisesRegex(ValueError, 'inventory was edited'):
                operation(self.root)

    def test_inventory_is_closed_versioned_and_destination_bound(self):
        self.install(mcp_command='/reviewed/bin/sentinel-mcp')
        original = json.loads((self.root / suite.INVENTORY).read_text())
        edits = [lambda v: v.update(schema_version='sentinel.suite-installation/1'),
                 lambda v: v.update(profile='receiver'), lambda v: v.update(extra=True),
                 lambda v: v['context'].update(port=True), lambda v: v.update(skill_targets=[]),
                 lambda v: v['files'].append(v['files'][0]),
                 lambda v: v['files'][0].update(destination='../outside'),
                 lambda v: v['files'][0].update(source='docs/unreviewed.md'),
                 lambda v: v['files'][0].update(source_sha256='not-a-hash'),
                 lambda v: v.update(catalog_sha256='a' * 64),
                 lambda v: next(row for row in v['files'] if row['source'] == suite.CATALOG).update(projected_sha256='1' * 64),
                 lambda v: v['mcp'].update(command='/different/bin/sentinel-mcp')]
        for edit in edits:
            with self.subTest(edit=edit):
                value = copy.deepcopy(original)
                edit(value)
                raw = setup.packed(value)
                self.write(suite.INVENTORY, raw)
                receipt = setup.ledger(self.root)
                receipt['files'][suite.INVENTORY] = setup.sha(raw)
                self.write(setup.RECEIPT, setup.packed(receipt))
                before = self.snapshot()
                for operation in (setup.plan_resources, setup.plan_resources_remove, setup.verify_resources):
                    with self.assertRaises(ValueError):
                        operation(self.root)
                self.assertEqual(self.snapshot(), before)

    def test_removed_profile_reinstall_refuses_recreated_foreign_payload(self):
        plan = self.install(mcp_command='/reviewed/bin/sentinel-mcp')
        source = next(c for c in plan.changes if c.path == suite.MCP)
        setup.apply(setup.plan_resources_remove(self.root))
        self.write(suite.MCP, source.after)
        before = self.snapshot()
        self.assertTrue(setup.verify_resources(self.root)['resources_valid'])
        self.assertEqual(setup.plan_resources_remove(self.root).changes, ())
        with self.assertRaisesRegex(ValueError, 'unmanaged resource'):
            setup.plan_resources(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_stale_unchanged_preview_and_removal_check_all_owned_preimages(self):
        self.install()
        repeated = setup.plan_resources(self.root)
        removal = setup.plan_resources_remove(self.root)
        self.assertEqual(repeated.changes, ())
        changed = '.sentinel/suite/plugin/suite/commands/inspect-namespace.md'
        self.write(changed, b'concurrent operator edit')
        before = self.snapshot()
        for plan in (repeated, removal):
            with self.assertRaisesRegex(ValueError, 'changed since preview'):
                setup.apply(plan)
            self.assertEqual(self.snapshot(), before)

    def test_new_path_collision_after_preview_prevents_all_payload_writes(self):
        plan = self.initial()
        path = '.claude/skills/sentinel-monitor/SKILL.md'
        self.write(path, b'concurrent foreign resource')
        with self.assertRaisesRegex(ValueError, 'changed since preview'):
            setup.apply(plan)
        self.assertEqual((self.root / path).read_bytes(), b'concurrent foreign resource')
        self.assertFalse((self.root / setup.RECEIPT).exists())
        self.assertFalse((self.root / suite.INVENTORY).exists())

    def test_project_path_symlinks_hardlinks_and_file_directory_collisions_refused(self):
        outside = self.base / 'outside'
        outside.mkdir()
        (self.root / '.sentinel').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.initial()
        (self.root / '.sentinel').unlink()
        foreign = self.write('foreign', b'foreign', root=outside)
        target = self.root / '.claude/skills/sentinel-monitor/SKILL.md'
        target.parent.mkdir(parents=True)
        target.hardlink_to(foreign)
        with self.assertRaisesRegex(ValueError, 'linked'):
            self.initial()
        target.unlink()
        target.mkdir()
        with self.assertRaises(OSError):
            self.initial()
        self.assertEqual(foreign.read_bytes(), b'foreign')

    def test_mid_update_failure_rolls_back_changes_to_existing_profile(self):
        self.custom_files()
        self.install()
        before = self.snapshot()
        plan = setup.plan_resources(self.root, skill_targets=['claude'], port=9010,
                                    mcp_command='/reviewed/bin/sentinel-mcp')
        replace = setup.replace
        calls = 0
        def fail(root, change):
            nonlocal calls
            calls += 1
            if calls == 9:
                raise OSError('injected write failure')
            return replace(root, change)
        with patch.object(setup, 'replace', side_effect=fail):
            with self.assertRaisesRegex(OSError, 'injected'):
                setup.apply(plan)
        self.assertEqual(self.snapshot(), before)
        self.assertTrue(setup.verify_resources(self.root)['resources_valid'])

    def test_projection_reuses_v1_payload_and_source_provenance_contract(self):
        context = {'project_id': 'example', 'namespace': 'example-local', 'port': 8787}
        old_files, old_inventory = suite.project(ROOT, self.root, 'claude-code', **context)
        files, inventory = suite.project_resources(ROOT, self.root, context, ['agents', 'claude'])
        self.assertEqual(old_inventory['schema_version'], 'sentinel.suite-installation/1')
        self.assertEqual(inventory['files'], old_inventory['files'])
        self.assertEqual({p: b for p, b in files.items() if p != suite.INVENTORY},
                         {p: b for p, b in old_files.items() if p != suite.INVENTORY})
        self.assertEqual(inventory['catalog_sha256'], old_inventory['catalog_sha256'])


if __name__ == '__main__':
    unittest.main()
