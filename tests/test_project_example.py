"""The downloadable project example must pass both schemas and CLI semantics."""
import json
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import unittest

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]


class ProjectExampleTests(unittest.TestCase):
    def copied_example(self, directory):
        target = Path(directory) / 'definition'
        shutil.copytree(ROOT / 'examples/project', target)
        return target

    def test_complete_example_schemas_and_cli_validation(self):
        for filename, schema in [('project.json', 'project-init'),
                                 ('fleet.json', 'fleet-registry'),
                                 ('missions.json', 'mission-registry')]:
            with self.subTest(filename=filename):
                value = json.loads((ROOT / 'examples/project' / filename).read_text())
                contract = json.loads((ROOT / 'contracts' / f'{schema}.schema.json').read_text())
                Draft202012Validator.check_schema(contract)
                Draft202012Validator(contract).validate(value)
        result = subprocess.run([sys.executable, str(ROOT / 'tools/bootstrap.py'),
            'validate', str(ROOT / 'examples/project/project.json')],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['logical_seats'], 2)
        self.assertEqual(report['pilot_seats'], ['delivery.builder', 'delivery.reviewer'])
        self.assertEqual(report['missions'], 1)

    def test_invalid_contracts_refused_before_preparation_writes(self):
        changes = [
            ('project.json', lambda v: v.update(namespace='unsupported')),
            ('project.json', lambda v: v['policy'].update(extra=True)),
            ('project.json', lambda v: v['sentinel'].update(poll_ms=10.5)),
            ('project.json', lambda v: v['sentinel'].update(seat_poll_ms=True)),
            ('fleet.json', lambda v: v[0].update(unknown='unsupported')),
            ('missions.json', lambda v: v[0].update(unknown='unsupported')),
        ]
        for filename, change in changes:
            with self.subTest(filename=filename, change=changes.index((filename, change))), tempfile.TemporaryDirectory() as folder:
                definition = self.copied_example(folder)
                path = definition / filename
                value = json.loads(path.read_text())
                change(value)
                path.write_text(json.dumps(value))
                output = Path(folder) / 'prepared'
                result = subprocess.run([sys.executable, str(ROOT / 'tools/bootstrap.py'),
                    'prepare', str(definition / 'project.json'), '--repo', folder,
                    '--output', str(output), '--namespace', 'example-local', '--apply'],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn('schema violation', result.stderr)
                self.assertFalse(output.exists())
                self.assertNotIn('Traceback', result.stderr)

    def test_missing_project_extra_fails_before_reading_project(self):
        # -S excludes site packages even in the dependency-equipped test env.
        result = subprocess.run([sys.executable, '-S', str(ROOT / 'tools/bootstrap.py'),
            'validate', '/nonexistent-fictional-project/project.json'],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('project extra', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_duplicate_keys_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            definition = self.copied_example(folder)
            path = definition / 'project.json'
            path.write_text(path.read_text().replace('"schema_version":', '"schema_version":"1.0.0","schema_version":', 1))
            result = subprocess.run([sys.executable, str(ROOT / 'tools/bootstrap.py'),
                'validate', str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('duplicate JSON key', result.stderr)


if __name__ == '__main__':
    unittest.main()
