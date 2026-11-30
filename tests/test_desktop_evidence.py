import copy
import hashlib
import json
import os
from pathlib import Path
import selectors
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import desktop_evidence as d

PARENT='019f0c5d-7f33-7901-b39a-7abe6f081b65'
SUCCESSOR='01a22a61-47e0-7011-b203-dc7d60807243'
TURN='01a22bb8-f14b-7493-a53a-9b1106f1b530'
BINDING=d.Binding('lily-ai-phx','local','fixture-epoch','a'*64,(PARENT,SUCCESSOR),90)
CFG={'version':'1.1.0','project_id':'lily-ai-phx','title':'Desktop evidence fixture','namespace':'desktop-fixture',
     'ttl_seconds':90,'bindings':{},'roster':[{'seat':'continuity.secondary','team':'continuity','runtime':'codex'}]}

def observation(captured='100000000000'):
    return {'schema':'lily.codex-host-observation/1','source':'codex.wait_threads','host_id':'local',
            'collector_observed_ns':captured,'timestamp_precision':'unknown' if captured is None else 'one_second',
            'snapshot':{'schemaVersion':1,'thread':{'id':PARENT,'hostId':'local'},
                        'latestTurn':{'id':TURN,'status':'inProgress','startedAt':1,'completedAt':None,'error':None}}}

def envelope(obs=None):
    value={'schema':'sentinel.desktop-evidence-source/1','project_id':'lily-ai-phx','host_id':'local',
           'epoch_id':'fixture-epoch','policy_sha256':'a'*64,'observations':[observation() if obs is None else obs]}
    sign(value)
    return value

def sign(value):
    value['observations_sha256']=hashlib.sha256(json.dumps(value['observations'],sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    return value

def fixture_server():
    """Inject the proposed guarded seam in memory; copied source stays unchanged."""
    source_path,config_path,db_path,port,enabled=sys.argv[2:7]
    binding=BINDING
    if len(sys.argv)>7:
        declaration=json.loads(Path(sys.argv[7]).read_text());declaration['thread_ids']=tuple(declaration['thread_ids'])
        binding=d.Binding(**declaration)
    code=(ROOT/'tools/sentinel.py').read_text()
    anchor="                if p.path=='/api/v1/status': return self.send(200,store.status())"
    assert code.count(anchor)==1, 'baseline receiver seam changed; review required'
    seam="""                if p.path=='/api/v3/desktop-evidence' and desktop_reader is not None:
                    if p.query: return self.send(400,{'error':'invalid query'})
                    value=desktop_reader.snapshot()
                    return self.send(503 if value['state']=='unavailable' else 200,value)
"""
    # Binding exists only in this fixture. Main owns real CLI/package/server wiring.
    config=json.loads(Path(config_path).read_text())
    reader=d.DesktopEvidence(Path(source_path),binding,config['project_id']) if enabled=='yes' else None
    namespace={'__file__':str(ROOT/'tools/sentinel.py'),'__name__':'sentinel_receiver_fixture','desktop_reader':reader}
    exec(compile(code.replace(anchor,seam+anchor),str(ROOT/'tools/sentinel.py'),'exec'),namespace)
    namespace['server'](namespace['Store'](Path(db_path),config),int(port))


class Tests(unittest.TestCase):
    def setUp(self):
        # macOS aliases /var and /tmp; the reader intentionally refuses symlink ancestors.
        self.tmp=tempfile.TemporaryDirectory(dir=Path(tempfile.gettempdir()).resolve())
        self.path=Path(self.tmp.name)/'source.json';self.data=envelope();self.write()
        self.reader=d.DesktopEvidence(self.path,BINDING,'lily-ai-phx')

    def tearDown(self):self.tmp.cleanup()
    def write(self):self.path.write_text(json.dumps(self.data))

    def test_native_turn_metadata_and_age_are_separate(self):
        value=self.reader.snapshot(101000000000)
        self.assertEqual(value['state'],'observed')
        self.assertEqual(value['threads'][0]['collector_age_ns'],'1000000000')
        self.assertEqual(value['threads'][0]['reported_turn_status'],'inProgress')
        self.assertEqual(value['claims']['task_execution'],'unverified')
        self.assertNotIn(str(self.path),json.dumps(value))

    def test_unknown_age_never_uses_import_or_turn_start(self):
        self.data=envelope(observation(None));self.write()
        value=self.reader.snapshot(999000000000)
        self.assertEqual(value['state'],'unknown')
        self.assertEqual(value['threads'][0]['freshness'],'unknown')
        self.assertIsNone(value['threads'][0]['collector_age_ns'])

    def test_stale_and_future_sources_never_become_fresh(self):
        self.assertEqual(self.reader.snapshot(191000000000)['state'],'stale')
        future=self.reader.snapshot(99000000000)
        self.assertEqual(future['state'],'unknown')
        self.assertEqual(future['threads'][0]['freshness'],'future')

    def test_wrong_project_host_epoch_or_policy_refused(self):
        for key in ['project_id','host_id','epoch_id','policy_sha256']:
            with self.subTest(key=key):
                self.data=envelope();self.data[key]='wrong';self.write()
                value=self.reader.snapshot(101000000000)
                self.assertEqual(value['state'],'unavailable');self.assertEqual(value['reason'],'source_binding_changed')
                self.assertEqual(value['threads'],[])
        with self.assertRaises(d.EvidenceError):d.DesktopEvidence(self.path,BINDING,'other-project')

    def test_tampered_metadata_and_foreign_session_refused(self):
        self.data['observations'][0]['snapshot']['latestTurn']['status']='completed';self.write()
        self.assertEqual(self.reader.snapshot()['reason'],'source_integrity_failure')
        self.data=envelope();self.data['observations'][0]['snapshot']['thread']['id']='00000000-0000-0000-0000-000000000000'
        sign(self.data);self.write()
        self.assertEqual(self.reader.snapshot()['reason'],'source_binding_changed')

    def test_duplicate_json_unknown_payload_and_symlink_refused(self):
        self.path.write_text('{"project_id":"lily","project_id":"foreign"}')
        self.assertEqual(self.reader.snapshot()['reason'],'duplicate_json_key')
        self.data=envelope();self.data['observations'][0]['snapshot']['private_prompt']='must not render';sign(self.data);self.write()
        value=self.reader.snapshot();self.assertEqual(value['state'],'unavailable');self.assertNotIn('must not render',json.dumps(value))
        original=self.path.with_suffix('.saved');self.path.rename(original);self.path.symlink_to(original)
        self.assertEqual(self.reader.snapshot()['reason'],'source_unavailable')

    def test_nonfinite_huge_number_and_boolean_schema_fail_safely(self):
        raw=json.dumps(envelope())
        for number in ('1e999','9'*5000):
            self.path.write_text(raw.replace('"startedAt": 1','"startedAt": '+number))
            value=self.reader.snapshot()
            self.assertEqual(value['state'],'unavailable');self.assertEqual(value['reason'],'invalid_source_contract')
            self.assertEqual(value['threads'],[])
        self.data=envelope();self.data['observations'][0]['snapshot']['schemaVersion']=True;sign(self.data);self.write()
        self.assertEqual(self.reader.snapshot()['reason'],'invalid_source_contract')

    def test_missing_oversized_and_nonregular_source_refused(self):
        self.path.write_text('x'*(d.MAX_BYTES+1))
        self.assertEqual(self.reader.snapshot()['reason'],'source_size_or_type')
        self.path.unlink();os.mkfifo(self.path)
        self.assertEqual(self.reader.snapshot()['reason'],'source_size_or_type')
        self.path.unlink();self.assertEqual(self.reader.snapshot()['reason'],'source_unavailable')

    def directory_source(self, name):
        parent=Path(self.tmp.name)/name/'nested';parent.mkdir(parents=True)
        path=parent/'source.json';path.write_text(json.dumps(envelope()))
        return path,d.DesktopEvidence(path,BINDING,'lily-ai-phx')

    def assert_unavailable(self, value):
        self.assertEqual(value['state'],'unavailable');self.assertEqual(value['threads'],[])
        self.assertIsNone(value['source_sha256']);self.assertNotIn(self.tmp.name,json.dumps(value))

    def test_parent_or_ancestor_symlink_replacement_after_construction_refused(self):
        for ancestor in (False,True):
            with self.subTest(ancestor=ancestor):
                path,reader=self.directory_source('trusted-'+str(ancestor))
                rogue,_=self.directory_source('rogue-'+str(ancestor))
                victim=path.parent.parent if ancestor else path.parent
                target=rogue.parent.parent if ancestor else rogue.parent
                victim.rename(victim.with_name(victim.name+'-saved'));victim.symlink_to(target,target_is_directory=True)
                self.assert_unavailable(reader.snapshot(101000000000))

    def test_real_directory_replacement_after_construction_refused(self):
        path,reader=self.directory_source('trusted')
        path.parent.rename(path.parent.with_name('saved'));path.parent.mkdir()
        path.write_text(json.dumps(envelope()))
        value=reader.snapshot(101000000000);self.assert_unavailable(value)
        self.assertEqual(value['reason'],'source_directory_changed')

    def test_parent_leaf_race_never_reads_replacement_tree(self):
        for symlink in (False,True):
            with self.subTest(symlink=symlink):
                path,reader=self.directory_source('race-'+str(symlink))
                rogue,_=self.directory_source('replacement-'+str(symlink))
                rogue_inode=(rogue.stat().st_dev,rogue.stat().st_ino)
                original_open=os.open;opened=[];switched=False
                def raced_open(name,flags,*args,**kwargs):
                    nonlocal switched
                    if str(name) in (str(path),path.name) and not switched:
                        switched=True;path.parent.rename(path.parent.with_name('saved'))
                        if symlink:path.parent.symlink_to(rogue.parent,target_is_directory=True)
                        else:rogue.parent.rename(path.parent)
                    fd=original_open(name,flags,*args,**kwargs)
                    info=os.fstat(fd);opened.append((info.st_dev,info.st_ino))
                    return fd
                with mock.patch.object(d.os,'open',side_effect=raced_open):
                    value=reader.snapshot(101000000000)
                self.assertTrue(switched);self.assertNotIn(rogue_inode,opened)
                self.assert_unavailable(value)

    def test_atomic_leaf_replacement_in_same_directory_remains_supported(self):
        old_inode=self.path.stat().st_ino
        changed=envelope();changed['observations'][0]['snapshot']['latestTurn']['status']='completed';sign(changed)
        replacement=self.path.with_suffix('.new');replacement.write_text(json.dumps(changed));replacement.replace(self.path)
        self.assertNotEqual(old_inode,self.path.stat().st_ino)
        value=self.reader.snapshot(101000000000)
        self.assertEqual(value['state'],'observed');self.assertEqual(value['threads'][0]['reported_turn_status'],'completed')

    def test_descriptors_closed_after_success_refusal_and_constructor_failure(self):
        original_open=os.open;opened=[]
        def tracked_open(*args,**kwargs):
            fd=original_open(*args,**kwargs);opened.append(fd);return fd
        with mock.patch.object(d.os,'open',side_effect=tracked_open) as patched_open:
            with mock.patch.object(d.os,'supports_dir_fd',os.supports_dir_fd|{patched_open}):
                reader=d.DesktopEvidence(self.path,BINDING,'lily-ai-phx')
                self.assertEqual(reader.snapshot(101000000000)['state'],'observed')
                self.path.unlink();self.assert_unavailable(reader.snapshot())
                os.mkfifo(self.path);self.assert_unavailable(reader.snapshot())
                self.path.unlink();self.write()
                with mock.patch.object(d.os,'fdopen',side_effect=OSError('private open failure')):
                    self.assert_unavailable(reader.snapshot())
                with mock.patch.object(d.os,'fstat',side_effect=OSError('private stat failure')):
                    self.assert_unavailable(reader.snapshot())
                with self.assertRaises(d.EvidenceError):
                    d.DesktopEvidence(self.path.parent/'missing'/'source.json',BINDING,'lily-ai-phx')
        self.assertTrue(opened)
        for fd in set(opened):
            with self.assertRaises(OSError):os.fstat(fd)

    def test_secure_traversal_capabilities_required_without_fallback(self):
        for name,value in [('O_NOFOLLOW',0),('O_DIRECTORY',0),('O_NONBLOCK',0),('supports_dir_fd',set())]:
            with self.subTest(capability=name),mock.patch.object(d.os,name,value):
                with self.assertRaises(d.EvidenceError) as error:d.DesktopEvidence(self.path,BINDING,'lily-ai-phx')
                self.assertEqual(str(error.exception),'secure_traversal_unsupported')

    def test_parent_traversal_and_initial_symlink_paths_refused(self):
        with self.assertRaises(d.EvidenceError):
            d.DesktopEvidence(self.path.parent/'..'/self.path.parent.name/self.path.name,BINDING,'lily-ai-phx')
        alias=Path(self.tmp.name)/'alias';alias.symlink_to(self.path.parent,target_is_directory=True)
        with self.assertRaises(d.EvidenceError):d.DesktopEvidence(alias/self.path.name,BINDING,'lily-ai-phx')

    def test_reading_does_not_rewrite_or_touch_legacy_journal(self):
        before=self.path.read_bytes();self.reader.snapshot(101000000000)
        self.assertEqual(before,self.path.read_bytes());self.assertEqual(list(Path(self.tmp.name).iterdir()),[self.path])

    def test_native_error_and_status_payloads_are_never_reflected(self):
        self.data['observations'][0]['snapshot']['latestTurn']['error']={'message':'/private/secret-path token-private'}
        self.data['observations'][0]['snapshot']['thread']['status']={'type':'active','private':'private-context'}
        sign(self.data);self.write()
        value=self.reader.snapshot(101000000000)
        self.assertEqual(value['state'],'observed')
        self.assertNotIn('private',json.dumps(value));self.assertNotIn('secret',json.dumps(value))

    def receiver(self,enabled=True):
        self.data=envelope(observation(str(time.time_ns())));self.write()
        cfg=Path(self.tmp.name)/'cfg.json';cfg.write_text(json.dumps(CFG))
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        proc=subprocess.Popen([sys.executable,'-B',__file__,'--serve-fixture',str(self.path),str(cfg),str(Path(self.tmp.name)/'journal.sqlite'),str(port),'yes' if enabled else 'no'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.addCleanup(lambda: self.stop(proc))
        sel=selectors.DefaultSelector();self.addCleanup(sel.close);sel.register(proc.stdout,selectors.EVENT_READ)
        self.assertTrue(sel.select(5),'fixture start timeout');self.assertEqual(proc.stdout.readline().strip(),f'Sentinel http://127.0.0.1:{port}/')
        return f'http://127.0.0.1:{port}'

    def stop(self,proc):
        proc.terminate()
        try:proc.communicate(timeout=3)
        except subprocess.TimeoutExpired:proc.kill();proc.communicate(timeout=2)

    def test_real_receiver_fixture_consumes_opt_in_module_without_legacy_changes(self):
        base=self.receiver()
        with urllib.request.urlopen(base+'/api/v3/desktop-evidence') as r:value=json.load(r)
        self.assertEqual(value['state'],'observed');self.assertEqual(value['threads'][0]['thread_id'],PARENT)
        with urllib.request.urlopen(base+'/api/v1/status') as r:status=json.load(r)
        self.assertEqual(status['record_count'],0);self.assertNotIn('desktop',status)
        with urllib.request.urlopen(base+'/api/v2/snapshot') as r:v2=json.load(r)
        self.assertEqual(set(v2),{'schema_version','observation','native'})
        for headers in [{'Origin':'https://foreign.invalid'},{'Host':'foreign.invalid'},{'Sec-Fetch-Site':'cross-site'}]:
            with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(urllib.request.Request(base+'/api/v3/desktop-evidence',headers=headers))
            self.assertEqual(err.exception.code,403)
        self.data=envelope(observation(None));self.write()
        with urllib.request.urlopen(base+'/api/v3/desktop-evidence') as r:unknown=json.load(r)
        self.assertEqual(unknown['state'],'unknown');self.assertIsNone(unknown['threads'][0]['collector_age_ns'])
        self.data['project_id']='foreign';self.write()
        with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(base+'/api/v3/desktop-evidence')
        self.assertEqual(err.exception.code,503)
        failure=json.load(err.exception);self.assertEqual(failure['threads'],[])

    def test_disabled_seam_is_not_exposed(self):
        base=self.receiver(False)
        with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(base+'/api/v3/desktop-evidence')
        self.assertEqual(err.exception.code,404)


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--serve-fixture':fixture_server()
    else:unittest.main()
