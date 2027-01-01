import contextlib,datetime,json,os,shutil,socket,subprocess,sys,tempfile,threading,time,unittest,urllib.request,urllib.error,http.client
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.leases import FileLease,LeaseBusy,db_lease_path
from skillspulse.desktop import port_retryable
import errno
from skillspulse.refresh import activate,schedule
from skillspulse.discovery import probe_due,inspect_page
from skillspulse.overview import overview
from skillspulse.quality import audit
from skillspulse.db import connect
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3';RAW=ROOT/'data/raw'
class DesktopFlow(unittest.TestCase):
 def test_actual_entry_port_collision_duplicate_and_owned_stop(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);db=p/'test 数据.sqlite3';shutil.copy(DB,db);env=os.environ|{'SKILLSPULSE_STATE_DIR':str(p/'state')}
   def cmd(action,*args):return [sys.executable,'-m','skillspulse.desktop',action,'--db',str(db),'--no-browser',*args]
   def status():
    o=subprocess.check_output(cmd('status'),cwd=ROOT,env=env,text=True);return json.loads(o)
   with socket.socket() as block:
    block.bind(('127.0.0.1',0));block.listen();occupied=block.getsockname()[1]
    txn=subprocess.Popen(cmd('start','--port',str(occupied)),cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
     for _ in range(50):
      if txn.poll() is not None:self.fail(txn.communicate())
      s=status()
      if s.get('running'):break
      time.sleep(.2)
     else:self.fail('desktop did not become ready')
     self.assertNotEqual(s['url'],f'http://127.0.0.1:{occupied}');self.assertFalse(s['model']);self.assertNotIn('token',s)
     data=json.load(urllib.request.urlopen(s['url']+'/api/overview',timeout=5));self.assertEqual(data[0]['value'],5.7);self.assertEqual(data[3]['value'],2270691)
     duplicate=subprocess.run(cmd('start','--port',str(occupied)),cwd=ROOT,env=env,capture_output=True,text=True,timeout=15);self.assertEqual(duplicate.returncode,0,duplicate.stderr);self.assertEqual(status()['url'],s['url'])
     req=urllib.request.Request(s['url']+'/api/desktop/shutdown',data=b'',method='POST',headers={'Authorization':'Bearer '+('x'*40)})
     with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(req)
     self.assertEqual(cm.exception.code,403);self.assertTrue(status()['running'])
     stopped=subprocess.run(cmd('stop'),cwd=ROOT,env=env,capture_output=True,text=True,timeout=40);self.assertEqual(stopped.returncode,0,stopped.stdout+stopped.stderr);self.assertTrue(json.loads(stopped.stdout)['stopped']);self.assertEqual(txn.wait(timeout=10),0);self.assertEqual(status()['state'],'stopped');self.assertEqual(block.getsockname()[1],occupied);logs=list((p/'state').glob('desktop-*/desktop.log'));self.assertEqual(len(logs),1);entries=[json.loads(line) for line in logs[0].read_text().splitlines()];self.assertIn('port_fallback',[x['event'] for x in entries]);self.assertIn('stop_confirmed',[x['event'] for x in entries]);self.assertTrue(all('token' not in x and 'query' not in x and 'url' not in x for x in entries))
    finally:
     if txn.poll() is None:txn.terminate();txn.wait(timeout=10)
     txn.communicate()
 def test_windows_exclusive_port_10013_retry_is_narrow(self):
  e=PermissionError(13,'windows exclusive socket');e.winerror=10013
  self.assertTrue(port_retryable(e,8765,'nt'));self.assertFalse(port_retryable(e,0,'nt'));self.assertFalse(port_retryable(e,8765,'posix'));e.winerror=5;self.assertFalse(port_retryable(e,8765,'nt'));self.assertTrue(port_retryable(OSError(errno.EADDRINUSE,'occupied'),8765,'posix'))
 def test_running_server_prevents_activation(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);db=p/'old.sqlite3';candidate=p/'candidate.sqlite3';backup=p/'backup.sqlite3';shutil.copy(DB,db);shutil.copy(DB,candidate);from skillspulse.review import prepare_review;receipt=prepare_review(db,candidate,RAW,'activate');s=create_server(db,port=0)
   try:
    with self.assertRaises(LeaseBusy):activate(db,candidate,RAW,backup,receipt)
    self.assertFalse(backup.exists());self.assertTrue(candidate.exists());self.assertTrue(audit(db)['ok'])
   finally:s.server_close()
 def test_bounded_server_sheds_slow_connection_and_recovers(self):
  s=create_server(DB,port=0,workers=1);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{s.server_address[1]}'
  slow=socket.create_connection(('127.0.0.1',s.server_address[1]));slow.sendall(b'GET /api/releases HTTP/1.1\r\n');time.sleep(.15)
  try:
   with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(base+'/api/releases',timeout=3)
   self.assertEqual(cm.exception.code,503)
  finally:slow.close()
  try:
   for _ in range(20):
    try:
     with urllib.request.urlopen(base+'/api/releases',timeout=3) as r:self.assertEqual(r.status,200);break
    except urllib.error.HTTPError:time.sleep(.1)
   else:self.fail('server failed to recover')
  finally:s.shutdown();s.server_close();t.join()
 def test_running_server_refuses_externally_changed_snapshot(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'snapshot.sqlite3';shutil.copy(DB,db);s=create_server(db,port=0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{s.server_address[1]}'
   try:
    data=json.load(urllib.request.urlopen(base+'/api/overview'));self.assertEqual(data[0]['value'],5.7)
    with connect(db) as c:
     with c:c.execute("UPDATE observations SET value=55.7 WHERE series_id='HLFQ.S1F3S' AND period='2026-Q3'")
    for path in ['/api/overview','/api/question?q=NZ+unemployment+rate','/api/quality','/api/health']:
     with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(base+path)
     self.assertEqual(cm.exception.code,503)
   finally:s.shutdown();s.server_close();t.join()
 def test_public_query_cache_cannot_be_poisoned_by_caller(self):
  from skillspulse.query_cache import list_releases as cached_releases,catalog as cached_catalog
  first=cached_releases(DB);first[0]['title']='tampered in memory';self.assertNotEqual(cached_releases(DB)[0]['title'],'tampered in memory');rid=first[0]['id'];c=cached_catalog(DB,rid);c[0]['dimensions']={'bad':True};self.assertNotEqual(cached_catalog(DB,rid)[0]['dimensions'],{'bad':True})
 def test_health_metrics_are_aggregate_mem_only(self):
  s=create_server(DB,port=0,workers=4);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{s.server_address[1]}'
  try:
   with urllib.request.urlopen(base+'/api/question?q=NZ+unemployment+rate',timeout=3) as response:response.read()
   # The server records completed connections after the response is sent and worker cleanup occurs.
   # Concurrent health requests may observe that completion just before the counter increments.
   deadline=time.monotonic()+2
   while True:
    with urllib.request.urlopen(base+'/api/health',timeout=3) as response:r=json.load(response)
    if r['diagnostics']['completed_connections']>=1 or time.monotonic()>=deadline:break
    time.sleep(.02)
   self.assertTrue(r['database_ready']);self.assertTrue(r['loopback_only']);self.assertEqual(r['diagnostics']['max_workers'],4);self.assertGreaterEqual(r['diagnostics']['completed_connections'],1);self.assertNotIn('unemployment',json.dumps(r));self.assertNotIn('Bearer',json.dumps(r))
  finally:s.shutdown();s.server_close();t.join()
 def test_overview_indicators_have_exact_vintage_measure_and_evidence(self):
  rows=overview(DB);self.assertEqual([(r['id'],r['value']) for r in rows],[('unemployment',5.7),('employment',66.4),('hourly',44.86),('jobs',2270691.0)])
  self.assertTrue(all(r['period']=='2026-Q3' and r['source_sha256'] and r['source_url'].startswith('https://') for r in rows));self.assertEqual(rows[2]['adjustment'],'Actual');self.assertEqual(rows[0]['adjustment'],'Seasonally adjusted')
 def test_due_discovery_does_not_import_and_checks_title_download(self):
  calls=[]
  def reader(u):calls.append(u);return '<h1>Labour market statistics: December 2026 quarter</h1><a href="/assets/december-2026-quarter.zip">Data</a><a href="https://evil.invalid/december-2026.zip">Unverified</a><a href="/assets/september-2026.zip">Prior</a>'
  not_due=probe_due(schedule(datetime.date(2027,1,1)),reader);self.assertEqual(calls,[]);self.assertTrue(all(r['discovery']=='not_due' for r in not_due));x=probe_due(schedule(datetime.date(2027,2,3)),reader);self.assertEqual(x[1]['discovery'],'publication_candidate');self.assertEqual(x[1]['candidate_links'],['https://www.stats.govt.nz/assets/december-2026-quarter.zip']);self.assertEqual(x[0]['discovery'],'heading_not_confirmed');self.assertEqual(x[2]['discovery'],'not_due')
  self.assertEqual(inspect_page('stats-lms','<h1>Labour market statistics: December 2026 quarter</h1>')['status'],'heading_found_no_download')
 def test_active_release_mapping_corruption_warns(self):
  with tempfile.TemporaryDirectory() as d:
   db=Path(d)/'corrupt.sqlite3';shutil.copy(DB,db)
   with connect(db) as c:
    with c:c.execute("UPDATE active SET release_id=(SELECT release_id FROM active WHERE dataset='stats-bed') WHERE dataset='stats-lms'")
   a=audit(db);self.assertFalse(a['ok']);self.assertGreater(a['active_mapping_errors'],0)
if __name__=='__main__':unittest.main()
