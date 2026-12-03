"""Whole-suite projection through the existing project ownership transaction."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import onboarding as setup
import suite_install as suite


class SuiteInstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sentinel-suite-')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'project with spaces'
        self.root.mkdir()

    def plan(self, **options):
        return setup.plan_init(self.root, 'example', 'example-local', **options)

    def apply_full(self, **options):
        plan = self.plan(suite='full', **options)
        setup.apply(plan)
        return plan

    def package_copy(self):
        package = self.base / 'package with spaces'
        package.mkdir()
        for directory in ('plugin', 'docs'):
            shutil.copytree(ROOT / directory, package / directory)
        shutil.copyfile(ROOT / 'module.json', package / 'module.json')
        (package / 'tools').mkdir()
        shutil.copyfile(ROOT / 'tools/hook_capture.py', package / 'tools/hook_capture.py')
        return package

    def test_full_preview_has_exact_complete_inventory_and_no_writes(self):
        plan = self.plan(suite='full')
        value = plan.public()
        self.assertFalse(list(self.root.iterdir()))

        self.assertEqual(value['suite_inventory']['package_root'], str(ROOT))
        inventory = value['suite_inventory']
        self.assertEqual(len(inventory['files']), 19)
        paths = {row['destination'] for row in inventory['files']}
        self.assertEqual(paths, {f'{suite.PREFIX}/{suite.CATALOG}'} |
                         {f'{suite.PREFIX}/{path}' for path in suite.SOURCES} |
                         {f'.agents/skills/{role}/SKILL.md' for role in suite.ROLES})
        self.assertFalse(inventory['agent_templates'])
        self.assertFalse(inventory['slash_commands_registered'])
        self.assertFalse(inventory['mcp_registered'])
        self.assertTrue(all(row['source_sha256'] and row['projected_sha256'] for row in inventory['files']))
        self.assertFalse(value['starts_services'])
        self.assertTrue(any(change.path == suite.INVENTORY for change in plan.changes))

    def test_new_catalog_entry_cannot_widen_owned_destinations(self):
        package = self.package_copy()
        catalog_path = package / suite.CATALOG
        catalog = json.loads(catalog_path.read_text())
        catalog['commands'].append({'id': 'extra-command', 'title': 'Extra command',
                                    'description': 'Unreviewed inventory extension',
                                    'path': 'plugin/suite/commands/extra-command.md'})
        (package / 'plugin/suite/commands/extra-command.md').write_text('Unreviewed source')
        catalog_path.write_text(json.dumps(catalog))
        with patch.object(setup, 'ROOT', package):
            with self.assertRaisesRegex(ValueError, 'supported installer inventory'):
                self.plan(suite='full')
        self.assertFalse(list(self.root.iterdir()))

    def test_inventory_hashes_the_captured_source_and_fences_catalog_changes(self):
        package = self.package_copy()
        original_load = suite.ai_suite.load_suite
        target = package / 'plugin/skills/sentinel-monitor/SKILL.md'
        original = target.read_bytes()
        def edit_source(root):
            entries = original_load(root)
            target.write_text('changed after capture')
            return entries
        with patch.object(setup, 'ROOT', package), patch.object(suite.ai_suite, 'load_suite', side_effect=edit_source):
            plan = self.plan(suite='full')
        row = next(row for row in plan.suite_inventory['files']
                   if row['destination'] == '.agents/skills/sentinel-monitor/SKILL.md')
        self.assertEqual(row['source_sha256'], suite.sha(original))
        self.assertNotEqual(row['source_sha256'], suite.sha(target.read_bytes()))
        projected = next(change.after for change in plan.changes if change.path == row['destination'])
        self.assertNotIn(b'changed after capture', projected)
        def edit_catalog(root):
            entries = original_load(root)
            path = package / suite.CATALOG
            path.write_bytes(path.read_bytes() + b'\n')
            return entries
        with patch.object(setup, 'ROOT', package), patch.object(suite.ai_suite, 'load_suite', side_effect=edit_catalog):
            with self.assertRaisesRegex(ValueError, 'catalog changed while planning'):
                self.plan(suite='full')
        self.assertFalse(list(self.root.iterdir()))

    def test_core_default_remains_two_skills_without_new_assets(self):
        setup.apply(self.plan())
        self.assertFalse((self.root / suite.PREFIX).exists())
        self.assertFalse((self.root / suite.MCP).exists())
        self.assertEqual({p.name for p in (self.root / '.agents/skills').iterdir()},
                         {'sentinel-monitor', 'sentinel-setup'})
        self.assertNotIn('suite', json.loads((self.root / '.sentinel/setup.json').read_text()))

    def test_core_doctor_ignores_foreign_unowned_suite_and_mcp_paths(self):
        setup.apply(self.plan())
        outside = self.base / 'unrelated'
        outside.mkdir()
        (self.root / suite.PREFIX).symlink_to(outside, target_is_directory=True)
        other = outside / 'foreign.json'
        other.write_text('user-owned content')
        (self.root / suite.MCP).hardlink_to(other)
        state = setup.doctor(self.root)
        self.assertTrue(state['configuration_valid'])
        self.assertIsNone(state['suite_inventory'])
        self.assertEqual(other.read_text(), 'user-owned content')
        self.assertEqual(self.plan().changes, ())

    def test_upgrade_preserves_bindings_operator_data_and_foreign_settings(self):
        settings = self.root / setup.SETTINGS
        settings.parent.mkdir()
        foreign = {'permissions': {'deny': ['Bash(example)']},
                   'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'foreign'}]}]}}
        settings.write_text(json.dumps(foreign))
        setup.apply(self.plan(harness='claude-code'))
        configuration = self.root / '.sentinel/config.json'
        value = json.loads(configuration.read_text())
        value['bindings'] = {'immutable-id': 'project.observer'}
        configuration.write_text(json.dumps(value))
        before = configuration.read_bytes()
        self.apply_full(harness='claude-code')
        self.assertEqual(configuration.read_bytes(), before)
        state = json.loads(settings.read_text())
        self.assertEqual(state['permissions'], foreign['permissions'])
        self.assertIn(foreign['hooks']['Stop'][0], state['hooks']['Stop'])
        self.assertEqual(len(list((self.root / '.claude/skills').iterdir())), 5)

    def test_idempotent_old_call_retains_full_and_mcp_selection(self):
        self.apply_full(mcp_command='/reviewed environment/bin/sentinel-mcp', mcp_mode='shared')
        before = (self.root / suite.MCP).read_bytes()
        # Six positional arguments are the original CLI/TUI call shape.
        repeated = setup.plan_init(self.root, 'example', 'example-local', None, 8766, 'none')
        self.assertEqual(repeated.changes, ())
        self.assertEqual(len(repeated.public()['suite_inventory']['files']), 20)
        self.assertEqual((self.root / suite.MCP).read_bytes(), before)
        self.assertFalse(setup.doctor(self.root)['mcp_registered'])

    def test_explicit_downgrade_requires_mcp_removal_and_keeps_data(self):
        self.apply_full(mcp_command='/reviewed/bin/sentinel-mcp')
        retained = self.root / '.sentinel/journal.sqlite3'
        retained.write_bytes(b'operator history')
        with self.assertRaisesRegex(ValueError, '--no-mcp'):
            self.plan(suite='core')
        setup.apply(self.plan(suite='core', no_mcp=True))
        self.assertFalse((self.root / suite.MCP).exists())
        self.assertFalse((self.root / suite.INVENTORY).exists())
        self.assertFalse((self.root / '.agents/skills/sentinel-evidence-triage/SKILL.md').exists())
        self.assertTrue((self.root / '.agents/skills/sentinel-monitor/SKILL.md').exists())
        self.assertEqual(retained.read_bytes(), b'operator history')
        self.assertEqual(setup.doctor(self.root)['suite_selection'], 'core')

    def test_remove_and_reinstall_use_single_ownership_receipt(self):
        self.apply_full(harness='claude-code', mcp_command='/reviewed/bin/sentinel-mcp')
        foreign = self.root / '.agents/skills/custom/SKILL.md'
        foreign.parent.mkdir()
        foreign.write_text('User content')
        setup.apply(setup.plan_remove(self.root))
        self.assertFalse((self.root / suite.INVENTORY).exists())
        self.assertFalse((self.root / suite.MCP).exists())
        self.assertEqual(foreign.read_text(), 'User content')
        self.assertEqual(setup.plan_remove(self.root).changes, ())
        setup.apply(self.plan(harness='claude-code'))
        self.assertEqual(setup.doctor(self.root)['suite_inventory']['selection'], 'full')
        self.assertTrue((self.root / suite.MCP).exists())

    def test_existing_and_edited_user_content_never_overwritten(self):
        setup.apply(self.plan())
        target = self.root / '.agents/skills/sentinel-namespace-inspector/SKILL.md'
        target.parent.mkdir()
        target.write_text('existing user content')
        with self.assertRaisesRegex(ValueError, 'edited'):
            self.plan(suite='full')
        self.assertEqual(target.read_text(), 'existing user content')
        target.unlink()
        self.apply_full()
        pattern = self.root / suite.PREFIX / 'plugin/suite/patterns/read-only-handoff.md'
        pattern.write_text('owned file edited by operator')
        for operation in (lambda: self.plan(), lambda: setup.plan_remove(self.root)):
            with self.assertRaisesRegex(ValueError, 'edited'):
                operation()
        self.assertEqual(pattern.read_text(), 'owned file edited by operator')
        self.assertFalse(setup.doctor(self.root)['configuration_valid'])

    def test_stale_idempotent_preview_checks_unchanged_owned_files(self):
        self.apply_full()
        plan = self.plan()
        self.assertEqual(plan.changes, ())
        changed = self.root / suite.PREFIX / 'plugin/suite/commands/inspect-namespace.md'
        changed.write_text('concurrent user edit')
        with self.assertRaisesRegex(ValueError, 'changed since preview'):
            setup.apply(plan)
        self.assertEqual(changed.read_text(), 'concurrent user edit')

    def test_mid_apply_failure_restores_core_preimages(self):
        setup.apply(self.plan())
        original = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        plan = self.plan(suite='full')
        replace = setup.replace
        count = 0
        def fail(root, change):
            nonlocal count
            count += 1
            if count == 9:
                raise OSError('fixture failure')
            return replace(root, change)
        with patch.object(setup, 'replace', side_effect=fail):
            with self.assertRaises(OSError):
                setup.apply(plan)
        actual = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(actual, original)

    def test_links_resolve_in_neutral_and_discovered_files_with_package_spaces(self):
        package = self.package_copy()
        with patch.object(setup, 'ROOT', package):
            plan = self.apply_full(harness='claude-code')
        found_docs = False
        for entry in plan.suite_inventory['files']:
            target = self.root / entry['destination']
            if target.suffix != '.md':
                continue
            for match in suite.LINK.finditer(target.read_text()):
                url = urlsplit(match.group(2).strip('<>'))
                if url.scheme or not url.path:
                    continue
                linked = (target.parent / unquote(url.path)).resolve()
                self.assertTrue(linked.is_file(), (target, linked))
                if linked.is_relative_to(package / 'docs'):
                    found_docs = True
                    self.assertIn('%20', url.path)
        self.assertTrue(found_docs)

    def test_source_reference_escape_and_extra_catalog_paths_are_refused(self):
        package = self.package_copy()
        skill = package / 'plugin/skills/sentinel-setup/SKILL.md'
        skill.write_text(skill.read_text() + '\n[escape](../../../../outside.md)\n')
        (self.base / 'outside.md').write_text('outside package')
        with patch.object(setup, 'ROOT', package):
            with self.assertRaisesRegex(ValueError, 'outside the package'):
                self.plan(suite='full')
        self.assertFalse(list(self.root.iterdir()))

    def test_project_symlink_and_hardlink_collisions_fail_without_writes(self):
        sentinel = self.root / '.sentinel'
        sentinel.mkdir()
        outside = self.base / 'elsewhere'
        outside.mkdir()
        (sentinel / 'suite').symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.plan(suite='full')
        (sentinel / 'suite').unlink()
        foreign = self.base / 'foreign.json'
        foreign.write_text('{}')
        (self.root / suite.MCP).hardlink_to(foreign)
        with self.assertRaisesRegex(ValueError, 'linked'):
            self.plan(suite='full', mcp_command='/reviewed/bin/sentinel-mcp')
        self.assertEqual(foreign.read_text(), '{}')

    def test_mcp_is_inert_exact_bound_json_and_requires_no_executable(self):
        plan = self.apply_full(mcp_command='/not-installed/bin/sentinel-mcp', mcp_mode='shared', port=9000)
        fragment = json.loads((self.root / suite.MCP).read_text())
        self.assertEqual(fragment, {'mcpServers': {'sentinel': {
            'command': '/not-installed/bin/sentinel-mcp', 'args': [
                '--url', 'http://127.0.0.1:9000', '--project', 'example',
                '--namespace', 'example-local', '--mode', 'shared']}}})
        self.assertFalse((self.root / '.mcp.json').exists())
        self.assertFalse((self.root / '.codex/config.toml').exists())
        self.assertFalse(plan.public()['runtime_verified'])
        self.assertIn('127.0.0.1:9000', (self.root / suite.PREFIX / 'plugin/skills/sentinel-monitor/SKILL.md').read_text())
        setup.apply(self.plan(no_mcp=True, port=9000))
        self.assertFalse((self.root / suite.MCP).exists())
        self.assertEqual(setup.doctor(self.root)['suite_selection'], 'full')

    def test_mcp_and_saved_selection_validation_is_closed(self):
        for options in ({'mcp_command': 'relative'}, {'mcp_command': '/some\ncommand'},
                        {'mcp_command': '/path/../command'}, {'mcp_mode': 'shared'},
                        {'mcp_command': '/command', 'no_mcp': True}, {'suite': 'core', 'mcp_command': '/command'}):
            with self.assertRaises(ValueError):
                self.plan(**{'suite': 'full', **options})
        with self.assertRaisesRegex(ValueError, 'lowercase'):
            setup.plan_init(self.root, 'example', 'Legacy:Namespace', suite='full',
                            mcp_command='/command', mcp_mode='shared')
        for invalid in ({'suite': 'invented'}, {'mcp': {'command': '/cmd', 'mode': 'shared', 'env': {}}}):
            with self.assertRaises(ValueError):
                suite.selections(invalid)
        self.assertFalse(list(self.root.iterdir()))

    def test_doctor_refuses_to_present_tampered_inventory_as_verified(self):
        self.apply_full()
        path = self.root / suite.INVENTORY
        path.write_text('{"invented":true}')
        value = setup.doctor(self.root)
        self.assertFalse(value['configuration_valid'])
        self.assertIn(suite.INVENTORY, value['problems'])
        self.assertIsNone(value['suite_inventory'])

    def test_doctor_detects_saved_selection_and_mcp_binding_drift(self):
        self.apply_full(mcp_command='/reviewed/bin/sentinel-mcp', mcp_mode='shared')
        path = self.root / '.sentinel/setup.json'
        original = json.loads(path.read_text())
        path.write_text(json.dumps({**original, 'port': 9000}))
        state = setup.doctor(self.root)
        self.assertFalse(state['configuration_valid'])
        self.assertIn('MCP review fragment binding differs', state['problems'])
        path.write_text(json.dumps({**original, 'suite': 'core', 'mcp': None}))
        self.assertIn('suite selection differs from owned projection', setup.doctor(self.root)['problems'])
        path.write_text(json.dumps({**original, 'suite': 'invented'}))
        with self.assertRaisesRegex(ValueError, 'invalid suite selection'):
            setup.doctor(self.root)

    def test_real_cli_without_site_packages_previews_applies_and_preserves_selection(self):
        command = [sys.executable, '-S', str(ROOT / 'tools/bootstrap.py'), 'init',
                   '--repo', str(self.root), '--project-id', 'example', '--namespace', 'example-local']
        full = ['--suite', 'full', '--mcp-command', '/reviewed/bin/sentinel-mcp', '--mcp-mode', 'shared']
        preview = subprocess.run(command + full, capture_output=True, text=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(json.loads(preview.stdout)['suite_inventory']['selection'], 'full')
        self.assertFalse(list(self.root.iterdir()))
        applied = subprocess.run(command + full + ['--apply'], capture_output=True, text=True)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        repeated = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(json.loads(repeated.stdout)['changes'], [])


if __name__ == '__main__':
    unittest.main()
