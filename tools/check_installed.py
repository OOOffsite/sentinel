"""Run runtime fixture suites against an installed package in a scratch copy.

Requires the optional test dependencies and the explicitly pinned exporter path.
Does not install packages or change the installed package's files.
The public API explorer is a source-distribution/Pages artifact; its dedicated
suite runs in source CI and is deliberately excluded from wheel validation.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Optional JSON qualification receipt')
    args = parser.parse_args()
    import atlas_sentinel
    installed = Path(atlas_sentinel.__file__).resolve().parent
    source = Path(__file__).resolve().parents[1]
    if installed == source:
        raise SystemExit('Expected an installed package outside the source checkout')
    upstream = os.environ.get('SENTINEL_UPSTREAM_PATH')
    if not upstream or not Path(upstream).is_file():
        raise SystemExit('SENTINEL_UPSTREAM_PATH must name the pinned test exporter')
    missing = [name for name in ('mcp', 'textual', 'jsonschema', 'authlib', 'httpx2', 'duckdb')
               if importlib.util.find_spec(name) is None]
    if missing:
        raise SystemExit('Installed validation requires optional test dependencies: ' + ', '.join(missing))
    node = os.environ.get('SENTINEL_TEST_NODE', 'node')
    # Tests resolve assets and subprocess entrypoints relative to their package.
    # Copy from the installed artifact, never from the source implementation.
    with tempfile.TemporaryDirectory(prefix='sentinel-installed-check-') as folder:
        package = Path(folder) / 'atlas_sentinel'
        shutil.copytree(installed, package, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(source / 'tests', package / 'tests', ignore=shutil.ignore_patterns('__pycache__'))
        python_report = Path(folder) / 'python-result.json'
        runner = '''import json,sys,unittest
from pathlib import Path
root=Path(sys.argv[1]).resolve().parent
sys.path.insert(0,str(root))
import tools
assert Path(tools.__file__).resolve().is_relative_to(root), 'Test imports escaped the installed-package copy'
suite=unittest.defaultTestLoader.discover(sys.argv[1],pattern='test_*.py')
result=unittest.TextTestRunner(verbosity=1).run(suite)
report={'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped)}
Path(sys.argv[2]).write_text(json.dumps(report))
sys.exit(0 if result.wasSuccessful() and not result.skipped else 1)
'''
        subprocess.run([sys.executable, '-c', runner, str(package / 'tests'), str(python_report)],
                       cwd=folder, check=True)
        runtime_tests = [p for p in sorted((package / 'tests').glob('*.mjs'))
                         if p.name not in {'test_api_explorer.mjs', 'test_docs_navigation.mjs', 'test_project_generator.mjs'}]
        node_result = subprocess.run([node, '--test', '--test-reporter=tap', *map(str, runtime_tests)],
                                     cwd=folder, text=True, capture_output=True, env={**os.environ, 'SENTINEL_PYTHON':sys.executable})
        sys.stdout.write(node_result.stdout)
        sys.stderr.write(node_result.stderr)
        node_result.check_returncode()
        counts = {}
        for label in ('tests', 'pass', 'fail', 'cancelled', 'skipped'):
            matches = re.findall(r'^# ' + label + r' (\d+)$', node_result.stdout, re.M)
            if not matches:
                raise SystemExit('Installed Node suite omitted its qualification totals')
            counts[label] = int(matches[-1])
        if counts['skipped'] or counts['fail'] or counts['cancelled']:
            raise SystemExit('Installed Node validation requires zero skipped or failed tests')
        report = {'version': atlas_sentinel.__version__, 'installed_root': str(installed),
                  'python': json.loads(python_report.read_text()), 'node': counts,
                  'excluded_source_suites': ['test_api_explorer.mjs', 'test_docs_navigation.mjs',
                                             'test_project_generator.mjs'],
                  'runtime_adoption': 'not performed'}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(f'Installed package {atlas_sentinel.__version__}: all runtime fixture suites passed with zero skips; Pages suites checked in source CI')


if __name__ == '__main__':
    main()
