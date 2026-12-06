"""Project entry boundaries, opt-in rendering and real HTTP provenance."""
import hashlib
import json
import os
from pathlib import Path
import selectors
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import contextmanager
from html.parser import HTMLParser

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import sentinel as s
import web_entry as w

CFG = {'version':'1.1.0','project_id':'entry-fixture','title':'Entry fixture',
       'roster':[{'seat':'review.lead','team':'review','runtime':'stub'}],
       'namespace':'entry-fixture','ttl_seconds':90,'bindings':{}}


class ScriptInventory(HTMLParser):
    def __init__(self, body):
        super().__init__(); self.depth = 0; self.active = []; self.inert = []
        self.feed(body.decode())

    def handle_starttag(self, tag, attrs):
        if tag == 'template': self.depth += 1
        if tag == 'script': (self.inert if self.depth else self.active).append(dict(attrs))

    def handle_endtag(self, tag):
        if tag == 'template': self.depth -= 1


class Tests(unittest.TestCase):
    @contextmanager
    def running(self, folder, entry=None, overlay=False):
        root = Path(folder); config = root/'config.json'; db = root/'journal.sqlite'
        config.write_text(json.dumps(CFG))
        args = [sys.executable, str(s.ROOT/'tools/sentinel.py'), 'serve', '--config', str(config), '--db', str(db)]
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        args += ['--port', str(port), '--public-origin', 'http://127.0.0.1:18772']
        if entry is not None: args += ['--web-entry', str(entry)]
        if overlay: args += ['--unh-overlay']
        proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            with selectors.DefaultSelector() as ready:
                ready.register(proc.stdout, selectors.EVENT_READ)
                self.assertTrue(ready.select(5), 'fixture server failed to start')
            self.assertIn(b'Sentinel http://', proc.stdout.readline())
            self.assertEqual(json.loads(proc.stdout.readline().decode().removeprefix('Sentinel entry '))['source'], 'project' if entry else 'package')
            yield f'http://127.0.0.1:{port}'
        finally:
            proc.terminate(); proc.communicate(timeout=5)
        self.assertEqual(json.loads(config.read_text()), CFG)
        self.assertEqual(s.Store(db, CFG).status()['record_count'], 0)

    def get(self, base, route='/', headers=None):
        with urllib.request.urlopen(urllib.request.Request(base+route, headers=headers or {}), timeout=5) as response:
            return response.read(), response.headers

    def test_materializer_creates_only_real_entry_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder)/'sentinel.html'
            cmd = [sys.executable, str(s.ROOT/'tools/sentinel.py'), 'materialize-entry', '--output', str(entry)]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads(result.stdout); body = entry.read_bytes()
            self.assertEqual(receipt['entry_sha256'], hashlib.sha256(body).hexdigest())
            self.assertFalse(receipt['runtime_started']); self.assertFalse(receipt['overlay_enabled'])
            self.assertEqual(list(Path(folder).iterdir()), [entry])
            self.assertIn(b'<sentinel-shell mode="observed"', body)
            self.assertIn(w.OVERLAY_SLOT, body)
            scripts = ScriptInventory(body)
            self.assertEqual([x['src'] for x in scripts.active], ['./assets/live-adapter.js','./assets/task-view.js'])
            self.assertEqual([x['src'] for x in scripts.inert], ['./assets/unh-overlay.js'])
            result = subprocess.run(cmd, capture_output=True, timeout=5)
            self.assertNotEqual(result.returncode, 0); self.assertEqual(entry.read_bytes(), body)

    def test_default_wheel_entry_and_assets_remain_unchanged(self):
        with tempfile.TemporaryDirectory() as folder, self.running(folder) as base:
            body, headers = self.get(base)
            self.assertEqual(body, (s.ROOT/'web/live.html').read_bytes())
            self.assertEqual(headers['X-Sentinel-Entry-Source'], 'package')
            self.assertEqual(headers['X-Sentinel-Entry-SHA256'], hashlib.sha256(body).hexdigest())
            self.assertEqual(headers['X-Sentinel-Rendered-SHA256'], hashlib.sha256(body).hexdigest())
            self.assertNotIn('4788', headers['Content-Security-Policy'])

    def test_selected_entry_is_actual_served_source_with_inert_hook_by_default(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); entry = root/'sentinel.html'; w.materialize_entry(s.ROOT/'web/live.html', entry)
            entry.write_text(entry.read_text().replace('<title>Sentinel / Observed operations</title>', '<title>Consumer-owned entry</title>'))
            original = entry.read_bytes()
            (root/'private.txt').write_text('DO_NOT_SERVE')
            (root/'assets').mkdir(); (root/'assets/live-adapter.js').write_text('DO_NOT_SERVE')
            with self.running(folder, entry) as base:
                body, headers = self.get(base, headers={'Host':'127.0.0.1:18772'})
                self.assertEqual(body, original); self.assertIn(b'Consumer-owned entry', body)
                self.assertEqual(headers['X-Sentinel-Entry-Source'], 'project')
                self.assertEqual(headers['X-Sentinel-Entry-SHA256'], hashlib.sha256(original).hexdigest())
                self.assertNotIn('4788', headers['Content-Security-Policy'])
                self.assertFalse(any('unh-overlay.js' in script['src'] for script in ScriptInventory(body).active))
                for route in ['/private.txt', '/sentinel.html', '/../private.txt', '/%2e%2e/private.txt']:
                    with self.assertRaises(urllib.error.HTTPError) as error: self.get(base, route)
                    self.assertEqual(error.exception.code, 404)
                for route, (relative, _) in s.WEB_ROUTES.items():
                    if route == '/': continue
                    asset, h = self.get(base, route)
                    self.assertEqual(asset, (s.ROOT/'web'/relative).read_bytes())
                    self.assertIsNone(h.get('X-Sentinel-Entry-Source'))
                    self.assertNotIn('4788', h['Content-Security-Policy'])
                # The process serves the bytes reviewed at startup, not later edits.
                entry.write_text('changed after startup')
                self.assertEqual(self.get(base)[0], original)

    def test_opt_in_activates_same_entry_hook_with_exact_configured_project(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder)/'sentinel.html'; w.materialize_entry(s.ROOT/'web/live.html', entry)
            original = entry.read_bytes()
            with self.running(folder, entry, True) as base:
                body, headers = self.get(base)
                expected = w.load_entry(s.ROOT/'web/live.html', entry).render(CFG['project_id'], True)
                self.assertEqual(body, expected); self.assertNotIn(w.OVERLAY_SLOT, body)
                scripts = ScriptInventory(body)
                mounted = [x for x in scripts.active if 'data-sentinel-unh' in x]
                self.assertEqual(len(mounted), 1); self.assertEqual(mounted[0]['data-project'], CFG['project_id'])
                self.assertEqual(mounted[0]['src'], './assets/unh-overlay.js')
                self.assertEqual(headers['X-Sentinel-Entry-SHA256'], hashlib.sha256(original).hexdigest())
                self.assertEqual(headers['X-Sentinel-Rendered-SHA256'], hashlib.sha256(body).hexdigest())
                self.assertIn("script-src 'self' http://127.0.0.1:4788/overlay.js;", headers['Content-Security-Policy'])
                self.assertIn("connect-src 'self';", headers['Content-Security-Policy'])
                self.assertEqual(headers['X-Frame-Options'], 'DENY')
                for route, request_headers in [('/', {'Host':'unreviewed.example'}), ('/', {'Origin':'http://127.0.0.1:4788'}), ('/api/v2/snapshot', {'Sec-Fetch-Site':'same-site'})]:
                    with self.assertRaises(urllib.error.HTTPError) as error: self.get(base, route, request_headers)
                    self.assertEqual(error.exception.code, 403)
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(urllib.request.Request(base+'/v1/logs', data=b'{}', headers={'Origin':base,'Content-Type':'application/json'}))
                self.assertEqual(error.exception.code, 403)
                self.assertNotIn('native', json.loads(self.get(base, '/api/v1/snapshot')[0]))
                self.assertEqual(json.loads(self.get(base, '/api/v2/snapshot')[0])['native']['state'], 'waiting')

    def test_invalid_entry_is_rejected_before_journal_creation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); config = root/'config.json'; config.write_text(json.dumps(CFG))
            entry = root/'bad.html'; db = root/'new'/'journal.sqlite'; entry.write_text('<body>no integration hook</body>')
            result = subprocess.run([sys.executable, str(s.ROOT/'tools/sentinel.py'), 'serve', '--config', str(config), '--db', str(db), '--web-entry', str(entry)], capture_output=True, timeout=5)
            self.assertNotEqual(result.returncode, 0); self.assertIn(b'overlay template', result.stderr)
            self.assertFalse(db.parent.exists())

    def test_entry_bounds_encoding_and_hook_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder)/'entry.html'
            valid = (s.ROOT/'web/live.html').read_bytes().replace(b'</body>', w.OVERLAY_SLOT+b'\n</body>')
            for body in [b'x'*(w.MAX_ENTRY_BYTES+1), b'\xff'+valid, valid.replace(w.OVERLAY_SLOT,b''), valid.replace(w.OVERLAY_SLOT,w.OVERLAY_SLOT*2), valid.replace(b'</body>', b'')]:
                entry.write_bytes(body)
                with self.assertRaises(ValueError): w.load_entry(s.ROOT/'web/live.html', entry)
            other = Path(folder)/'secret.json'; other.write_bytes(valid)
            with self.assertRaises(ValueError): w.load_entry(s.ROOT/'web/live.html', other)
            with self.assertRaises(ValueError): w.materialize_entry(s.ROOT/'web/live.html', other)

    def test_symlinks_and_special_files_are_not_entries_or_overwrite_targets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); real = root/'real.html'; w.materialize_entry(s.ROOT/'web/live.html', real)
            link = root/'link.html'; link.symlink_to(real)
            with self.assertRaises(ValueError): w.load_entry(s.ROOT/'web/live.html', link)
            with self.assertRaises(FileExistsError): w.materialize_entry(s.ROOT/'web/live.html', link)
            directory = root/'dir.html'; directory.mkdir()
            with self.assertRaises(ValueError): w.load_entry(s.ROOT/'web/live.html', directory)
            if hasattr(os, 'mkfifo'):
                fifo = root/'pipe.html'; os.mkfifo(fifo)
                with self.assertRaises(ValueError): w.load_entry(s.ROOT/'web/live.html', fifo)

    def test_materializer_rejects_invalid_template_without_creating_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); template = root/'template.html'; output = root/'entry.html'
            for body in [w.OVERLAY_SLOT+b'</body>', b'x'*(w.MAX_ENTRY_BYTES-7)+b'</body>']:
                template.write_bytes(body)
                with self.assertRaises(ValueError): w.materialize_entry(template, output)
                self.assertFalse(output.exists())


if __name__ == '__main__': unittest.main(verbosity=2)
