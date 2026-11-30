"""Check committed generator inputs/artifacts without a Node runtime dependency.

To regenerate or compare fresh compiled output, use the isolated npm tooling in
`tools/project-generator-build`. This check detects stale canonical inputs and
modified/missing generated files; it does not install dependencies.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'site/assets/project-generator'

def check():
    manifest = json.loads((ASSETS / 'build-manifest.json').read_text())
    if manifest.get('schema') != 'sentinel.project-generator-build/1':
        raise ValueError('Invalid project-generator manifest')
    for base, key in [(ROOT, 'input_sha256'), (ASSETS, 'output_sha256')]:
        for name, expected in manifest[key].items():
            target = base / name
            if target.is_symlink() or not target.resolve().is_relative_to(base):
                raise ValueError('Unsafe generator manifest path')
            if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                raise ValueError(f'Stale generator input/artifact: {name}; run npm run build --prefix tools/project-generator-build')
    print('Project generator canonical inputs and compiled artifact hashes match')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.parse_args()
    try:
        check()
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'Project generator check failed: {error}\n')
