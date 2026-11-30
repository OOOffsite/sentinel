import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import onboarding as setup


class OnboardingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sentinel-setup-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()

    def plan(self, **changes):
        return setup.plan_init(self.root, 'example', 'example-local', **changes)

    def test_preview_has_no_writes_and_explicit_effects(self):
        value = self.plan(harness='claude-code').public()
        self.assertFalse(list(self.root.iterdir()))
        self.assertFalse(value['starts_services'])
        self.assertFalse(value['runtime_verified'])
        self.assertTrue(any(c['path'] == setup.SETTINGS for c in value['changes']))
        self.assertIn('hook_capture.py', value['hook_changes']['add']['SessionStart']['hooks'][0]['command'])

    def test_apply_repeat_remove_and_reinstall(self):
        setup.apply(self.plan(harness='claude-code'))
        self.assertEqual(self.plan(harness='claude-code').changes, ())
        (self.root / '.sentinel/hooks.sqlite3').write_bytes(b'retained data')
        setup.apply(setup.plan_remove(self.root))
        self.assertEqual((self.root / '.sentinel/hooks.sqlite3').read_bytes(), b'retained data')
        self.assertTrue((self.root / '.sentinel/config.json').exists())
        self.assertFalse((self.root / '.sentinel/hook_capture.py').exists())
        self.assertEqual(setup.plan_remove(self.root).changes, ())
        setup.apply(self.plan(harness='claude-code'))
        self.assertTrue((self.root / '.sentinel/hook_capture.py').exists())

    def test_foreign_hooks_and_permissions_preserved(self):
        p = self.root / setup.SETTINGS
        p.parent.mkdir()
        foreign = {'permissions': {'deny': ['Bash(rm:*)']}, 'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'my-check'}]}]}}
        p.write_text(json.dumps(foreign))
        setup.apply(self.plan(harness='claude-code'))
        current = json.loads(p.read_text())
        self.assertEqual(current['permissions'], foreign['permissions'])
        self.assertEqual(current['hooks']['Stop'][0], foreign['hooks']['Stop'][0])
        setup.apply(setup.plan_remove(self.root))
        self.assertEqual(json.loads(p.read_text()), foreign)

    def test_claude_to_no_hooks_preserves_other_events(self):
        setup.apply(self.plan(harness='claude-code'))
        setup.apply(self.plan(harness='none'))
        self.assertEqual(json.loads((self.root / setup.SETTINGS).read_text()), {})
        self.assertFalse((self.root / '.sentinel/hook_capture.py').exists())

    def test_conflict_or_stale_preview_never_overwrites(self):
        plan = self.plan()
        p = self.root / '.agents/skills/sentinel-setup/SKILL.md'
        p.parent.mkdir(parents=True)
        p.write_text('operator edit')
        with self.assertRaisesRegex(ValueError, 'changed since preview'):
            setup.apply(plan)
        self.assertEqual(p.read_text(), 'operator edit')
        self.assertFalse((self.root / '.sentinel/config.json').exists())

    def test_edited_owned_source_is_preserved_on_init_and_remove(self):
        setup.apply(self.plan())
        p = self.root / '.agents/skills/sentinel-setup/SKILL.md'
        p.write_text('operator edit')
        with self.assertRaisesRegex(ValueError, 'edited'):
            self.plan()
        with self.assertRaisesRegex(ValueError, 'edited'):
            setup.plan_remove(self.root)

    def test_verified_binding_retained_across_init(self):
        setup.apply(self.plan())
        p = self.root / '.sentinel/config.json'
        obj = json.loads(p.read_text())
        obj['bindings'] = {'verified-node': 'project.observer'}
        p.write_text(json.dumps(obj))
        setup.apply(self.plan())
        self.assertEqual(json.loads(p.read_text())['bindings'], obj['bindings'])

    def test_symlink_and_hardlink_refused(self):
        target = self.root / 'outside'
        target.mkdir()
        (self.root / '.agents').symlink_to(target, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.plan()
        (self.root / '.agents').unlink()
        p = self.root / setup.SETTINGS
        p.parent.mkdir()
        other = self.root / 'settings.json'
        other.write_text('{}')
        p.hardlink_to(other)
        with self.assertRaisesRegex(ValueError, 'linked'):
            self.plan(harness='claude-code')

    def test_duplicate_json_settings_rejected(self):
        p = self.root / setup.SETTINGS
        p.parent.mkdir()
        p.write_text('{"hooks":{},"hooks":{}}')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.plan(harness='claude-code')

    def test_foreign_gitignore_and_malformed_settings(self):
        setup.apply(self.plan(harness='claude-code'))
        p = self.root / '.sentinel/.gitignore'
        p.write_text('*\n!.gitignore\n!config.json\n')
        setup.apply(self.plan(harness='claude-code'))
        self.assertIn('!config.json', p.read_text())
        (self.root / setup.SETTINGS).write_text('[]')
        with self.assertRaisesRegex(ValueError, 'settings must be'):
            setup.doctor(self.root)

    def test_identity_migration_refused(self):
        setup.apply(self.plan())
        with self.assertRaisesRegex(ValueError, 'migrate'):
            setup.plan_init(self.root, 'other', 'other-local')

    def test_corrupt_receipt_or_setup_is_handled_without_writes(self):
        setup.apply(self.plan(harness='claude-code'))
        receipt_path = self.root / setup.RECEIPT
        receipt = json.loads(receipt_path.read_text())
        for fragment in (None, [], 'bad'):
            broken = {**receipt, 'hooks': {'Stop': {'hooks': [fragment]}}}
            receipt_path.write_text(json.dumps(broken))
            with self.assertRaisesRegex(ValueError, 'invalid owned hook'):
                setup.plan_remove(self.root)
        receipt_path.write_text(json.dumps({**receipt, 'files': {'.sentinel/config.json': None}}))
        with self.assertRaisesRegex(ValueError, 'invalid installation'):
            setup.doctor(self.root)
        receipt_path.write_text(json.dumps(receipt))
        config_path = self.root / '.sentinel/setup.json'
        for invalid in ('[]', '{}', 'null', ''):
            config_path.write_text(invalid)
            with self.assertRaises(ValueError):
                self.plan()
            with self.assertRaises(ValueError):
                setup.doctor(self.root)
            self.assertEqual(config_path.read_text(), invalid)

    def test_rollback_when_write_fails(self):
        plan = self.plan(harness='claude-code')
        original = setup.replace
        count = 0
        def fail(root, change):
            nonlocal count
            count += 1
            if count == 3:
                raise OSError('fixture write failure')
            return original(root, change)
        with patch.object(setup, 'replace', side_effect=fail):
            with self.assertRaises(OSError):
                setup.apply(plan)
        self.assertFalse((self.root / setup.RECEIPT).exists())
        self.assertFalse((self.root / '.agents/skills/sentinel-setup/SKILL.md').exists())

    def test_doctor_distinguishes_configuration_and_runtime(self):
        setup.apply(self.plan(harness='claude-code'))
        state = setup.doctor(self.root)
        self.assertTrue(state['configuration_valid'])
        self.assertFalse(state['runtime_verified'])
        self.assertEqual(state['hooks']['state'], 'absent')

    def test_real_cli_plan_apply_and_hook_roundtrip(self):
        command = [sys.executable, str(ROOT / 'tools/bootstrap.py')]
        args = ['init', '--repo', str(self.root), '--project-id', 'example', '--namespace', 'example-local', '--harness', 'claude-code']
        result = subprocess.run(command + args + ['--apply'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([sys.executable, str(self.root / '.sentinel/hook_capture.py')],
            input=json.dumps({'hook_event_name': 'SessionStart', 'session_id': 'fixture-session', 'prompt': 'PRIVATE'}), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        readback = subprocess.run(command + ['hooks', '--repo', str(self.root)], capture_output=True, text=True)
        self.assertEqual(readback.returncode, 0, readback.stderr)
        body = json.loads(readback.stdout)
        self.assertEqual(body['retained_count'], 1)
        self.assertNotIn('PRIVATE', readback.stdout)


try:
    import textual
except ImportError:
    textual = None


@unittest.skipUnless(textual, 'optional TUI extra not installed')
class TUITests(unittest.IsolatedAsyncioTestCase):
    async def test_preview_apply_verify_and_invalidate(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button, ContentSwitcher, DataTable, Input, TextArea
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            app = SetupApp(temporary)
            async with app.run_test(size=(120, 40)) as pilot:
                self.assertEqual(len(app.query(TextArea)), 0, 'Raw JSON is not the primary workspace')
                await pilot.press('ctrl+p')
                await pilot.pause()
                self.assertEqual(app.focused.id, 'changes')
                self.assertFalse(list(Path(temporary).iterdir()))
                self.assertFalse(app.query_one('#apply', Button).disabled)
                self.assertGreater(app.query_one('#changes', DataTable).row_count, 0)
                app.query_one('#namespace', Input).value = 'changed-local'
                await pilot.pause()
                self.assertTrue(app.query_one('#apply', Button).disabled)
                self.assertEqual(app.query_one('#changes', DataTable).row_count, 0)
                await pilot.click('#plan')
                await pilot.click('#apply')
                self.assertTrue((Path(temporary) / '.sentinel/config.json').exists())
                self.assertTrue(app.query_one('#apply', Button).disabled)
                await pilot.click('#verify')
                await pilot.pause()
                self.assertEqual(app.focused.id, 'readiness-scroll')
                self.assertFalse(app.last_report['runtime_verified'])
                self.assertEqual(app.query_one('#workspace', ContentSwitcher).current, 'readiness')
                await pilot.click('#remove')
                self.assertFalse(app.query_one('#apply', Button).disabled)
                await pilot.click('#verify')
                self.assertTrue(app.query_one('#apply', Button).disabled)
                self.assertIsNone(app.plan)

    async def test_small_terminal_review_and_optional_raw_report(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button, DataTable, Static, TextArea
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            app = SetupApp(temporary)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.press('ctrl+p')
                await pilot.pause()
                self.assertIsNotNone(app.plan)
                for name in ('changes', 'detail-pane'):
                    region = app.query_one('#' + name).region
                    self.assertGreaterEqual(region.height, 4)
                    self.assertLessEqual(region.bottom, 24)
                    self.assertLessEqual(region.right, 80)
                self.assertLessEqual(app.query_one('#apply', Button).region.bottom, 24)
                table = app.query_one('#changes', DataTable)
                table.move_cursor(row=table.row_count - 1)
                await pilot.pause()
                self.assertIn('.sentinel/installation.json', str(app.query_one('#change-detail', Static).content))
                pending = app.plan
                await pilot.press('f6')
                await pilot.press('ctrl+p', 'f5', 'f6', 'f2')
                self.assertEqual(len(app.screen_stack), 2, 'Raw report cannot recursively open or run background actions')
                self.assertIs(app.plan, pending)
                self.assertIn('"runtime_verified": false', app.screen.query_one('#preview', TextArea).text)
                await pilot.press('escape')
                self.assertEqual(len(app.screen_stack), 1)
                self.assertIsNotNone(app.plan, 'Inspecting raw detail does not discard a reviewed plan')

    async def test_hook_detail_apply_and_removal_preserve_history(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button, DataTable, Select, Static
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            root = Path(temporary)
            app = SetupApp(temporary)
            async with app.run_test(size=(120, 40)) as pilot:
                app.query_one('#harness', Select).value = 'claude-code'
                await pilot.pause()
                await pilot.press('ctrl+p')
                index = next(i for i, (kind, _row) in enumerate(app._rows) if kind == 'hook')
                app.query_one('#changes', DataTable).move_cursor(row=index)
                await pilot.pause()
                command = app._rows[index][1]['fragment']['hooks'][0]['command']
                self.assertIn(command, str(app.query_one('#change-detail', Static).content))
                self.assertFalse(list(root.iterdir()))
                await pilot.click('#apply')
                self.assertTrue((root / '.claude/settings.local.json').is_file())
                journal = root / '.sentinel/journal.sqlite3'
                journal.write_bytes(b'fixture retained history')
                await pilot.click('#remove')
                self.assertTrue((root / '.sentinel/hook_capture.py').is_file(), 'Remove is preview only')
                self.assertFalse(app.query_one('#apply', Button).disabled)
                await pilot.click('#apply')
                self.assertFalse((root / '.sentinel/hook_capture.py').exists())
                self.assertEqual(journal.read_bytes(), b'fixture retained history')
                self.assertFalse(app.last_report['starts_services'])

    async def test_invalid_preview_clears_apply_and_shows_actionable_detail(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button, Input, Static
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            app = SetupApp(temporary)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.press('ctrl+p')
                app.query_one('#project', Input).value = 'INVALID PROJECT'
                await pilot.pause()
                await pilot.press('ctrl+p')
                self.assertIsNone(app.plan)
                self.assertTrue(app.query_one('#apply', Button).disabled)
                self.assertIn('project ID', str(app.query_one('#change-detail', Static).content))
                self.assertFalse(list(Path(temporary).iterdir()))

    async def test_saved_identity_and_directory_changes_do_not_reuse_readiness(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button, Input, Static
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as first, tempfile.TemporaryDirectory(prefix='sentinel-tui-') as second:
            setup.apply(setup.plan_init(first, 'saved-project', 'saved-local'))
            app = SetupApp(first)
            async with app.run_test(size=(120, 40)) as pilot:
                self.assertEqual(app.query_one('#project', Input).value, 'saved-project')
                self.assertEqual(app.query_one('#namespace', Input).value, 'saved-local')
                await pilot.press('f5')
                self.assertTrue(app.last_report['configuration_valid'])
                app.query_one('#repo', Input).value = second
                await pilot.pause()
                self.assertIn('Inputs changed', str(app.query_one('#readiness-report', Static).content))
                self.assertTrue(app.query_one('#apply', Button).disabled)
                await pilot.press('f5')
                self.assertEqual(app.last_report['installation'], 'absent')
                self.assertFalse(app.last_report['runtime_verified'])

    async def test_malformed_saved_identity_does_not_crash_form(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button, Input
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            setup.apply(setup.plan_init(temporary, 'saved-project', 'saved-local'))
            saved_path = Path(temporary) / '.sentinel/setup.json'
            saved = json.loads(saved_path.read_text())
            saved['namespace'] = ['invalid namespace shape']
            saved_path.write_text(json.dumps(saved))
            app = SetupApp(temporary)
            async with app.run_test(size=(80, 24)) as pilot:
                self.assertIsInstance(app.query_one('#namespace', Input).value, str)
                await pilot.press('f5')
                self.assertIn('invalid setup configuration', app.last_report['error'])
                self.assertTrue(app.query_one('#apply', Button).disabled)

    async def test_new_init_preview_replaces_removal_label(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            setup.apply(setup.plan_init(temporary, 'example', 'example-local'))
            app = SetupApp(temporary)
            async with app.run_test(size=(80, 24)) as pilot:
                await pilot.click('#remove')
                self.assertEqual(str(app.query_one('#apply', Button).label), 'Apply removal')
                await pilot.press('ctrl+p')
                self.assertEqual(app.plan.public()['operation'], 'init')
                self.assertEqual(str(app.query_one('#apply', Button).label), 'Apply plan')

    async def test_failed_verify_replaces_previous_readiness(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Static
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            setup.apply(setup.plan_init(temporary, 'example', 'example-local', harness='claude-code'))
            app = SetupApp(temporary)
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.press('f5')
                self.assertIn('checks passed', str(app.query_one('#readiness-report', Static).content))
                (Path(temporary) / '.claude/settings.local.json').write_text('{ invalid')
                await pilot.press('f5', 'f4')
                report = str(app.query_one('#readiness-report', Static).content)
                self.assertIn('Readiness is not current', report)
                self.assertNotIn('checks passed', report)
                self.assertIn('error', app.last_report)

    async def test_control_characters_are_literal_without_changing_raw_report(self):
        from onboarding_tui import SetupApp, literal
        from textual.widgets import Static
        unsafe = 'fixture \x9b31m \u202e reversed \u2066 isolate'
        self.assertEqual(literal(unsafe), 'fixture \\x9b31m \\u202e reversed \\u2066 isolate')
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            app = SetupApp(temporary)
            async with app.run_test(size=(80, 24)) as pilot:
                with patch.object(setup, 'doctor', side_effect=ValueError(unsafe)):
                    await pilot.press('f5')
                for target in ('change-detail', 'readiness-report'):
                    displayed = str(app.query_one('#' + target, Static).content)
                    self.assertNotIn('\x9b', displayed)
                    self.assertNotIn('\u202e', displayed)
                    self.assertIn('\\u202e', displayed)
                self.assertEqual(app.last_report['error'], unsafe)

    async def test_failed_verify_still_invalidates_pending_plan(self):
        from onboarding_tui import SetupApp
        from textual.widgets import Button
        with tempfile.TemporaryDirectory(prefix='sentinel-tui-') as temporary:
            app = SetupApp(temporary)
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.press('ctrl+p')
                with patch.object(setup, 'doctor', side_effect=ValueError('fixture invalid receipt')):
                    await pilot.press('f5')
                self.assertIsNone(app.plan)
                self.assertTrue(app.query_one('#apply', Button).disabled)
                self.assertEqual(app.last_report['error'], 'fixture invalid receipt')


if __name__ == '__main__':
    unittest.main()
