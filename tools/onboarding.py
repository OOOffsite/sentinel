"""Project-local setup plans shared by the CLI, optional TUI, and setup skill.

No command starts a service, installs a dependency, binds an agent, or changes
global harness settings. The ownership receipt is an undo ledger, not telemetry.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import stat
import sys
import tempfile

try:
    from . import sentinel
    from . import suite_install
except ImportError:
    import sentinel
    import suite_install

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = '.sentinel/installation.json'
SETTINGS = '.claude/settings.local.json'
EVENTS = ('SessionStart', 'PostToolUse', 'PostToolUseFailure', 'Stop', 'SessionEnd')
DATA = {'.sentinel/setup.json', '.sentinel/config.json', '.sentinel/roster.json', '.sentinel/.gitignore'}
OWNED = DATA | {'.sentinel/hook_capture.py'} | suite_install.OWNED | {
    f'{base}/skills/{skill}/SKILL.md'
    for base in ('.agents', '.claude') for skill in ('sentinel-setup', 'sentinel-monitor')}
MAX_FILE = 1024 * 1024


def packed(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def sha(value):
    return None if value is None else hashlib.sha256(value).hexdigest()


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def project_root(path):
    path = Path(path).expanduser().absolute()
    if path.is_symlink() or not path.is_dir():
        raise ValueError('project must be an existing directory, not a symlink')
    return path.resolve()


def checked(root, relative):
    """Refuse links/special files along owned relative paths; no recursive copies."""
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts:
        raise ValueError('invalid managed path')
    current = root
    for part in path.parts:
        current /= part
        if current.is_symlink():
            raise ValueError(f'symlink refused: {relative}')
        if current.exists():
            info = current.stat()
            if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise ValueError(f'special file refused: {relative}')
            if stat.S_ISREG(info.st_mode) and (info.st_nlink != 1 or info.st_size > MAX_FILE):
                raise ValueError(f'linked or oversized file refused: {relative}')
    return current


def read(root, relative):
    path = checked(root, relative)
    if not path.exists():
        return None
    with path.open('rb') as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise ValueError(f'oversized file: {relative}')
    return raw


@dataclass(frozen=True)
class Change:
    path: str
    before: bytes | None
    after: bytes | None


@dataclass(frozen=True)
class Plan:
    root: Path
    operation: str
    changes: tuple[Change, ...]
    checks: tuple[tuple[str, str | None], ...]
    commands: tuple[tuple[str, ...], ...] = ()
    suite_inventory: dict | None = None

    def public(self):
        receipt = next((c for c in self.changes if c.path == RECEIPT), None)
        old_hooks = strict_json(receipt.before)['hooks'] if receipt and receipt.before else {}
        new_hooks = strict_json(receipt.after)['hooks'] if receipt and receipt.after else {}
        result = {'operation': self.operation, 'project': str(self.root),
                'changes': [{'path': c.path, 'action': 'remove' if c.after is None else
                             'create' if c.before is None else 'update',
                             'before_sha256': sha(c.before), 'after_sha256': sha(c.after)}
                            for c in self.changes],
                'hook_changes': {'add': {k: v for k, v in new_hooks.items() if old_hooks.get(k) != v},
                                 'remove': {k: v for k, v in old_hooks.items() if new_hooks.get(k) != v}},
                'next_commands': [shlex.join(c) for c in self.commands],
                'suite_inventory': self.suite_inventory,
                'starts_services': False, 'binds_agents': False,
                'global_settings': False, 'runtime_verified': False}
        if self.operation in ('resources', 'resources-remove'):
            result.update(profile=suite_install.RESOURCE_PROFILE,
                          retained_metadata=[suite_install.INVENTORY] if self.operation == 'resources-remove' else [],
                          receiver_verified=False, hooks_verified=False, executable_verified=False)
        return result


def ledger(root):
    return _ledger_value(read(root, RECEIPT))


def _ledger_value(raw):
    if raw is None:
        return None
    value = strict_json(raw)
    if (not isinstance(value, dict) or set(value) != {'schema_version', 'state', 'files', 'hooks'}
            or value['schema_version'] != '1.0.0' or value['state'] not in {'installed', 'removed'}
            or not isinstance(value['files'], dict) or set(value['files']) - OWNED
            or any(not isinstance(h, str) or not re.fullmatch('[a-f0-9]{64}', h)
                   for h in value['files'].values())
            or not isinstance(value['hooks'], dict) or set(value['hooks']) - set(EVENTS)):
        raise ValueError('invalid installation receipt')
    for event, fragment in value['hooks'].items():
        if (not isinstance(fragment, dict) or set(fragment) != {'hooks'}
                or not isinstance(fragment['hooks'], list) or len(fragment['hooks']) != 1
                or not isinstance(fragment['hooks'][0], dict)
                or set(fragment['hooks'][0]) != {'type', 'command', 'timeout'}
                or fragment['hooks'][0]['type'] != 'command'
                or not isinstance(fragment['hooks'][0]['command'], str)
                or fragment['hooks'][0]['timeout'] != 2):
            raise ValueError('invalid owned hook fragment')
    return value


def _resource_profile(root, prior):
    """Recognize only owned metadata; never inspect an unowned receiver path."""
    if prior is None or suite_install.INVENTORY not in prior['files']:
        return False
    # A resources-only receipt cannot be adopted by legacy init even when its
    # marker is missing/corrupt. Mixed records also fail through their marker.
    if not set(prior['files']) - suite_install.OWNED:
        return True
    raw = read(root, suite_install.INVENTORY)
    if raw is None or sha(raw) != prior['files'][suite_install.INVENTORY]:
        return False
    value = strict_json(raw)
    return (isinstance(value, dict) and (value.get('schema_version') == suite_install.RESOURCE_SCHEMA
                                       or 'profile' in value))


def _resource_state(root):
    """Admit only a fresh ledger or an exactly owned resources profile."""
    observed = {RECEIPT: read(root, RECEIPT)}
    prior = _ledger_value(observed[RECEIPT])
    if prior is not None and (prior['hooks'] or suite_install.INVENTORY not in prior['files']
                              or set(prior['files']) - suite_install.OWNED):
        raise ValueError('resources refuse legacy or mixed installation ownership')
    raw = read(root, suite_install.INVENTORY)
    observed[suite_install.INVENTORY] = raw
    if prior is None:
        if raw is not None:
            raise ValueError('orphan suite inventory; resources will not adopt unowned metadata')
        return None, None, observed
    if raw is None or sha(raw) != prior['files'][suite_install.INVENTORY]:
        raise ValueError('owned resources inventory was edited or is missing')
    inventory = suite_install.validate_resource_inventory(strict_json(raw))
    expected = {suite_install.INVENTORY: sha(raw)}
    if prior['state'] == 'installed':
        expected.update({row['destination']: row['projected_sha256'] for row in inventory['files']})
    if prior['files'] != expected:
        raise ValueError('resources receipt differs from the exclusive profile inventory')
    return prior, inventory, observed


def _plan_resources(root, prior, inventory, files, observed, operation):
    """Use the existing transaction for both resource projection and removal."""
    changes = []
    owned = prior['files'] if prior else {}
    for path in sorted(set(files) | set(owned)):
        before = observed[path] if path in observed else read(root, path)
        observed[path] = before
        if path in owned:
            if sha(before) != owned[path]:
                raise ValueError(f'owned resource was edited or is missing: {path}')
        elif before is not None:
            raise ValueError(f'existing unmanaged resource: {path}')
        after = files.get(path)
        if before != after:
            changes.append(Change(path, before, after))
    receipt = packed({'schema_version': '1.0.0',
                      'state': 'removed' if operation == 'resources-remove' else 'installed',
                      'files': {path: sha(content) for path, content in files.items()}, 'hooks': {}})
    if observed[RECEIPT] != receipt:
        changes.append(Change(RECEIPT, observed[RECEIPT], receipt))
    return Plan(root, operation, tuple(changes),
                tuple((path, sha(content)) for path, content in observed.items()),
                suite_inventory=inventory)


def plan_resources(repo, project_id=None, namespace=None, port=None, skill_targets=None,
                   mcp_command=None, mcp_mode=None, no_mcp=False):
    root = project_root(repo)
    prior, saved, observed = _resource_state(root)
    context, targets, mcp = suite_install.resource_selections(
        saved, project_id, namespace, port, skill_targets, mcp_command, mcp_mode, no_mcp)
    files, inventory = suite_install.project_resources(ROOT, root, context, targets, mcp)
    return _plan_resources(root, prior, inventory, files, observed, 'resources')


def plan_resources_remove(repo):
    root = project_root(repo)
    prior, inventory, observed = _resource_state(root)
    if prior is None:
        raise ValueError('no owned resources profile to remove')
    return _plan_resources(root, prior, inventory,
                           {suite_install.INVENTORY: observed[suite_install.INVENTORY]},
                           observed, 'resources-remove')


def verify_resources(repo):
    root = project_root(repo)
    prior, inventory, observed = _resource_state(root)
    problems = ([] if prior else ['resources profile is absent'])
    for path, expected in (prior['files'] if prior else {}).items():
        actual = observed[path] if path in observed else read(root, path)
        if sha(actual) != expected:
            problems.append(f'owned resource was edited or is missing: {path}')
    return {'installation': prior['state'] if prior else 'absent',
            'profile': suite_install.RESOURCE_PROFILE, 'resources_valid': not problems,
            'problems': problems, 'suite_inventory': inventory,
            'retained_metadata': [suite_install.INVENTORY] if prior and prior['state'] == 'removed' else [],
            'mcp_registered': False, 'receiver_verified': False, 'hooks_verified': False,
            'executable_verified': False, 'runtime_verified': False,
            'note': 'Resource projection only. Receiver, hooks, executable and runtime remain unchecked.'}


def setup_config(root):
    raw = read(root, '.sentinel/setup.json')
    if raw is None:
        raise ValueError('setup configuration is missing; preview initialization first')
    value = strict_json(raw)
    if (not isinstance(value, dict) or value.get('schema_version') != '1.0.0'
            or not isinstance(value.get('project_id'), str)
            or not re.fullmatch(r'[a-z][a-z0-9-]{0,62}', value['project_id'])
            or not isinstance(value.get('namespace'), str) or len(value['namespace']) > 128
            or value.get('harness') not in ('none', 'claude-code')
            or type(value.get('port')) is not int or not 1024 <= value['port'] <= 65535
            or not isinstance(value.get('hook_token'), str)
            or not re.fullmatch('[a-f0-9]{32}', value['hook_token'])):
        raise ValueError('invalid setup configuration; inspect it before changing setup')
    sentinel.token(value['namespace'])
    suite_install.selections(value)
    return value


def hook_settings(raw):
    settings = {} if raw is None else strict_json(raw)
    if not isinstance(settings, dict) or not isinstance(settings.get('hooks', {}), dict):
        raise ValueError('settings must be a JSON object with an object hooks field')
    if any(not isinstance(rows, list) for rows in settings.get('hooks', {}).values()):
        raise ValueError('hook event entries must be arrays')
    return settings


def merge_hooks(raw, old, new):
    settings = hook_settings(raw)
    hooks = settings.setdefault('hooks', {})
    for event in set(old) | set(new):
        rows = hooks.get(event, [])
        if not isinstance(rows, list):
            raise ValueError(f'invalid existing hooks for {event}')
        if event in old:
            old_command = old[event]['hooks'][0]['command']
            for row in rows:
                commands = row.get('hooks', []) if isinstance(row, dict) else []
                if (row != old[event] and isinstance(commands, list)
                        and any(isinstance(h, dict) and h.get('command') == old_command for h in commands)):
                    raise ValueError('owned hook was edited; reconcile before changing setup')
            rows = [r for r in rows if r != old[event]]
        if event in new and new[event] not in rows:
            rows.append(new[event])
        if rows:
            hooks[event] = rows
        else:
            hooks.pop(event, None)
    if not hooks:
        settings.pop('hooks', None)
    return packed(settings)


def plan_init(repo, project_id, namespace, title=None, port=8766, harness='none',
              suite=None, mcp_command=None, mcp_mode=None, no_mcp=False):
    root = project_root(repo)
    if not re.fullmatch(r'[a-z][a-z0-9-]{0,62}', project_id):
        raise ValueError('project ID must be lowercase letters, digits and hyphens, starting with a letter')
    sentinel.token(namespace)
    if len(namespace) > 128 or type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError('invalid namespace or port (1024–65535)')
    if harness not in {'none', 'claude-code'}:
        raise ValueError('unsupported hook harness')
    prior = ledger(root)
    if _resource_profile(root, prior):
        raise ValueError('resources profile requires sentinel-project resources; legacy init is refused')
    existing_setup = read(root, '.sentinel/setup.json')
    if existing_setup and prior is None:
        raise ValueError('unmanaged setup exists; inspect it before initialization')
    setup = setup_config(root) if existing_setup is not None else {}
    suite, mcp = suite_install.selections(setup, suite, mcp_command, mcp_mode, no_mcp)
    if setup and (setup.get('project_id'), setup.get('namespace')) != (project_id, namespace):
        raise ValueError('project or namespace changed; migrate retained data explicitly')
    setup.update(schema_version='1.0.0', project_id=project_id, namespace=namespace,
                 harness=harness, port=port, hook_token=setup.get('hook_token', secrets.token_hex(16)))
    if suite == 'full' or 'suite' in setup:
        setup['suite'] = suite
    if mcp is not None:
        setup['mcp'] = mcp
    else:
        setup.pop('mcp', None)
    roster = [{'seat': 'project.observer', 'team': 'project', 'runtime': 'claude-code' if harness == 'claude-code' else 'codex'}]
    config = sentinel.validate_config({'version': '1.1.0', 'project_id': project_id,
              'title': title or project_id, 'namespace': namespace, 'ttl_seconds': 90,
              'bindings': {}, 'roster': roster})
    files = {'.sentinel/setup.json': packed(setup), '.sentinel/config.json': packed(config),
             '.sentinel/roster.json': packed(roster), '.sentinel/.gitignore': b'*\n!.gitignore\n'}
    if prior and read(root, '.sentinel/.gitignore') is not None:
        files['.sentinel/.gitignore'] = read(root, '.sentinel/.gitignore')
    # Retain verified identity bindings and operator changes to these data files.
    if prior and read(root, '.sentinel/config.json') is not None:
        config = sentinel.validate_config(strict_json(read(root, '.sentinel/config.json')))
        if (config['project_id'], config['namespace']) != (project_id, namespace):
            raise ValueError('receiver configuration identity differs')
        files['.sentinel/config.json'] = read(root, '.sentinel/config.json')
        files['.sentinel/roster.json'] = read(root, '.sentinel/roster.json') or packed(config['roster'])
    for base in ('.agents', '.claude') if harness == 'claude-code' else ('.agents',):
        for skill in ('sentinel-setup', 'sentinel-monitor'):
            content = (ROOT / f'plugin/skills/{skill}/SKILL.md').read_text()
            files[f'{base}/skills/{skill}/SKILL.md'] = content.replace('127.0.0.1:8766', f'127.0.0.1:{port}').encode()
    inventory = None
    if suite == 'full':
        projected, inventory = suite_install.project(ROOT, root, harness, port, project_id, namespace, mcp)
        files.update(projected)
    hooks = {}
    if harness == 'claude-code':
        files['.sentinel/hook_capture.py'] = (ROOT / 'tools/hook_capture.py').read_bytes()
        command = shlex.join([sys.executable, str(root / '.sentinel/hook_capture.py')])
        hooks = {e: {'hooks': [{'type': 'command', 'command': command, 'timeout': 2}]} for e in EVENTS}
    changes = []
    checks = {RECEIPT: sha(read(root, RECEIPT))}
    for path in sorted(set(files) | (set(prior['files']) if prior else set())):
        before = read(root, path)
        checks[path] = sha(before)
        if before is not None and prior is None:
            raise ValueError(f'existing unmanaged file: {path}')
        if before is not None and prior and path not in DATA and sha(before) != prior['files'].get(path):
            raise ValueError(f'owned file was edited: {path}')
        after = files.get(path, before if path in DATA else None)
        if before != after:
            changes.append(Change(path, before, after))
    settings_before = read(root, SETTINGS)
    checks[SETTINGS] = sha(settings_before)
    if hooks or (prior and prior['hooks']):
        settings_after = merge_hooks(settings_before, prior['hooks'] if prior else {}, hooks)
        if settings_after != settings_before:
            changes.append(Change(SETTINGS, settings_before, settings_after))
    receipt = packed({'schema_version': '1.0.0', 'state': 'installed',
                      'files': {k: sha(v) for k, v in files.items()}, 'hooks': hooks})
    if read(root, RECEIPT) != receipt:
        changes.append(Change(RECEIPT, read(root, RECEIPT), receipt))
    serve = ['sentinel-openrig', 'serve', '--config', str(root / '.sentinel/config.json'),
             '--db', str(root / '.sentinel/journal.sqlite3'), '--port', str(port)]
    if hooks:
        serve += ['--hook-dir', str(root / '.sentinel')]
    return Plan(root, 'init', tuple(changes), tuple(checks.items()),
                (('sentinel-project', 'doctor', '--repo', str(root)), tuple(serve)), inventory)


def plan_remove(repo):
    root = project_root(repo)
    prior = ledger(root)
    if _resource_profile(root, prior):
        raise ValueError('resources profile requires sentinel-project resources --remove')
    if prior is None:
        raise ValueError('no owned installation receipt')
    changes = []
    checks = {RECEIPT: sha(read(root, RECEIPT))}
    for path, expected in prior['files'].items():
        before = read(root, path)
        checks[path] = sha(before)
        if path in DATA or before is None:
            continue
        if sha(before) != expected:
            raise ValueError(f'owned file was edited; preserving it: {path}')
        changes.append(Change(path, before, None))
    before = read(root, SETTINGS)
    checks[SETTINGS] = sha(before)
    if prior['hooks'] and before is not None:
        after = merge_hooks(before, prior['hooks'], {})
        if after != before:
            changes.append(Change(SETTINGS, before, after))
    receipt = packed({'schema_version': '1.0.0', 'state': 'removed',
                      'files': {k: h for k, h in prior['files'].items() if k in DATA}, 'hooks': {}})
    if read(root, RECEIPT) != receipt:
        changes.append(Change(RECEIPT, read(root, RECEIPT), receipt))
    return Plan(root, 'remove', tuple(changes), tuple(checks.items()))


def replace(root, change):
    path = checked(root, change.path)
    if read(root, change.path) != change.before:
        raise ValueError(f'file changed since preview: {change.path}')
    if change.after is None:
        path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    checked(root, change.path)
    fd, temporary = tempfile.mkstemp(prefix='.sentinel-write-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(change.after)
            stream.flush()
            os.fsync(stream.fileno())
        if read(root, change.path) != change.before:
            raise ValueError(f'file changed during apply: {change.path}')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def apply(plan):
    """Apply a preview with precondition checks, a writer lock and bounded rollback.

    The trusted local account remains the security boundary. This is not a
    filesystem sandbox against a hostile process running as the same account.
    """
    try:
        import fcntl
    except ImportError:
        raise ValueError('project setup writes currently require macOS or Linux') from None
    directory = checked(plan.root, '.sentinel')
    directory.mkdir(mode=0o700, exist_ok=True)
    lock_path = checked(plan.root, '.sentinel/.setup.lock')
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path, expected in plan.checks:
            if sha(read(plan.root, path)) != expected:
                raise ValueError(f'file changed since preview: {path}')
        completed = []
        try:
            for change in plan.changes:
                replace(plan.root, change)
                completed.append(change)
        except Exception:
            for change in reversed(completed):
                # Preserve a concurrent operator edit instead of overwriting it.
                if read(plan.root, change.path) == change.after:
                    replace(plan.root, Change(change.path, change.after, change.before))
            raise
    finally:
        os.close(fd)
    return {'applied': len(plan.changes), **plan.public()}


def doctor(repo):
    root = project_root(repo)
    prior = ledger(root)
    if _resource_profile(root, prior):
        return verify_resources(root)
    if prior is None:
        return {'installation': 'absent', 'runtime_verified': False}
    setup = setup_config(root)
    config = sentinel.validate_config(strict_json(read(root, '.sentinel/config.json')))
    problems = [p for p, h in prior['files'].items() if p not in DATA and sha(read(root, p)) != h]
    if (config['project_id'], config['namespace']) != (setup['project_id'], setup['namespace']):
        problems.append('receiver identity differs')
    settings = hook_settings(read(root, SETTINGS))
    for event, fragment in prior['hooks'].items():
        if fragment not in settings.get('hooks', {}).get(event, []):
            problems.append(f'hook fragment missing: {event}')
    try:
        from . import hook_capture
    except ImportError:
        import hook_capture
    evidence = hook_capture.snapshot(root / '.sentinel', setup['project_id'], setup['namespace'], limit=10)
    inventory_raw = (read(root, suite_install.INVENTORY)
                     if suite_install.INVENTORY in prior['files'] else None)
    inventory = (strict_json(inventory_raw) if inventory_raw is not None
                 and sha(inventory_raw) == prior['files'].get(suite_install.INVENTORY) else None)
    if prior['state'] == 'installed':
        if (setup.get('suite', 'core') == 'full') != (inventory is not None):
            problems.append('suite selection differs from owned projection')
        mcp = setup.get('mcp')
        fragment = read(root, suite_install.MCP) if suite_install.MCP in prior['files'] else None
        if mcp is not None:
            expected = packed(suite_install.mcp_fragment(mcp, setup['project_id'], setup['namespace'], setup['port']))
            if fragment != expected or suite_install.MCP not in prior['files']:
                problems.append('MCP review fragment binding differs')
        elif suite_install.MCP in prior['files']:
            problems.append('MCP selection differs from owned projection')
    return {'installation': prior['state'], 'configuration_valid': not problems, 'problems': problems,
            'suite_selection': setup.get('suite', 'core'), 'suite_inventory': inventory,
            'mcp_registered': False,
            'dependencies_on_path': {name: shutil.which(name) is not None for name in ('rig', 'node', 'claude')},
            'dependency_versions_verified': False, 'hooks': evidence, 'runtime_verified': False,
            'note': 'Hook receipts, native exporter activity and independently accepted work are separate evidence.'}


def add_commands(sub):
    init = sub.add_parser('init', help='Preview a project-local monitor and optional hooks; --apply writes')
    init.add_argument('--repo', type=Path, default=Path.cwd())
    init.add_argument('--project-id', required=True)
    init.add_argument('--namespace', required=True)
    init.add_argument('--title')
    init.add_argument('--port', type=int, default=8766)
    init.add_argument('--harness', choices=['none', 'claude-code'], default='none')
    init.add_argument('--suite', choices=['core', 'full'], help='Full suite is opt-in; omitted preserves prior selection')
    init.add_argument('--mcp-command', help='Absolute executable for an inert project-local MCP review fragment; requires full suite')
    init.add_argument('--mcp-mode', choices=['legacy', 'shared'], help='Receiver mode for the inert MCP review fragment')
    init.add_argument('--no-mcp', action='store_true', help='Remove only the unchanged owned MCP review fragment')
    init.add_argument('--apply', action='store_true')
    resources = sub.add_parser('resources', help='Preview the project-local instruction suite without receiver or hook setup')
    resources.add_argument('--repo', type=Path, default=Path.cwd())
    resources.add_argument('--project-id', help='Explicit resource context on first adoption')
    resources.add_argument('--namespace', help='Explicit resource context on first adoption')
    resources.add_argument('--port', type=int, help='Explicit resource context on first adoption; no receiver configuration is inferred')
    resources.add_argument('--skill-target', dest='skill_targets', action='append', choices=suite_install.SKILL_TARGETS,
                           help='Repeat to select independent agents and/or claude skill destinations')
    resources.add_argument('--mcp-command', help='Absolute executable path for an inert MCP review fragment')
    resources.add_argument('--mcp-mode', choices=['legacy', 'shared'])
    resources.add_argument('--no-mcp', action='store_true')
    action = resources.add_mutually_exclusive_group()
    action.add_argument('--verify', action='store_true', help='Verify owned resources without receiver or runtime checks')
    action.add_argument('--remove', action='store_true', help='Remove unchanged owned payloads; retain profile inventory')
    resources.add_argument('--apply', action='store_true')
    for name in ('doctor', 'remove', 'hooks', 'tui'):
        parser = sub.add_parser(name, help={'doctor': 'Inspect configuration and bounded hook evidence',
            'remove': 'Preview removing unchanged owned integration files; retains data',
            'hooks': 'Read bounded independent hook metadata', 'tui': 'Open the optional guided terminal setup'}[name])
        parser.add_argument('--repo', type=Path, default=Path.cwd())
        if name == 'remove':
            parser.add_argument('--apply', action='store_true')
        if name == 'hooks':
            parser.add_argument('--limit', type=int, default=100)


def run(args):
    if args.command == 'tui':
        try:
            from .onboarding_tui import launch
        except ImportError:
            try:
                from onboarding_tui import launch
            except ImportError:
                raise ValueError('TUI extra missing; install sentinel-openrig[tui] from the development checkout') from None
        launch(args.repo)
        return
    if args.command == 'resources':
        options = (args.project_id, args.namespace, args.port, args.skill_targets,
                   args.mcp_command, args.mcp_mode)
        if (args.verify or args.remove) and (any(value is not None for value in options) or args.no_mcp):
            raise ValueError('resources verify/remove cannot change resource selections')
        if args.verify:
            if args.apply:
                raise ValueError('resources --verify is read-only; --apply is not accepted')
            result = verify_resources(args.repo)
        else:
            plan = (plan_resources_remove(args.repo) if args.remove else
                    plan_resources(args.repo, *options, no_mcp=args.no_mcp))
            result = apply(plan) if args.apply else plan.public()
    elif args.command == 'init':
        plan = plan_init(args.repo, args.project_id, args.namespace, args.title, args.port, args.harness,
                         args.suite, args.mcp_command, args.mcp_mode, args.no_mcp)
        result = apply(plan) if args.apply else plan.public()
    elif args.command == 'remove':
        plan = plan_remove(args.repo)
        result = apply(plan) if args.apply else plan.public()
    else:
        result = doctor(args.repo)
        if args.command == 'hooks':
            try:
                from .hook_capture import snapshot
            except ImportError:
                from hook_capture import snapshot
            setup = setup_config(project_root(args.repo))
            result = snapshot(project_root(args.repo) / '.sentinel', setup['project_id'], setup['namespace'], limit=args.limit)
    print(json.dumps(result, indent=2))
