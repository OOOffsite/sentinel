"""A local setup workspace over the same plans used by the CLI and setup skill.

The TUI owns presentation only. It never starts services or substitutes a visual
readiness state for the engine's filesystem checks and independent telemetry.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unicodedata

from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.theme import Theme
from textual.widgets import Button, ContentSwitcher, DataTable, Footer, Input, Label, OptionList, Select, Static, TextArea
from textual.widgets.option_list import Option

try:
    from . import onboarding
except ImportError:
    import onboarding

INK = '#080e13'
CYAN = '#70dced'
LIME = '#beff63'
MUTED = '#a5b7bf'
AMBER = '#ecc77b'


def literal(value) -> str:
    """User-controlled paths and errors are plain text, never Rich markup/ANSI."""
    return ''.join((f'\\x{ord(c):02x}' if ord(c) < 256 else f'\\u{ord(c):04x}')
                   if unicodedata.category(c) in {'Cc', 'Cf'} else c for c in str(value))


def file_description(path: str) -> tuple[str, str]:
    known = {
        '.sentinel/config.json': ('Receiver configuration', 'Project identity, namespace, declared roster and verified bindings for the local receiver.'),
        '.sentinel/roster.json': ('Declared seat roster', 'The planned observer seat. A declaration is not evidence of a running agent.'),
        '.sentinel/setup.json': ('Setup identity', 'Local setup preferences and the ownership binding used by independent hook metadata.'),
        '.sentinel/.gitignore': ('Private state exclusion', 'Keeps local Sentinel state out of normal Git additions.'),
        '.sentinel/hook_capture.py': ('Hook capture helper', 'A bounded local metadata recorder. It captures allowed categories, not prompts or tool bodies.'),
        '.sentinel/installation.json': ('Ownership receipt', 'Tracks generated files and hook fragments so later changes can be reviewed or removed.'),
        '.claude/settings.local.json': ('Claude project settings', 'Merges only Sentinel-owned hook fragments while preserving unrelated project settings.'),
    }
    if path in known:
        return known[path]
    if '/skills/' in path:
        harness, _, skill, _ = path.split('/', 3)
        return (f'{harness} / {skill.removeprefix("sentinel-")} skill', 'Project-local instructions shared with the command-line workflow. Installing a skill does not execute it.')
    return (path, 'A project-local file listed in the reviewed setup plan.')


class RawReport(ModalScreen):
    """Optional machine-readable detail, separate from the guided workspace."""
    BINDINGS = [('escape', 'dismiss', 'Close')]
    CSS = '''
    RawReport { align: center middle; background: #080e13 80%; }
    #raw-dialog { width: 92%; height: 88%; background: #0e181f; border: solid #70dced; padding: 1 2; }
    #raw-title { height: 2; color: #70dced; text-style: bold; }
    #preview { height: 1fr; border: none; background: #080e13; }
    #raw-close { height: 3; margin-top: 1; min-width: 12; }
    '''

    def __init__(self, report):
        super().__init__()
        self.report = report

    def compose(self) -> ComposeResult:
        with Vertical(id='raw-dialog'):
            yield Static('RAW REPORT  /  canonical engine output', id='raw-title')
            yield TextArea(json.dumps(self.report, indent=2), read_only=True,
                           show_line_numbers=False, id='preview')
            yield Button('Close · Esc', id='raw-close')

    @on(Button.Pressed, '#raw-close')
    def close_report(self):
        self.dismiss()


class SetupApp(App):
    TITLE = 'SENTINEL // guided setup'
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = [
        Binding('ctrl+p', 'preview', 'Preview', priority=True),
        Binding('f5', 'verify', 'Verify', priority=True),
        Binding('f6', 'raw', 'Raw report', priority=True),
        Binding('ctrl+q', 'quit', 'Exit', priority=True),
        Binding('f2', 'configure', 'Configure', show=False),
        Binding('f3', 'review', 'Review', show=False),
        Binding('f4', 'readiness', 'Readiness', show=False),
    ]
    CSS = '''
    Screen { background: #080e13; color: #f0f5f4; }
    #brand-bar { height: 3; padding: 0 2; border-bottom: solid #273a44; }
    #brand { width: 1fr; content-align: left middle; }
    #mode { width: 25; content-align: right middle; color: #a5b7bf; }
    #scope { height: 1; padding: 0 2; color: #8096a2; }
    #body { height: 1fr; padding: 1 1 0 1; }
    #rail { width: 25; border-right: solid #273a44; padding: 0 1; }
    #rail-title { height: 2; color: #8096a2; }
    #navigation { height: 8; border: none; padding: 0; background: transparent; }
    #navigation .option-list--option { padding: 0 1; }
    #navigation .option-list--option-highlighted { background: #152b30; color: #70dced; text-style: bold; }
    #rail-note { margin-top: 2; color: #a5b7bf; height: auto; }
    #workspace { width: 1fr; height: 1fr; padding: 0 2; }
    .workspace-pane { height: 1fr; }
    .pane-title { height: 2; text-style: bold; color: #f0f5f4; }
    .pane-description { height: auto; margin-bottom: 1; color: #a5b7bf; }
    #form { height: 1fr; padding-right: 1; }
    .form-row { height: 3; }
    .form-row Label { width: 19; height: 3; content-align: left middle; color: #a5b7bf; }
    Input { width: 1fr; height: 3; background: #0e181f; border: none; border-bottom: solid #273a44; padding: 0 1; }
    Input:focus { border: none; border-bottom: solid #70dced; background: #14222b; }
    Select { width: 1fr; height: 3; }
    Select > SelectCurrent { height: 3; border: none; border-bottom: solid #273a44; background: #0e181f; }
    Select:focus > SelectCurrent { border: none; border-bottom: solid #70dced; }
    #source-note { margin-top: 1; height: auto; color: #a5b7bf; }
    #review-summary { height: auto; max-height: 4; color: #a5b7bf; margin-bottom: 1; }
    #review-split { height: 1fr; }
    #changes { width: 42%; height: 1fr; border: none; background: #080e13; }
    DataTable > .datatable--header { background: #14222b; color: #a5b7bf; text-style: none; }
    DataTable > .datatable--cursor { background: #152b30; color: #70dced; }
    #detail-pane { width: 1fr; border-left: solid #273a44; padding-left: 2; margin-left: 1; }
    #change-detail { height: auto; }
    #readiness-scroll { height: 1fr; }
    #readiness-report { height: auto; }
    #actions { height: 3; padding: 0 2; margin-top: 1; }
    Button { height: 3; margin-right: 1; min-width: 12; border: none; background: #14222b; }
    Button:focus { text-style: bold; border-bottom: solid #70dced; }
    #plan { background: #70dced; color: #080e13; }
    #apply { background: #beff63; color: #080e13; }
    #apply:disabled { background: #14222b; color: #8096a2; }
    #remove { color: #ecc77b; }
    #status { height: 2; padding: 0 2; content-align: left middle; }
    Footer { height: 1; background: #0e181f; color: #a5b7bf; }
    FooterKey > .footer-key--key { background: #14222b; color: #70dced; }
    DataTable, VerticalScroll, OptionList, TextArea {
        scrollbar-size: 1 1; scrollbar-color: #273a44; scrollbar-background: #080e13;
        scrollbar-color-hover: #70dced; scrollbar-color-active: #70dced;
    }
    .compact #brand-bar { height: 2; padding: 0 1; }
    .compact #mode { width: 19; }
    .compact #scope { padding: 0 1; }
    .compact #body { padding: 0 0 0 0; }
    .compact #rail { width: 19; padding: 0 1; }
    .compact #rail-title { height: 1; }
    .compact #rail-note { display: none; }
    .compact #workspace { padding: 0 1; }
    .compact .pane-title { height: 1; }
    .compact .pane-description { margin-bottom: 0; }
    .compact .form-row { height: 2; }
    .compact .form-row Label { width: 15; height: 2; }
    .compact Input { height: 2; }
    .compact #harness-row { height: 3; }
    .compact #source-note { margin-top: 0; }
    .compact #review-summary { max-height: 3; margin-bottom: 0; }
    .compact #review-split { layout: vertical; }
    .compact #changes { width: 100%; height: 1fr; min-height: 4; }
    .compact #detail-pane { width: 100%; height: 1fr; min-height: 4; border-left: none; border-top: solid #273a44; margin-left: 0; padding: 0; }
    .compact #actions { padding: 0 1; margin-top: 0; }
    .compact Button { min-width: 10; padding: 0 1; margin-right: 1; }
    .compact #status { padding: 0 1; }
    '''

    def __init__(self, repo):
        super().__init__()
        self.register_theme(Theme(name='sentinel', primary=CYAN, secondary=LIME,
            accent=CYAN, warning=AMBER, success=LIME, error='#ee8b86',
            foreground='#f0f5f4', background=INK, surface='#0e181f', panel='#14222b',
            variables={'footer-key-foreground': CYAN, 'footer-key-background': '#14222b'}))
        self.theme = 'sentinel'
        self.repo = str(Path(repo).expanduser().absolute())
        self.plan = None
        self.last_report = {'state': 'not_checked', 'runtime_verified': False}
        self._rows = []
        self._mounted = False
        self._signature = None
        slug = re.sub('[^a-z0-9-]', '-', Path(self.repo).name.lower()).strip('-')[:63]
        if not slug or not slug[0].isalpha():
            slug = 'project'
        self.defaults = dict(project=slug, namespace=slug + '-local', port='8766', harness='none')
        self.initial_note = 'Choose native OpenRig telemetry, or add independent Claude Code hook metadata.'
        try:
            root = onboarding.project_root(self.repo)
            if onboarding.ledger(root) is not None:
                saved = onboarding.setup_config(root)
                if saved['harness'] in {'none', 'claude-code'}:
                    self.defaults.update(project=saved['project_id'], namespace=saved['namespace'],
                                         port=str(saved['port']), harness=saved['harness'])
                    self.initial_note = 'Saved local identity loaded. Preview checks ownership before any write.'
        except (ValueError, OSError, TypeError, KeyError):
            self.initial_note = 'Existing setup needs inspection. Verify shows the local configuration result.'

    def compose(self) -> ComposeResult:
        with Horizontal(id='brand-bar'):
            yield Static(Text.assemble(('SENTINEL', f'bold {LIME}'), (' // ', CYAN), ('monitor the situation', MUTED)), id='brand')
            yield Static('LOCAL SETUP', id='mode')
        yield Static('', id='scope')
        with Horizontal(id='body'):
            with Vertical(id='rail'):
                yield Static('SETUP WORKSPACE', id='rail-title')
                yield OptionList(Option('1 Configure F2', id='configure'),
                                 Option('2 Changes   F3', id='review'),
                                 Option('3 Readiness F4', id='readiness'), id='navigation')
                yield Static('Prepare local files.\nObserve with Sentinel.\nOperate with OpenRig.\n\nRuntime evidence remains unverified here.', id='rail-note')
            with ContentSwitcher(initial='configure', id='workspace'):
                with Vertical(id='configure', classes='workspace-pane'):
                    yield Static('Connect your project', classes='pane-title')
                    yield Static('Identity first. Preview every local change before applying.', classes='pane-description')
                    with VerticalScroll(id='form'):
                        for key, label, value in [('repo', 'Project directory', self.repo),
                                ('project', 'Project ID', self.defaults['project']),
                                ('namespace', 'Namespace', self.defaults['namespace']),
                                ('port', 'Receiver port', self.defaults['port'])]:
                            with Horizontal(classes='form-row'):
                                yield Label(label)
                                yield Input(str(value), id=key)
                        with Horizontal(classes='form-row', id='harness-row'):
                            yield Label('Hook source')
                            yield Select([('Native OpenRig only', 'none'),
                                          ('Claude Code · independent metadata', 'claude-code')],
                                         value=self.defaults['harness'], allow_blank=False, id='harness')
                        yield Static(self.initial_note, id='source-note')
                with Vertical(id='review', classes='workspace-pane'):
                    yield Static('Review local changes', classes='pane-title')
                    yield Static('No plan yet. Preview from Configure to see exact paths and hook commands.', id='review-summary')
                    with Horizontal(id='review-split'):
                        yield DataTable(id='changes', cursor_type='row', show_row_labels=False)
                        with VerticalScroll(id='detail-pane'):
                            yield Static('Select a planned change to inspect its purpose and exact target.', id='change-detail')
                with Vertical(id='readiness', classes='workspace-pane'):
                    yield Static('Local readiness', classes='pane-title')
                    with VerticalScroll(id='readiness-scroll'):
                        yield Static('Not checked yet.\n\nVerify reads the selected project’s configuration, ownership receipt and bounded hook metadata.\n\nDependency presence, version compatibility and live telemetry are separate checks.', id='readiness-report')
        with Horizontal(id='actions'):
            yield Button('Preview', id='plan')
            yield Button('Apply plan', id='apply', disabled=True)
            yield Button('Verify', id='verify')
            yield Button('Remove…', id='remove')
        yield Static('Start with Configure, then Preview. No services are started by setup.', id='status')
        yield Footer()

    def on_mount(self):
        self.screen.set_class(self.size.width < 100 or self.size.height < 32, 'compact')
        table = self.query_one('#changes', DataTable)
        table.add_column('Action', width=7)
        table.add_column('Target', width=23)
        self.query_one('#navigation', OptionList).highlighted = 0
        self._signature = self.fields()
        self._mounted = True
        self.update_scope()
        self.query_one('#repo', Input).focus()

    def on_resize(self, event):
        self.screen.set_class(event.size.width < 100 or event.size.height < 32, 'compact')
        if self._mounted:
            self.update_scope()

    def fields(self):
        return tuple(self.query_one('#' + key, Input).value for key in ('repo', 'project', 'namespace', 'port')) + (self.query_one('#harness', Select).value,)

    def update_scope(self):
        repo, _, namespace, _, _ = self.fields()
        context = Text(f'{literal(namespace)}  ·  {literal(repo)}', no_wrap=True, overflow='ellipsis')
        context.truncate(max(1, self.size.width - 4), overflow='ellipsis')
        self.query_one('#scope', Static).update(context)

    def status(self, message, tone=CYAN):
        self.query_one('#status', Static).update(Text(literal(message), style=tone))

    def invalidate(self):
        self.plan = None
        self.query_one('#apply', Button).disabled = True
        self.query_one('#apply', Button).label = 'Apply plan'

    def input_changed(self):
        if not self._mounted or self.fields() == self._signature:
            return
        self._signature = self.fields()
        self.invalidate()
        self.update_scope()
        self.last_report = {'state': 'inputs_changed', 'runtime_verified': False}
        self._rows = []
        self.query_one('#changes', DataTable).clear()
        self.query_one('#review-summary', Static).update('Configuration changed. Preview again to review the current project and namespace.')
        self.query_one('#change-detail', Static).update('No current plan. Preview the edited configuration to inspect its changes.')
        self.query_one('#readiness-report', Static).update('Inputs changed. Verify the selected project directory again; prior checks do not describe these inputs.')
        self.query_one('#mode', Static).update('NOT PREVIEWED')
        self.status('Inputs changed. Preview again before applying local files.', AMBER)

    def on_input_changed(self, _event):
        self.input_changed()

    def on_select_changed(self, _event):
        self.input_changed()

    def navigate(self, pane):
        self.query_one('#workspace', ContentSwitcher).current = pane
        self.query_one('#navigation', OptionList).highlighted = ('configure', 'review', 'readiness').index(pane)
        target = {'configure': '#repo', 'review': '#changes', 'readiness': '#readiness-scroll'}[pane]
        # The newly selected pane becomes focusable after its layout refresh.
        self.call_after_refresh(self.query_one(target).focus)

    @on(OptionList.OptionSelected, '#navigation')
    def select_pane(self, event):
        self.navigate(event.option.id)

    def action_configure(self):
        self.navigate('configure')
        self.query_one('#repo', Input).focus()

    def action_review(self):
        self.navigate('review')
        self.query_one('#changes', DataTable).focus()

    def action_readiness(self):
        self.navigate('readiness')
        self.query_one('#readiness-scroll', VerticalScroll).focus()

    def check_action(self, action, parameters):
        if action in {'preview', 'verify', 'raw', 'configure', 'review', 'readiness'} and isinstance(self.screen, RawReport):
            return False
        return super().check_action(action, parameters)

    def action_raw(self):
        self.push_screen(RawReport(self.last_report))

    def present_plan(self, value, *, applied=False):
        self.last_report = value
        changes = value.get('changes', [])
        hooks = value.get('hook_changes', {})
        operation = value.get('operation', 'init')
        self.query_one('#apply', Button).label = 'Apply removal' if operation == 'remove' and not applied else 'Apply plan'
        verb = 'Applied' if applied else 'Removal preview' if operation == 'remove' else 'Preview ready'
        self.query_one('#review-summary', Static).update(Text(
            f'{verb} · {len(changes)} file changes · {sum(len(rows) for rows in hooks.values())} hook changes\n'
            + ('Journals, configuration and history are retained.' if operation == 'remove' else 'Local files only. Services and agent bindings are unchanged.'), style=MUTED))
        self._rows = [('file', row) for row in changes]
        self._rows += [('hook', {'action': action, 'event': event, 'fragment': fragment})
                       for action, rows in hooks.items() for event, fragment in rows.items()]
        table = self.query_one('#changes', DataTable)
        table.clear()
        for kind, row in self._rows:
            label = file_description(row['path'])[0] if kind == 'file' else row['event']
            action = row['action']
            table.add_row(Text(action.upper(), style=AMBER if action in {'remove', 'update'} else LIME), Text(literal(label), no_wrap=True, overflow='ellipsis'))
        if self._rows:
            table.move_cursor(row=0)
            self.show_detail(0)
        else:
            self.query_one('#change-detail', Static).update('No file changes are needed for this configuration. Verify the local installation next.')
        self.navigate('review')
        self.query_one('#mode', Static).update('LOCAL FILES APPLIED' if applied else 'PREVIEW ONLY')

    @on(DataTable.RowHighlighted, '#changes')
    def change_highlighted(self, event):
        self.show_detail(event.cursor_row)

    def show_detail(self, index):
        if not 0 <= index < len(self._rows):
            return
        kind, row = self._rows[index]
        detail = Text()
        if kind == 'file':
            title, description = file_description(row['path'])
            detail.append(literal(title) + '\n', style=f'bold {CYAN}')
            detail.append(literal(row['path']) + '\n\n')
            detail.append(description + '\n\n', style=MUTED)
            detail.append('Action  ', style=MUTED)
            detail.append(row['action'].upper() + '\n', style=AMBER if row['action'] in {'update', 'remove'} else LIME)
            for name in ('before', 'after'):
                fingerprint = row[name + '_sha256']
                detail.append(f'{name.capitalize()}   ', style=MUTED)
                detail.append((fingerprint[:16] + '…' if fingerprint else 'absent') + '\n')
            if row['path'] == onboarding.SETTINGS:
                detail.append('\nSelect a hook row for the exact command and event.', style=CYAN)
        else:
            detail.append(literal(row['event']) + '\n', style=f'bold {CYAN}')
            detail.append(f'{row["action"].upper()} project hook\n\n', style=LIME if row['action'] == 'add' else AMBER)
            detail.append('Command\n', style=MUTED)
            for hook in row['fragment']['hooks']:
                detail.append(literal(hook['command']) + '\n\n')
                detail.append(f'Timeout  {hook["timeout"]} seconds\n', style=MUTED)
            detail.append('\nMetadata only. A configured hook is not evidence that it has run.', style=MUTED)
        self.query_one('#change-detail', Static).update(detail)
        self.query_one('#detail-pane', VerticalScroll).scroll_home(animate=False)

    def show_error(self, error):
        self.invalidate()
        self.last_report = {'error': str(error), 'runtime_verified': False}
        self.query_one('#readiness-report', Static).update(Text(
            'Readiness is not current. The last operation did not complete.\n\n'
            + literal(error) + '\n\nResolve the reported issue, then Verify again.', style=AMBER))
        self._rows = []
        self.query_one('#changes', DataTable).clear()
        self.query_one('#review-summary', Static).update('Setup needs attention. No completion is claimed.')
        self.query_one('#change-detail', Static).update(Text('Inspect this before continuing\n\n', style=f'bold {AMBER}') + Text(literal(error)) + Text('\n\nReturn to Configure to adjust the inputs, then preview again.', style=MUTED))
        self.query_one('#mode', Static).update('NEEDS ATTENTION')
        self.navigate('review')
        self.status('The operation did not complete. Review the detail before retrying.', AMBER)

    def action_preview(self):
        try:
            repo, project, namespace, port, harness = self.fields()
            self.plan = onboarding.plan_init(repo, project, namespace, port=int(port), harness=harness)
            self.present_plan(self.plan.public())
            self.query_one('#apply', Button).disabled = False
            self.status('Review targets and hook commands. Apply writes this exact preview.')
        except (ValueError, OSError, TypeError, KeyError) as error:
            self.show_error(error)

    def action_verify(self):
        self.invalidate()
        try:
            value = onboarding.doctor(self.query_one('#repo', Input).value)
            self.last_report = value
            report = Text()
            report.append('PROJECT DIRECTORY\n', style=f'bold {CYAN}')
            report.append(literal(self.query_one('#repo', Input).value) + '\n\n')
            report.append('CONFIGURATION\n', style=f'bold {CYAN}')
            state = value['installation']
            report.append('Installation  ', style=MUTED)
            report.append(state + '\n', style=LIME if state == 'installed' else AMBER)
            if state == 'absent':
                report.append('No owned setup receipt. Configure and preview local initialization.\n\n', style=MUTED)
            else:
                valid = value.get('configuration_valid', False)
                report.append('Owned files   ', style=MUTED)
                report.append('checks passed\n\n' if valid else 'needs attention\n\n', style=LIME if valid else AMBER)
                for problem in value.get('problems', []):
                    report.append('• ' + literal(problem) + '\n', style=AMBER)
            report.append('DEPENDENCIES\n', style=f'bold {CYAN}')
            report.append(f'Python        {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} · this interpreter\n')
            dependencies = value.get('dependencies_on_path', {})
            for label, name, purpose in [('OpenRig', 'rig', 'native agent control'), ('Node.js', 'node', 'pinned telemetry exporter'), ('Claude Code', 'claude', 'optional project hooks')]:
                detected = dependencies.get(name)
                status = 'on PATH' if detected is True else 'not on PATH' if detected is False else 'not checked'
                report.append(f'{label:<14}{status} · {purpose}\n', style=MUTED)
            report.append('Presence does not verify dependency versions.\n\n', style=MUTED)
            report.append('EVIDENCE\n', style=f'bold {CYAN}')
            hook = value.get('hooks', {})
            if hook.get('project_id') and hook.get('namespace'):
                report.append('Saved identity ', style=MUTED)
                report.append(literal(hook['project_id']) + ' / ' + literal(hook['namespace']) + '\n')
                if (hook['project_id'], hook['namespace']) != (self.query_one('#project', Input).value, self.query_one('#namespace', Input).value):
                    report.append('Form identity differs from saved setup. Preview will check this; no migration is implied.\n', style=AMBER)
            report.append('Hook receipts ', style=MUTED)
            report.append(f'{hook.get("state", "not checked")} · {hook.get("retained_count", 0)} retained\n')
            if hook.get('reason'):
                report.append('Reason        ' + literal(hook['reason']).replace('_', ' ') + '\n', style=MUTED)
            report.append('Runtime       unverified\n', style=AMBER)
            report.append('Native exporter activity and accepted work need their own evidence.', style=MUTED)
            self.query_one('#readiness-report', Static).update(report)
            self.query_one('#mode', Static).update('LOCAL CHECK DONE')
            self.navigate('readiness')
            self.status('Local checks completed. Live receiver and native telemetry remain unverified.')
        except (ValueError, OSError, TypeError, KeyError) as error:
            self.show_error(error)

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == 'plan':
            self.action_preview()
        elif event.button.id == 'verify':
            self.action_verify()
        elif event.button.id == 'remove':
            try:
                self.plan = onboarding.plan_remove(self.query_one('#repo', Input).value)
                self.present_plan(self.plan.public())
                self.query_one('#apply', Button).disabled = False
                self.status('Removal preview only. Owned integration is removed on Apply; history stays.', AMBER)
            except (ValueError, OSError, TypeError, KeyError) as error:
                self.show_error(error)
        elif event.button.id == 'apply' and self.plan is not None:
            plan = self.plan
            self.invalidate()
            try:
                self.present_plan(onboarding.apply(plan), applied=True)
                self.status('Local changes applied. Verify the configuration next.', LIME)
            except (ValueError, OSError, TypeError, KeyError) as error:
                self.show_error(error)


def launch(repo):
    SetupApp(repo).run()
