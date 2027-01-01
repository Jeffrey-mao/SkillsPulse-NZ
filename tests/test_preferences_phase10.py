"""Explicit, bounded, local preferences independent of version/loopback port."""
import hashlib,json,shutil,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from skillspulse.preferences import PreferencesStore
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
class PreferencesTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.dir=Path(self.t.name);self.path=self.dir/'preferences-v1.json';self.p=PreferencesStore(self.path)
 def tearDown(self):self.t.cleanup()
 def test_read_only_default_explicit_save_and_restart(self):
  initial=self.p.view();self.assertEqual(initial['language'],'en');self.assertFalse(initial['persisted']);self.assertFalse(self.path.exists())
  saved=self.p.mutate({'revision':0,'language':'zh','guide_hidden':True});self.assertEqual(saved['revision'],1);raw=self.path.read_bytes()
  again=PreferencesStore(self.path).view();self.assertEqual(again['language'],'zh');self.assertTrue(again['guide_hidden']);self.assertNotEqual(saved['csrf'],again['csrf']);self.assertEqual(raw,self.path.read_bytes())
  self.assertEqual(set(json.loads(raw)),{'format','version','revision','language','guide_hidden'})
 def test_stale_malformed_and_corrupt_retained(self):
  self.p.mutate({'revision':0,'language':'zh','guide_hidden':False});raw=self.path.read_bytes()
  for bad in ({'revision':0,'language':'en','guide_hidden':True},{'revision':1,'language':'foo','guide_hidden':True},{'revision':1,'language':'zh','guide_hidden':'true'},{'revision':1,'language':'en','guide_hidden':False,'question':'not allowed'}):
   with self.assertRaises(ValueError):self.p.mutate(bad)
  self.assertEqual(raw,self.path.read_bytes());self.path.write_text('damaged')
  with self.assertRaises(RuntimeError):self.p.view()
  with self.assertRaises(RuntimeError):self.p.mutate({'revision':1,'language':'en','guide_hidden':True})
  self.assertEqual(self.path.read_text(),'damaged')
 def test_real_http_csrf_and_new_server_same_path(self):
  db=self.dir/'local.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);sha=hashlib.sha256(db.read_bytes()).hexdigest()
  def start():
   s=create_server(db,port=0,workspace_path=self.dir/'boards.json',preferences_path=self.path);t=threading.Thread(target=s.serve_forever);t.start();return s,t,'http://127.0.0.1:'+str(s.server_port)
  def stop(s,t):s.shutdown();s.server_close();t.join()
  def get(base):
   with urllib.request.urlopen(base+'/api/preferences') as r:return json.load(r)
  def post(base,token,code,origin=None):
   headers={'Content-Type':'application/json','X-SkillsPulse-Preferences':token}
   if origin:headers['Origin']=origin
   try:
    with urllib.request.urlopen(urllib.request.Request(base+'/api/preferences',data=b'{"revision":0,"language":"zh","guide_hidden":true}',headers=headers)) as r:self.assertEqual(r.status,code);return json.load(r)
   except urllib.error.HTTPError as e:self.assertEqual(e.code,code)
  s,t,base=start()
  try:
   current=get(base);post(base,'wrong',403);post(base,current['csrf'],403,'https://example.invalid');self.assertFalse(self.path.exists());result=post(base,current['csrf'],200);self.assertTrue(result['persisted']);post(base,current['csrf'],409)
  finally:stop(s,t)
  s,t,base2=start()
  try:
   result=get(base2);self.assertEqual(result['language'],'zh');self.assertTrue(result['guide_hidden']);self.assertNotEqual(current['csrf'],result['csrf']);self.assertEqual(sha,hashlib.sha256(db.read_bytes()).hexdigest());self.assertFalse((self.dir/'boards.json').exists())
  finally:stop(s,t)
if __name__=='__main__':unittest.main()
