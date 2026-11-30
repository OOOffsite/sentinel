"""Independent source revisions and real guarded HTTP; only synthetic collectors."""
import contextlib
import copy
import http.client
import json
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'tests')]
import sentinel as s
import evidence_sources as e
import test_github_build_evidence as gh
import test_desktop_evidence as de

BASE={'version':'1.1.0','project_id':'sentinel','title':'Fixture','namespace':'fixture','ttl_seconds':90,
      'bindings':{},'roster':[{'seat':'dev.lead','team':'dev','runtime':'codex'}]}
CONFIG={'schema_version':'1.0.0','project_id':'sentinel','sources':{'github':{'interval_seconds':180,'ttl_seconds':180,'config':gh.CFG}}}


def validate(name,value):
    files=list((ROOT/'contracts').glob('*.schema.json'))
    registry=Registry().with_resources((p.name,Resource.from_contents(json.loads(p.read_text()))) for p in files)
    schema=json.loads((ROOT/'contracts'/name).read_text())
    Draft202012Validator(schema,registry=registry).validate(value)


def github_payload(now,cfg=gh.CFG):
    return gh.g.collect(cfg,transport=gh.fixture(),now_ns=lambda:now)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=pathlib.Path(tempfile.gettempdir()).resolve());self.folder=pathlib.Path(self.temp.name)
        self.path=self.folder/'db';self.clock=1000*10**9
        self.legacy=s.Store(self.path,BASE)
        self.store=e.EvidenceStore(self.path,CONFIG,'sentinel',now_ns=lambda:self.clock)

    def tearDown(self):self.temp.cleanup()

    def sample(self,observed=None):
        return self.store.record('github',self.store.selections['github'],github_payload(self.clock if observed is None else observed))

    def view(self,at=None):
        result=self.store.snapshot(at);validate('evidence-v3.schema.json',result);return result

    def test_config_default_off_project_and_no_credentials(self):
        disabled=s.Store(self.folder/'off',BASE)
        with disabled.db() as c:self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='evidence_revisions'").fetchone())
        self.assertFalse(disabled.evidence.enabled)
        for cfg in ({**CONFIG,'project_id':'other'}, {**CONFIG,'token':'PRIVATE'},
                    {**CONFIG,'sources':{'github':{**CONFIG['sources']['github'],'interval_seconds':10}}}):
            with self.assertRaisesRegex(ValueError,'invalid project-bound'):e.validate_config(cfg,'sentinel')
        validate('evidence-sources-config.schema.json',CONFIG)

    def test_selection_waiting_admission_stale_and_replay_are_independent(self):
        first=self.view();self.assertEqual(first['sources']['github']['state'],'waiting')
        self.assertEqual(first['cursor'],1);self.assertEqual(self.legacy.counters()['observation_cursor'],0)
        self.sample();sample=self.view();self.assertEqual(sample['sources']['github']['state'],'current')
        self.assertEqual(sample['cursor'],2)
        self.clock+=181*10**9
        self.assertEqual(self.view()['sources']['github']['state'],'stale')
        self.assertEqual(self.view(2)['sources']['github']['state'],'current')
        self.assertIsNone(self.view(0)['sources']['github'])
        reopened=e.EvidenceStore(self.path,CONFIG,'sentinel',now_ns=lambda:self.clock)
        self.assertEqual(reopened.snapshot(2),self.view(2))
        self.assertEqual(self.legacy.counters(),{'observation_cursor':0,'native_sample_id':None})

    def test_new_selection_never_resurrects_old_sample_and_old_writer_is_rejected(self):
        self.sample();old=self.view();cfg=copy.deepcopy(CONFIG);cfg['sources']['github']['config']['run_id']='9'
        changed=e.EvidenceStore(self.path,cfg,'sentinel',now_ns=lambda:self.clock)
        now=changed.snapshot();self.assertEqual(now['sources']['github']['state'],'waiting')
        self.assertNotEqual(now['sources']['github']['binding_epoch'],old['sources']['github']['binding_epoch'])
        self.assertFalse(self.sample())
        restored=e.EvidenceStore(self.path,CONFIG,'sentinel',now_ns=lambda:self.clock)
        self.assertEqual(restored.snapshot()['sources']['github']['state'],'waiting')
        self.assertNotEqual(restored.selections['github'],self.store.selections['github'])
        self.assertEqual(restored.snapshot(2)['sources']['github']['payload'],old['sources']['github']['payload'])
        self.assertEqual(s.Store(self.path,BASE).status()['record_count'],0)

    def test_future_clock_never_ages_into_current_and_later_good_sample_recovers(self):
        self.sample();self.sample(self.clock+10**9);bad=self.view()['cursor']
        self.assertEqual(self.view()['sources']['github']['admission'],'future_clock')
        self.clock+=2*10**9
        self.assertEqual(self.view()['sources']['github']['state'],'unknown')
        self.sample();self.assertEqual(self.view()['sources']['github']['state'],'current')
        self.assertEqual(self.view(bad)['sources']['github']['state'],'unknown')

    def test_observed_and_receipt_clock_regression_remain_unknown(self):
        self.sample();self.clock+=10**9;self.sample(self.clock-2*10**9)
        self.assertEqual(self.view()['sources']['github']['admission'],'clock_regression')
        self.sample();self.clock-=2*10**9;self.sample()
        self.assertEqual(self.view()['sources']['github']['admission'],'clock_regression')
        self.clock+=4*10**9;self.sample();self.assertEqual(self.view()['sources']['github']['state'],'current')
        self.clock-=10**9
        self.assertEqual(self.view()['sources']['github']['state'],'unknown')

    def test_disabled_selection_is_replayable_without_legacy_reconfiguration(self):
        self.sample();cfg={**CONFIG,'sources':{}}
        off=e.EvidenceStore(self.path,cfg,'sentinel',now_ns=lambda:self.clock)
        self.assertFalse(off.enabled);self.assertIsNone(off.snapshot()['sources']['github'])
        self.assertIsNotNone(off.snapshot(2)['sources']['github'])

    def test_source_error_clears_current_and_exception_text_is_never_retained(self):
        self.sample()
        def broken():raise OSError('PRIVATE-PATH-SECRET')
        coordinator=e.Coordinator(self.store,collectors={'github':broken})
        coordinator.once('github');view=self.view()['sources']['github']
        self.assertEqual((view['state'],view['error'],view['payload']),('unknown','source_unavailable',None))
        with self.store.db() as c:self.assertNotIn('PRIVATE',str(c.execute('SELECT * FROM evidence_revisions').fetchall()))
        coordinator=e.Coordinator(self.store,collectors={'github':lambda:github_payload(self.clock)})
        coordinator.once('github');self.assertEqual(self.view()['sources']['github']['state'],'current')

    def test_coordinator_is_off_thread_serial_and_has_no_transaction_during_collection(self):
        started=threading.Event();release=threading.Event();thread_ids=[]
        def collect():
            thread_ids.append(threading.get_ident());started.set()
            with self.store.db() as c:c.execute('BEGIN IMMEDIATE')
            release.wait(3);return github_payload(self.clock)
        coordinator=e.Coordinator(self.store,collectors={'github':collect})
        coordinator.start();self.assertTrue(started.wait(2))
        self.assertEqual(self.view()['sources']['github']['state'],'waiting')
        self.assertNotEqual(thread_ids[0],threading.get_ident());release.set()
        for _ in range(100):
            if self.view()['sources']['github']['state']=='current':break
            time.sleep(.01)
        coordinator.close();self.assertFalse(coordinator.thread.is_alive())
        self.assertEqual(len(thread_ids),1)

    def test_desktop_capture_age_does_not_refresh_with_receipt(self):
        cfg={'schema_version':'1.0.0','project_id':de.CFG['project_id'],'sources':{'desktop':{'interval_seconds':5,'ttl_seconds':90,
             'config':{'project_id':de.CFG['project_id'],'host_id':'local','epoch_id':'fixture-epoch','policy_sha256':'a'*64,
                       'thread_ids':[de.PARENT,de.SUCCESSOR],'snapshot_path':str(self.folder/'desktop.json')}}}}
        path=self.folder/'desktop-db';s.Store(path,de.CFG)
        self.clock=101*10**9;store=e.EvidenceStore(path,cfg,de.CFG['project_id'],now_ns=lambda:self.clock)
        source=self.folder/'desktop.json';source.write_text(json.dumps(de.envelope()))
        reader=de.d.DesktopEvidence(source,de.BINDING,de.CFG['project_id'])
        store.record('desktop',store.selections['desktop'],reader.snapshot(self.clock))
        self.clock=191*10**9
        # Wrapper is exactly at receipt TTL while the native capture is already stale.
        view=store.snapshot()['sources']['desktop'];validate('desktop-evidence.schema.json',view['payload'])
        self.assertEqual(view['state'],'current');self.assertEqual(view['payload']['state'],'stale')
        self.assertEqual(e.domain_summary('desktop',view)['state'],'stale')
        self.assertEqual(store.snapshot(2)['sources']['desktop']['payload']['state'],'observed')
        source.write_text(json.dumps(de.envelope(de.observation(str(self.clock+10**9)))))
        store.record('desktop',store.selections['desktop'],reader.snapshot(self.clock))
        self.clock+=2*10**9;view=store.snapshot()['sources']['desktop']
        self.assertEqual(view['admission'],'future_clock');self.assertEqual(view['payload']['state'],'unknown')
        # Rereading the same future capture after catch-up cannot promote it.
        reopened=e.EvidenceStore(path,cfg,de.CFG['project_id'],now_ns=lambda:self.clock)
        reopened.record('desktop',reopened.selections['desktop'],reader.snapshot(self.clock))
        self.assertEqual(reopened.snapshot()['sources']['desktop']['admission'],'future_clock')
        source.write_text(json.dumps(de.envelope(de.observation(str(self.clock)))))
        reopened.record('desktop',reopened.selections['desktop'],reader.snapshot(self.clock))
        self.assertEqual(reopened.snapshot()['sources']['desktop']['state'],'current')

    def test_malformed_trusted_projection_is_replaced_with_safe_error(self):
        for mutate in (lambda p:p['coverage'].update(pages=True),lambda p:p['jobs'][0].update(secret='PRIVATE'),
                       lambda p:p.update(outcome='success',state='unavailable'),lambda p:p['jobs'][0].update(conclusion='invented')):
            payload=github_payload(self.clock);mutate(payload)
            coordinator=e.Coordinator(self.store,collectors={'github':lambda:payload})
            coordinator.once('github');value=self.view()['sources']['github']
            self.assertEqual((value['state'],value['error'],value['payload']),('unknown','source_invalid',None))
            self.assertNotIn('PRIVATE',json.dumps(self.view()))

    def test_coverage_is_guarded_summary_only_and_no_source_fetch(self):
        live=s.Store(self.path,BASE,CONFIG);self.sample()
        with patch.object(gh.g,'collect',side_effect=AssertionError('network on read')):
            value=live.coverage('fixture-epoch','0.7.0a0')
        validate('coverage-v3.schema.json',value)
        self.assertEqual(value['observation_cursor'],0);self.assertEqual(value['evidence_revision'],2)
        for secret in ('commit_sha','thread_id','snapshot_path','payload','required_jobs'):
            self.assertNotIn(secret,json.dumps(value))


@contextlib.contextmanager
def receiver(folder,enabled):
    cfg=folder/'cfg.json';cfg.write_text(json.dumps(BASE))
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    script=folder/'receiver.py'
    script.write_text("import sys,json\nfrom pathlib import Path\nsys.path[:0]="+repr([str(ROOT/'tools'),str(ROOT/'tests')])+"\nimport sentinel as s,evidence_sources as e,test_evidence_sources as t\nstore=s.Store(Path(sys.argv[1]),t.BASE,t.CONFIG if sys.argv[3]=='yes' else None)\nclass Idle:\n def start(self):pass\n def close(self):pass\ns.server(store,int(sys.argv[2]),evidence_coordinator=Idle())\n")
    process=subprocess.Popen([sys.executable,'-B',str(script),str(folder/'journal'),str(port),'yes' if enabled else 'no'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        assert b'Sentinel' in process.stdout.readline();process.stdout.readline()
        yield port,folder/'journal'
    finally:process.terminate();process.communicate(timeout=5)


def request(port,path,headers=None,method='GET'):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
    try:
        conn.request(method,path,headers=headers or {});response=conn.getresponse();return response.status,json.loads(response.read())
    finally:conn.close()


class Wire(unittest.TestCase):
    def test_disabled_routes_coverage_guards_and_no_post_source(self):
        with tempfile.TemporaryDirectory() as tmp,receiver(pathlib.Path(tmp),False) as (port,_):
            self.assertEqual(request(port,'/api/v3/evidence')[0],404)
            self.assertEqual(request(port,'/api/v3/events')[0],404)
            status,value=request(port,'/api/v3/coverage');self.assertEqual(status,200);validate('coverage-v3.schema.json',value)
            self.assertTrue(all(d['state']=='disabled' for d in value['domains']))
            self.assertEqual(request(port,'/api/v3/coverage',{'Origin':'https://foreign.invalid'})[0],403)
            self.assertEqual(request(port,'/api/v3/coverage?at=1')[0],400)
            self.assertEqual(request(port,'/api/v3/evidence',method='POST')[0],404)

    def test_source_only_events_strict_v2_and_shared_stream_capacity(self):
        with tempfile.TemporaryDirectory() as tmp,receiver(pathlib.Path(tmp),True) as (port,path):
            streams=[]
            try:
                self.assertEqual(request(port,'/api/v3/events?at=1')[0],400)
                for version in (3,2,2,3):
                    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=5);conn.request('GET',f'/api/v{version}/events')
                    response=conn.getresponse();self.assertEqual(response.status,200);streams.append((conn,response))
                    event=self.event(response);validate('stream-event-v3.schema.json' if version==3 else 'stream-event.schema.json',event)
                self.assertEqual(request(port,'/api/v3/events')[0],503)
                store=e.EvidenceStore(path,CONFIG,'sentinel');store.record('github',store.selections['github'],github_payload(time.time_ns()))
                event=self.event(streams[0][1]);self.assertEqual(event['evidence_revision'],2)
                self.assertEqual((event['observation_cursor'],event['native_sample_id']),(0,None))
                status,value=request(port,'/api/v3/evidence');self.assertEqual(status,200);validate('evidence-v3.schema.json',value)
                self.assertEqual(value['sources']['github']['state'],'current')
                for query in ('?at=999','?at=-1','?at=','?at=1&at=2','?other=1'):
                    self.assertEqual(request(port,'/api/v3/evidence'+query)[0],400)
                self.assertEqual(request(port,'/api/v3/evidence?at=1')[1]['sources']['github']['state'],'waiting')
                self.assertEqual(request(port,'/api/v3/evidence',{'Sec-Fetch-Site':'cross-site'})[0],403)
            finally:
                for conn,response in streams:response.close();conn.close()

    @staticmethod
    def event(response):
        while True:
            line=response.readline()
            if not line:raise AssertionError('stream closed')
            if line.startswith(b'data: ') and line.strip()!=b'data: {}':return json.loads(line[6:])


if __name__=='__main__':unittest.main()
