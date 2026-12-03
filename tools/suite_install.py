"""Pure, bounded file projection for the existing project onboarding planner.

No filesystem writes, executable invocation, client registration or SDK imports.
Supporting documentation remains bound to the explicitly inventoried package.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import quote, unquote, urlsplit, urlunsplit

try:
    from . import ai_suite
except ImportError:
    import ai_suite

ROLES = ('sentinel-monitor', 'sentinel-setup', 'sentinel-namespace-inspector',
         'sentinel-evidence-triage', 'sentinel-integration-review')
COMMANDS = ('inspect-namespace', 'triage-evidence', 'plan-project-setup', 'review-integration')
PATTERNS = ('identity-before-interpretation', 'freshness-and-admission',
            'source-to-claim', 'read-only-handoff')
CATALOG = 'plugin/suite/catalog.json'
PREFIX = '.sentinel/suite'
INVENTORY = f'{PREFIX}/inventory.json'
MCP = '.sentinel/mcp.json'
SOURCES = {f'plugin/skills/{role}/SKILL.md' for role in ROLES} | {
    f'plugin/suite/commands/{name}.md' for name in COMMANDS} | {
    f'plugin/suite/patterns/{name}.md' for name in PATTERNS}
OWNED = {INVENTORY, MCP, f'{PREFIX}/{CATALOG}'} | {
    f'{PREFIX}/{source}' for source in SOURCES} | {
    f'{base}/skills/{role}/SKILL.md' for base in ('.agents', '.claude') for role in ROLES}
LINK = re.compile(r'(\[[^\]\n]*\]\()(<[^>\n]+>|[^)\s]+)(\))')


def packed(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def selections(setup, suite=None, mcp_command=None, mcp_mode=None, no_mcp=False):
    """Omitted arguments preserve selection, including calls from the old TUI."""
    selected = setup.get('suite', 'core') if suite is None else suite
    if selected not in ('core', 'full') or type(no_mcp) is not bool:
        raise ValueError('invalid suite selection')
    previous = setup.get('mcp')
    if previous is not None:
        if (not isinstance(previous, dict) or set(previous) != {'command', 'mode'}):
            raise ValueError('invalid saved MCP selection')
        _mcp_selection(previous['command'], previous['mode'])
    if no_mcp and (mcp_command is not None or mcp_mode is not None):
        raise ValueError('--no-mcp conflicts with MCP options')
    if no_mcp:
        chosen = None
    elif mcp_command is None and mcp_mode is None:
        chosen = previous
    else:
        command = mcp_command if mcp_command is not None else (previous or {}).get('command')
        mode = mcp_mode if mcp_mode is not None else (previous or {}).get('mode', 'legacy')
        chosen = _mcp_selection(command, mode)
    if chosen is not None and selected != 'full':
        raise ValueError('MCP review fragment requires the full suite; use --no-mcp to remove it')
    return selected, chosen


def _mcp_selection(command, mode):
    if (not isinstance(command, str) or not command or len(command) > 4096
            or any(ord(c) < 32 for c in command) or not Path(command).is_absolute()
            or str(Path(command)) != command or '..' in Path(command).parts
            or mode not in ('legacy', 'shared')):
        raise ValueError('MCP requires an explicit absolute executable path and receiver mode')
    return {'command': command, 'mode': mode}


def mcp_fragment(selection, project_id, namespace, port):
    _mcp_selection(selection['command'], selection['mode'])
    if selection['mode'] == 'shared' and not re.fullmatch(r'[a-z][a-z0-9-]{0,62}', namespace):
        raise ValueError('shared MCP namespace must be a stable lowercase namespace ID')
    return {'mcpServers': {'sentinel': {'command': selection['command'], 'args': [
        '--url', f'http://127.0.0.1:{port}', '--project', project_id,
        '--namespace', namespace, '--mode', selection['mode']]}}}


def _project_links(body, source, destination, package, project, sources):
    def rewrite(match):
        raw = match.group(2).removeprefix('<').removesuffix('>')
        url = urlsplit(raw)
        if url.scheme or url.netloc or not url.path:
            return match.group(0)
        target = (package / source).parent / unquote(url.path)
        target = target.resolve()
        if not target.is_relative_to(package) or not target.is_file():
            raise ValueError('suite reference is missing or outside the package')
        relative = target.relative_to(package).as_posix()
        if relative in sources:
            path = os.path.relpath(project / PREFIX / relative, (project / destination).parent)
        else:
            if not relative.startswith('docs/'):
                raise ValueError('unsupported supporting suite reference')
            path = str(target)
        result = urlunsplit(('', '', quote(path, safe='/.'), url.query, url.fragment))
        return f'{match.group(1)}<{result}>{match.group(3)}'
    return LINK.sub(rewrite, body)


def _catalog_bytes(package):
    path = package / CATALOG
    if path.is_symlink() or not path.resolve().is_relative_to(package):
        raise ValueError('suite catalog is outside the package')
    with path.open('rb') as stream:
        value = stream.read(65537)
    if len(value) > 65536:
        raise ValueError('suite catalog exceeds its bound')
    return value


def project(package, project_root, harness, port, project_id, namespace, mcp=None):
    """Return exactly allowlisted projected bytes and a noncircular inventory."""
    package, project_root = Path(package).resolve(), Path(project_root)
    catalog = _catalog_bytes(package)
    entries = ai_suite.load_suite(package)
    if _catalog_bytes(package) != catalog:
        raise ValueError('suite catalog changed while planning')
    if {entry.path for entry in entries} != SOURCES or len(entries) != len(SOURCES):
        raise ValueError('suite catalog differs from the supported installer inventory')
    for entry in entries:
        expected = (f'plugin/skills/{entry.id}/SKILL.md' if entry.section == 'roles'
                    else f'plugin/suite/{entry.section}/{entry.id}.md')
        if entry.path != expected:
            raise ValueError('suite identifier and source path differ')
    version = json.loads((package / 'module.json').read_text())['version']
    files, inventory = {}, []

    def add(source, destination, content, kind, raw=None):
        files[destination] = content
        inventory.append({'kind': kind, 'source': source,
                          'source_sha256': sha(raw) if raw is not None else None,
                          'destination': destination, 'projected_sha256': sha(content)})

    add(CATALOG, f'{PREFIX}/{CATALOG}', catalog, 'catalog', catalog)
    for entry in entries:
        source_body = entry.body.replace('127.0.0.1:8766', f'127.0.0.1:{port}')
        neutral = f'{PREFIX}/{entry.path}'
        body = _project_links(source_body, entry.path, neutral, package, project_root, SOURCES)
        add(entry.path, neutral, body.encode(), entry.section, entry.body.encode())
        if entry.section == 'roles':
            for base in ('.agents', '.claude') if harness == 'claude-code' else ('.agents',):
                destination = f'{base}/skills/{entry.id}/SKILL.md'
                body = _project_links(source_body, entry.path, destination, package, project_root, SOURCES)
                add(entry.path, destination, body.encode(), 'projected_skill', entry.body.encode())
    if mcp is not None:
        fragment = mcp_fragment(mcp, project_id, namespace, port)
        add(None, MCP, packed(fragment), 'mcp_review_fragment')
    result = {'schema_version': 'sentinel.suite-installation/1', 'selection': 'full',
              'package_root': str(package), 'package_version': version,
              'catalog_sha256': sha(catalog), 'documentation': 'package_bound',
              'agent_templates': [], 'slash_commands_registered': False,
              'mcp_registered': False, 'files': sorted(inventory, key=lambda row: row['destination'])}
    files[INVENTORY] = packed(result)
    if set(files) - OWNED:
        raise ValueError('suite projection exceeded its owned paths')
    return files, result
