"""Run the complete fixture suites against an installed package in a scratch copy.

Requires the optional test dependencies and the explicitly pinned exporter path.
Does not install packages or change the installed package's files.
"""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile


def main():
    import atlas_sentinel
    installed = Path(atlas_sentinel.__file__).resolve().parent
    source = Path(__file__).resolve().parents[1]
    if installed == source:
        raise SystemExit('Expected an installed package outside the source checkout')
    upstream = os.environ.get('SENTINEL_UPSTREAM_PATH')
    if not upstream or not Path(upstream).is_file():
        raise SystemExit('SENTINEL_UPSTREAM_PATH must name the pinned test exporter')
    node = os.environ.get('SENTINEL_TEST_NODE', 'node')
    # Tests resolve assets and subprocess entrypoints relative to their package.
    # Copy from the installed artifact, never from the source implementation.
    with tempfile.TemporaryDirectory(prefix='sentinel-installed-check-') as folder:
        package = Path(folder) / 'atlas_sentinel'
        shutil.copytree(installed, package, ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copytree(source / 'tests', package / 'tests', ignore=shutil.ignore_patterns('__pycache__'))
        subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', str(package / 'tests'),
                        '-p', 'test_*.py'], cwd=folder, check=True)
        subprocess.run([node, '--test', *map(str, sorted((package / 'tests').glob('*.mjs')))],
                       cwd=folder, check=True)
    print(f'Installed package {atlas_sentinel.__version__}: all fixture suites passed')


if __name__ == '__main__':
    main()
