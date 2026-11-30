import argparse,json,pathlib,socket,subprocess,sys,tempfile,unittest,urllib.request,urllib.error
from contextlib import contextmanager
from html.parser import HTMLParser
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
import sentinel as s
CFG={'version':'1.1.0','project_id':'different-project','title':'Overlay fixture','roster':[{'seat':'foundation.lead','team':'foundation','runtime':'stub'}],'namespace':'overlay-fixture','ttl_seconds':90,'bindings':{}}
class Scripts(HTMLParser):
 def __init__(self):super().__init__();self.markers=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='script' and 'data-sentinel-unh' in a:self.markers.append(a)
class Tests(unittest.TestCase):
 @contextmanager
 def running(self,enabled,public_origin=None):
  with tempfile.TemporaryDirectory() as folder:
   root=pathlib.Path(folder);conf=root/'config.json';conf.write_text(json.dumps(CFG));db=root/'journal.sqlite';store=s.Store(db,CFG);before=store.history(0,100)
   sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
   args=[sys.executable,str(s.ROOT/'tools/sentinel.py'),'serve','--config',str(conf),'--db',str(db),'--port',str(port)]+(['--unh-overlay'] if enabled else [])+(['--public-origin',public_origin] if public_origin else [])
   proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   try:
    self.assertIn(b'Sentinel',proc.stdout.readline());yield f'http://127.0.0.1:{port}'
   finally:proc.terminate();proc.communicate(timeout=5)
   self.assertEqual(before,s.Store(db,CFG).history(0,100));self.assertEqual(json.loads(conf.read_text()),CFG)
 def get(self,base,path):
  with urllib.request.urlopen(base+path,timeout=5) as response:return response.read(),response.headers
 def test_default_standalone_page_and_csp_stay_local(self):
  with self.running(False) as base:
   body,headers=self.get(base,'/');self.assertEqual(body,(s.ROOT/'web/live.html').read_bytes());self.assertNotIn(b'data-sentinel-unh',body);self.assertNotIn('4788',headers['Content-Security-Policy'])
 def test_opt_in_actual_project_scope_only_on_live_entry(self):
  with self.running(True) as base:
   body,headers=self.get(base,'/');parser=Scripts();parser.feed(body.decode());self.assertEqual(len(parser.markers),1);self.assertEqual(parser.markers[0]['data-project'],CFG['project_id']);self.assertEqual(parser.markers[0]['src'],'./assets/unh-overlay.js')
   csp=headers['Content-Security-Policy'];self.assertIn("script-src 'self' http://127.0.0.1:4788/overlay.js;",csp);self.assertIn('frame-src http://127.0.0.1:4788',csp);self.assertIn("connect-src 'self';",csp);self.assertIn("frame-ancestors 'none'",csp);self.assertEqual(headers['X-Frame-Options'],'DENY')
   for route in ['/simulation.html','/assets/unh-overlay.js','/api/v1/status']:
    body,headers=self.get(base,route);self.assertNotIn('4788',headers['Content-Security-Policy'])
    if route=='/simulation.html':self.assertNotIn(b'data-sentinel-unh',body)
   body,headers=self.get(base,'/assets/unh-overlay.js');self.assertEqual(body,(s.ROOT/'web/assets/unh-overlay.js').read_bytes());self.assertEqual(headers.get_content_type(),'text/javascript')
 def test_opt_in_preserves_host_origin_and_exporter_boundaries(self):
  with self.running(True) as base:
   for headers in [{'Origin':'http://127.0.0.1:4788'},{'Host':'other.example'},{'Sec-Fetch-Site':'same-site'}]:
    with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(urllib.request.Request(base+'/',headers=headers))
    self.assertEqual(cm.exception.code,403)
   with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(urllib.request.Request(base+'/v1/logs',data=b'{}',headers={'Content-Type':'application/json','Origin':'http://127.0.0.1:4788'}))
   self.assertEqual(cm.exception.code,403)
 def test_explicit_public_origin_supports_loopback_port_remap_only(self):
  origin='http://127.0.0.1:17722'
  with self.running(True,origin) as base:
   with urllib.request.urlopen(urllib.request.Request(base+'/api/v1/status',headers={'Host':'127.0.0.1:17722','Origin':origin})) as r:self.assertEqual(json.load(r)['project_id'],CFG['project_id'])
   for headers in [{'Host':'127.0.0.1:17723'},{'Host':'other.example','X-Forwarded-Host':'127.0.0.1:17722'},{'Host':'127.0.0.1:17722','Origin':'http://other.example'},{'Host':'127.0.0.1:17722','Origin':origin,'Sec-Fetch-Site':'same-site'}]:
    with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(urllib.request.Request(base+'/',headers=headers))
    self.assertEqual(cm.exception.code,403)
   with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(urllib.request.Request(base+'/v1/logs',data=b'{}',headers={'Host':'127.0.0.1:17722','Origin':origin,'Content-Type':'application/json'}))
   self.assertEqual(cm.exception.code,403)
 def test_public_origin_rejects_remote_ambiguous_and_credential_urls(self):
  for value in ['http://0.0.0.0:8772','http://example.com:8772','https://127.0.0.1:8772','http://127.0.0.1:0','http://127.0.0.1:65536','http://127.0.0.1:8772/path','http://127.0.0.1:8772?x','http://127.0.0.1:8772#x','http://user@127.0.0.1:8772',' http://127.0.0.1:8772','http://127.0.0.1:8772\n','http://127.1:8772']:
   with self.subTest(value=value),self.assertRaises(argparse.ArgumentTypeError):s.local_public_origin(value)
  self.assertEqual(s.local_public_origin('http://127.0.0.1:8772/'),'http://127.0.0.1:8772')
  self.assertEqual(s.local_public_origin('http://localhost:8772'),'http://localhost:8772')
  self.assertEqual(s.local_public_origin('http://[::1]:80'),'http://[::1]')
if __name__=='__main__':unittest.main(verbosity=2)
