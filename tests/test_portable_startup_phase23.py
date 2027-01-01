"""Clean local desktop subprocess and portable failure/recovery; no real user state."""
import contextlib,hashlib,json,os,re,shutil,socket,subprocess,sys,tempfile,threading,time,unittest,urllib.request,urllib.error
from pathlib import Path
from skillspulse.db import initialize
from skillspulse.startup import MAIN_ASSETS,MAINTENANCE_ASSETS
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
class PortableStartupTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(prefix='portable clean 测试 ');self.p=Path(self.t.name);self.state=self.p/'private state';self.env=os.environ|{'SKILLSPULSE_STATE_DIR':str(self.state),'PYTHONPATH':str(ROOT),'PYTHONDONTWRITEBYTECODE':'1'};self.original=sha(DB);self.children=[]
 def tearDown(self):
  for proc in self.children:
   if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
   proc.communicate()
  self.assertEqual(sha(DB),self.original)
  self.t.cleanup()
 def cmd(self,op,db=DB,*extra):return [sys.executable,'-B','-m','skillspulse.desktop',op,'--no-browser','--db',str(db),*extra]
 def runop(self,op,db=DB,*extra,env=None,cwd=ROOT):return subprocess.run(self.cmd(op,db,*extra),cwd=cwd,env=env or self.env,capture_output=True,text=True,timeout=45)
 def fail_start(self,db,code,env=None,cwd=ROOT):
  r=self.runop('start',db,'--port','0',env=env,cwd=cwd);self.assertEqual(r.returncode,1,r.stdout+r.stderr);self.assertIn('['+code+']',r.stdout);self.assertEqual(r.stderr,'');self.assertNotIn(str(self.p),r.stdout);return r
 def logs(self,state=None):
  return [json.loads(x) for f in (state or self.state).glob('desktop-*/desktop.log') for x in f.read_text().splitlines()]
 def state_ready(self,state=None):return list((state or self.state).glob('desktop-*/state.json'))
 def start(self,db=DB,*extra,env=None,cwd=ROOT):
  proc=subprocess.Popen(self.cmd('start',db,*extra),cwd=cwd,env=env or self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True);self.children.append(proc)
  return proc
 def wait_ready(self,proc,db=DB,env=None,cwd=ROOT):
  deadline=time.monotonic()+15
  while time.monotonic()<deadline:
   r=self.runop('status',db,env=env,cwd=cwd)
   self.assertEqual(r.returncode,0,r.stdout+r.stderr);data=json.loads(r.stdout)
   if data.get('running'):return data
   if proc.poll() is not None:self.failTest(proc.communicate())
   time.sleep(.1)
  self.failTest('desktop failed to start')
 def failTest(self,msg):raise AssertionError(msg)
 def stop(self,proc,db=DB,env=None,cwd=ROOT):
  result=self.runop('stop',db,env=env,cwd=cwd);self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertTrue(json.loads(result.stdout)['stopped']);self.assertEqual(proc.wait(timeout=10),0)
 def test_missing_corrupt_empty_and_schema_only_db_fail_closed(self):
  missing=self.p/'missing.sqlite3';corrupt=self.p/'corrupt.sqlite3';empty=self.p/'empty.sqlite3';schema=self.p/'schema.sqlite3'
  corrupt.write_bytes(b'not sqlite data');empty.touch();initialize(schema)
  for f,code in ((missing,'data_missing'),(corrupt,'data_invalid'),(empty,'data_invalid'),(schema,'data_invalid')):
   with self.subTest(file=f.name):
    prior=sha(f) if f.exists() else None;self.fail_start(f,code);self.assertEqual(sha(f) if f.exists() else None,prior);self.assertFalse(self.state_ready())
  failures=[x for x in self.logs() if x['event']=='operation_failed'];self.assertEqual(len(failures),4);self.assertEqual({x['failure_code'] for x in failures},{'data_missing','data_invalid'});self.assertTrue(all('path' not in r and 'query' not in r and 'token' not in r for r in failures))
 def test_state_file_and_unwritable_state_fail_without_path_or_mutation(self):
  file=self.p/'state filename';file.write_bytes(b'preserve unrelated file');self.fail_start(DB,'state_unavailable',self.env|{'SKILLSPULSE_STATE_DIR':str(file)});self.assertEqual(file.read_bytes(),b'preserve unrelated file')
  ascii_result=self.fail_start(self.p/'absent-ascii.sqlite3','data_missing',self.env|{'PYTHONIOENCODING':'ascii'});self.assertIn('Main statistical database missing',ascii_result.stdout)
  if os.name!='nt' and os.geteuid()!=0:
   folder=self.p/'read only state';folder.mkdir(mode=0o500)
   try:self.fail_start(DB,'state_unavailable',self.env|{'SKILLSPULSE_STATE_DIR':str(folder)});self.assertEqual(list(folder.iterdir()),[])
   finally:folder.chmod(0o700)
 def copy_app(self,name):
  copy=self.p/name;shutil.copytree(ROOT/'skillspulse',copy/'skillspulse',ignore=shutil.ignore_patterns('__pycache__'));shutil.copytree(ROOT/'static',copy/'static');(copy/'data').mkdir();shutil.copy2(DB,copy/'data/skillspulse.sqlite3');return copy,self.env|{'PYTHONPATH':str(copy)}
 def test_missing_ui_asset_preflight_and_asset_lost_after_start(self):
  app,env=self.copy_app('缺失界面 app');db=app/'data/skillspulse.sqlite3';asset=app/'static/app.js';original=asset.read_bytes();asset.unlink();self.fail_start(db,'ui_incomplete',env,cwd=app);self.assertFalse(self.state_ready());self.assertEqual(sha(db),self.original)
  asset.write_bytes(original);proc=self.start(db,'--port','0',env=env,cwd=app)
  try:
   data=self.wait_ready(proc,db,env,app);self.assertEqual(urllib.request.urlopen(data['url']+'/app.js',timeout=5).status,200);asset.unlink()
   with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(data['url']+'/app.js',timeout=5)
   self.assertEqual(cm.exception.code,503);self.assertIn('application asset unavailable',cm.exception.read().decode());self.assertTrue(json.loads(self.runop('status',db,env=env,cwd=app).stdout)['running'])
   # Even if the main DB goes missing while running, the authenticated stop controls survive.
   db.rename(db.with_suffix('.preserved'));self.stop(proc,db,env,app);self.assertTrue(db.with_suffix('.preserved').is_file())
  finally:
   if proc.poll() is None:self.stop(proc,db,env,app)
 def test_duplicate_browser_open_completes_before_short_lived_process_exits(self):
  db=self.p/'duplicate.sqlite3';shutil.copy2(DB,db);proc=self.start(db,'--port','0')
  try:
   data=self.wait_ready(proc,db);marker=self.p/'marker';code="import sys,time,pathlib\nfrom skillspulse import desktop\ndef mock(url,new=1):\n time.sleep(.15);pathlib.Path(sys.argv[1]).write_text(url);return True\ndesktop.webbrowser.open=mock\nraise SystemExit(desktop.main(['start','--db',sys.argv[2]]))"
   result=subprocess.run([sys.executable,'-B','-c',code,str(marker),str(db)],cwd=ROOT,env=self.env,capture_output=True,text=True,timeout=10);self.assertEqual(result.returncode,0,result.stdout+result.stderr);self.assertEqual(marker.read_text(),data['url'])
   self.assertEqual(json.loads(self.runop('status',db).stdout)['url'],data['url'])
  finally:self.stop(proc,db)
 def test_maintenance_browser_failure_closes_owned_console_no_token(self):
  db=self.p/'maintenance.sqlite3';shutil.copy2(DB,db);raw=ROOT/'data/raw';original=sha(db)
  code="from skillspulse import maintenance\nimport sys\nmaintenance.webbrowser.open=lambda url:False\nraise SystemExit(maintenance.main(['--db',sys.argv[1],'--raw',sys.argv[2]]))"
  r=subprocess.run([sys.executable,'-B','-c',code,str(db),str(raw)],cwd=ROOT,env=self.env,capture_output=True,text=True,timeout=10);self.assertEqual(r.returncode,1,r.stdout+r.stderr);self.assertIn('[browser_unavailable]',r.stdout);self.assertNotIn('http://',r.stdout);self.assertNotIn(str(self.p),r.stdout);self.assertEqual(r.stderr,'');self.assertEqual(sha(db),original)
  self.assertFalse(list(self.state.glob('maintenance-session-*/state.json')))
  # A second explicit launch also reaches browser failure, proving no abandoned lease.
  again=subprocess.run([sys.executable,'-B','-c',code,str(db),str(raw)],cwd=ROOT,env=self.env,capture_output=True,text=True,timeout=10);self.assertEqual(again.returncode,1);self.assertIn('[browser_unavailable]',again.stdout)
 def test_clean_readonly_install_and_second_copy_shared_preferences(self):
  app1,e1=self.copy_app('应用一 readonly app');app2,e2=self.copy_app('应用二 portable app');d1=app1/'data/skillspulse.sqlite3';d2=app2/'data/skillspulse.sqlite3'
  before={f:sha(f) for app in (app1,app2) for f in app.rglob('*') if f.is_file()}
  if os.name!='nt':
   for f in app1.rglob('*'):f.chmod(0o500 if f.is_dir() else 0o400)
   app1.chmod(0o500)
  try:
   with socket.socket() as dummy:
    dummy.bind(('127.0.0.1',0));dummy.listen();port=dummy.getsockname()[1]
    p1=self.start(d1,'--port',str(port),'--ai',env=e1,cwd=app1);a=self.wait_ready(p1,d1,e1,app1);self.assertFalse(a['model']);self.assertNotEqual(a['url'],f'http://127.0.0.1:{port}')
    p2=self.start(d2,'--port',str(port),env=e2,cwd=app2);b=self.wait_ready(p2,d2,e2,app2);self.assertNotEqual(a['url'],b['url'])
    def get(url,route):
     with urllib.request.urlopen(url+route,timeout=5) as r:return json.load(r)
    for data in (a,b):
     self.assertEqual([i['value'] for i in get(data['url'],'/api/overview')],[5.7,66.4,44.86,2270691])
    prefs=get(a['url'],'/api/preferences');other=get(b['url'],'/api/preferences');self.assertFalse(prefs['persisted']);self.assertEqual(prefs['revision'],0)
    def update(url,token,revision):
     req=urllib.request.Request(url+'/api/preferences',data=json.dumps({'revision':revision,'language':'zh','guide_hidden':True}).encode(),headers={'Content-Type':'application/json','X-SkillsPulse-Preferences':token,'Origin':url})
     with urllib.request.urlopen(req,timeout=5) as r:return json.load(r)
    self.assertEqual(update(a['url'],prefs['csrf'],0)['revision'],1)
    with self.assertRaises(urllib.error.HTTPError) as cm:update(b['url'],other['csrf'],0)
    self.assertEqual(cm.exception.code,409);self.assertEqual(get(b['url'],'/api/preferences')['language'],'zh')
    self.stop(p2,d2,e2,app2);self.assertTrue(json.loads(self.runop('status',d1,env=e1,cwd=app1).stdout)['running']);self.stop(p1,d1,e1,app1)
    with socket.create_connection(('127.0.0.1',port),timeout=2):conn,_=dummy.accept();conn.close()
    # Existing setup stays read-only; nothing was written to either installation.
    self.assertEqual({f:sha(f) for app in (app1,app2) for f in app.rglob('*') if f.is_file()},before)
    self.assertTrue(any(x['event']=='port_fallback' for x in self.logs()));self.assertTrue(any(x['event']=='model_fallback' for x in self.logs()))
  finally:
   if os.name!='nt':
    app1.chmod(0o700)
    for f in app1.rglob('*'):f.chmod(0o700 if f.is_dir() else 0o600)
 def test_corrupt_optional_weights_do_not_start_operator_runtime(self):
  db=self.p/'optional.sqlite3';shutil.copy2(DB,db)
  runtime=self.p/'unused runtime';runtime.write_text('#!/bin/sh\necho should-not-run > sentinel-runtime-ran\n');runtime.chmod(0o700)
  wrong=self.p/'wrong weights.gguf';wrong.write_bytes(b'wrong weights');original=(sha(runtime),sha(wrong),sha(db))
  proc=self.start(db,'--port','0','--ai','--runtime',str(runtime),'--weights',str(wrong))
  try:
   state=self.wait_ready(proc,db);self.assertFalse(state['model']);self.assertEqual(json.load(urllib.request.urlopen(state['url']+'/api/overview'))[0]['value'],5.7)
   self.assertTrue(any(x['event']=='model_fallback' for x in self.logs()))
   self.assertFalse((ROOT/'sentinel-runtime-ran').exists());self.assertEqual((sha(runtime),sha(wrong),sha(db)),original)
  finally:self.stop(proc,db)
 def test_native_preflight_catalogue_matches_expected_module_and_runtime_names(self):
  launcher=(ROOT/'tools/windows/Launcher.cs').read_text();entries=re.findall(r'\{"([^"]+)","([a-f0-9]{64})"\}',launcher);self.assertEqual(len(entries),37);self.assertEqual(len(dict(entries)),37)
  self.assertTrue({'pythonw.exe','python.exe','python314.dll','python314.zip','python314._pth','_sqlite3.pyd','sqlite3.dll','vcruntime140.dll','libssl-3.dll'}<=set(dict(entries)))
  expected=hashlib.sha256(b'python314.zip\r\n.\r\n..\\app\r\n# import site deliberately disabled\r\n').hexdigest();self.assertEqual(dict(entries)['python314._pth'],expected)
  section=launcher.split('string[] AppChecks = new string[] {',1)[1].split('};',1)[0];self.assertEqual(sorted(re.findall(r'"([^"]+\.py)"',section)),sorted(p.name for p in (ROOT/'skillspulse').glob('*.py')))
  self.assertTrue(all((ROOT/'static'/x).is_file() for x in MAIN_ASSETS+MAINTENANCE_ASSETS))
if __name__=='__main__':unittest.main()
