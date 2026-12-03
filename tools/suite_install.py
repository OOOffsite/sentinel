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
RESOURCE_SCHEMA = 'sentinel.suite-installation/2'
RESOURCE_PROFILE = 'resources-only'
SKILL_TARGETS = ('agents', 'claude')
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


def resource_context(project_id, namespace, port):
    if (not isinstance(project_id, str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,62}', project_id)
            or not isinstance(namespace, str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,128}', namespace)
            or type(port) is not int or not 1024 <= port <= 65535):
        raise ValueError('resources require explicit project ID, namespace and port (1024–65535)')
    return {'project_id': project_id, 'namespace': namespace, 'port': port}


def resource_targets(targets):
    if (not isinstance(targets, (tuple, list)) or not 1 <= len(targets) <= 2
            or any(target not in SKILL_TARGETS for target in targets)
            or len(set(targets)) != len(targets)):
        raise ValueError('resources require explicit, unique skill targets: agents and/or claude')
    return [target for target in SKILL_TARGETS if target in targets]


def resource_selections(saved, project_id=None, namespace=None, port=None, skill_targets=None,
                        mcp_command=None, mcp_mode=None, no_mcp=False):
    """Resource context is metadata, never inferred from a receiver or harness."""
    previous = saved['context'] if saved else {}
    context = resource_context(*[value if value is not None else previous.get(name)
                                 for name, value in (('project_id', project_id),
                                                     ('namespace', namespace), ('port', port))])
    targets = resource_targets(skill_targets if skill_targets is not None
                               else saved.get('skill_targets') if saved else None)
    _, mcp = selections({'suite': 'full', 'mcp': saved.get('mcp') if saved else None},
                        mcp_command=mcp_command, mcp_mode=mcp_mode, no_mcp=no_mcp)
    if mcp is not None:
        mcp_fragment(mcp, **context)
    return context, targets, mcp


def resource_rows(targets, mcp):
    """Closed destination/source/kind map, shared by projection validation."""
    rows = {f'{PREFIX}/{CATALOG}': (CATALOG, 'catalog')}
    for source in SOURCES:
        kind = 'roles' if source.startswith('plugin/skills/') else source.split('/')[2]
        rows[f'{PREFIX}/{source}'] = (source, kind)
    for target in resource_targets(targets):
        for role in ROLES:
            rows[f'.{target}/skills/{role}/SKILL.md'] = (f'plugin/skills/{role}/SKILL.md', 'projected_skill')
    if mcp is not None:
        rows[MCP] = (None, 'mcp_review_fragment')
    return rows


def validate_resource_inventory(value):
    """Validate retained selection without reading package, receiver or service files."""
    fields = {'schema_version', 'profile', 'selection', 'skill_targets', 'context', 'mcp',
              'package_root', 'package_version', 'catalog_sha256', 'documentation',
              'agent_templates', 'slash_commands_registered', 'mcp_registered', 'files'}
    if (not isinstance(value, dict) or set(value) != fields
            or value['schema_version'] != RESOURCE_SCHEMA or value['profile'] != RESOURCE_PROFILE
            or value['selection'] != 'full' or value['documentation'] != 'package_bound'
            or value['agent_templates'] != [] or value['slash_commands_registered'] is not False
            or value['mcp_registered'] is not False or not isinstance(value['files'], list)
            or not isinstance(value['context'], dict)
            or set(value['context']) != {'project_id', 'namespace', 'port'}
            or not isinstance(value['package_root'], str) or len(value['package_root']) > 4096
            or not Path(value['package_root']).is_absolute()
            or str(Path(value['package_root'])) != value['package_root']
            or '..' in Path(value['package_root']).parts
            or any(ord(c) < 32 for c in value['package_root'])
            or not isinstance(value['package_version'], str) or not 1 <= len(value['package_version']) <= 64
            or not isinstance(value['catalog_sha256'], str)
            or not re.fullmatch('[a-f0-9]{64}', value['catalog_sha256'])):
        raise ValueError('invalid resources profile inventory')
    context, targets, mcp = resource_selections(value)
    if value['skill_targets'] != targets:
        raise ValueError('invalid resources skill target order')
    expected = resource_rows(targets, mcp)
    if len(value['files']) != len(expected):
        raise ValueError('resources inventory does not match selected destinations')
    seen, sources = set(), {}
    for row in value['files']:
        if (not isinstance(row, dict) or set(row) != {'kind', 'source', 'source_sha256',
                                                     'destination', 'projected_sha256'}
                or not isinstance(row['destination'], str) or row['destination'] in seen
                or row['destination'] not in expected
                or (row['source'], row['kind']) != expected[row['destination']]
                or not isinstance(row['projected_sha256'], str)
                or not re.fullmatch('[a-f0-9]{64}', row['projected_sha256'])):
            raise ValueError('invalid resources inventory entry')
        seen.add(row['destination'])
        if row['source'] is None:
            if (row['source_sha256'] is not None
                    or row['projected_sha256'] != sha(packed(mcp_fragment(mcp, **context)))):
                raise ValueError('resources MCP projection differs from its selection')
        else:
            if (not isinstance(row['source_sha256'], str)
                    or not re.fullmatch('[a-f0-9]{64}', row['source_sha256'])
                    or sources.setdefault(row['source'], row['source_sha256']) != row['source_sha256']):
                raise ValueError('invalid resources source hash')
            if row['source'] == CATALOG and row['projected_sha256'] != row['source_sha256']:
                raise ValueError('resources catalog projection differs from its source')
    if sources[CATALOG] != value['catalog_sha256']:
        raise ValueError('resources catalog hash differs')
    return value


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


def project(package, project_root, harness, port, project_id, namespace, mcp=None, *, skill_targets=None):
    """Return exactly allowlisted projected bytes and a noncircular inventory."""
    package, project_root = Path(package).resolve(), Path(project_root)
    targets = (resource_targets(skill_targets) if skill_targets is not None else
               ['agents', 'claude'] if harness == 'claude-code' else ['agents'])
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
            for target in targets:
                destination = f'.{target}/skills/{entry.id}/SKILL.md'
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


def project_resources(package, project_root, context, skill_targets, mcp=None):
    files, inventory = project(package, project_root, 'none', mcp=mcp,
                               skill_targets=skill_targets, **context)
    inventory.update(schema_version=RESOURCE_SCHEMA, profile=RESOURCE_PROFILE,
                     skill_targets=resource_targets(skill_targets),
                     context=resource_context(**context), mcp=mcp)
    validate_resource_inventory(inventory)
    files[INVENTORY] = packed(inventory)
    return files, inventory
