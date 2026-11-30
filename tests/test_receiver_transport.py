"""Receiver transport behaviour over real loopback HTTP, with synthetic fixtures only."""
import contextlib, json, pathlib, shutil, socket, subprocess, sys, tempfile, unittest, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = {'version': '1.1.0', 'project_id': 'fixture', 'title': 'Fixture', 'namespace': 'fixture', 'ttl_seconds': 90,
       'bindings': {}, 'roster': [{'seat': 'dev.lead', 'team': 'dev', 'runtime': 'codex'}]}


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def receiver(folder, tree=ROOT):
    config = folder / 'config.json'
    config.write_text(json.dumps(CFG))
    port = free_port()
    with (folder / 'stderr.txt').open('w') as stderr:
        process = subprocess.Popen(
            [sys.executable, '-B', str(tree / 'tools/sentinel.py'), 'serve', '--config', str(config),
             '--db', str(folder / 'journal.sqlite'), '--port', str(port)],
            stdout=subprocess.PIPE, stderr=stderr)
        try:
            assert b'Sentinel' in process.stdout.readline()
            process.stdout.readline()
            yield f'http://127.0.0.1:{port}'
        finally:
            process.terminate()
            process.communicate(timeout=5)


def fetch(url, data=None, headers=None):
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class AssetCoherence(Case):
    def test_running_receiver_serves_the_asset_bytes_it_started_with(self):
        tree = self.folder / 'tree'
        for part in ('tools', 'web'):
            shutil.copytree(ROOT / part, tree / part)
        routes = ['/assets/live-adapter.js', '/assets/sentinel.css', '/simulation.html']
        with receiver(self.folder, tree) as base:
            before = {route: fetch(base + route) for route in routes}
            (tree / 'web/assets/live-adapter.js').write_text('// replaced by an in-place upgrade')
            (tree / 'web/assets/sentinel.css').unlink()
            (tree / 'web/simulation.html').write_text('replaced')
            after = {route: fetch(base + route) for route in routes}
        self.assertEqual(before, after)

    def test_asset_missing_at_start_stays_unavailable(self):
        tree = self.folder / 'tree'
        for part in ('tools', 'web'):
            shutil.copytree(ROOT / part, tree / part)
        asset = tree / 'web/assets/sentinel.css'
        original = asset.read_bytes()
        asset.unlink()
        with receiver(self.folder, tree) as base:
            asset.write_bytes(original)
            status, _ = fetch(base + '/assets/sentinel.css')
        self.assertEqual(status, 503)


if __name__ == '__main__':
    unittest.main(verbosity=2)
