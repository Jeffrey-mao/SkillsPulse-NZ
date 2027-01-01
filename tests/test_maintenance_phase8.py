import hashlib,json,os,shutil,tempfile,unittest,urllib.request,urllib.error,threading
from pathlib import Path
from skillspulse.leases import FileLease,db_lease_path,LeaseBusy
from skillspulse.maintenance import Maintenance,make_server
ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/skillspulse.sqlite3'
RAW=ROOT/'data/raw'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
class MaintenanceTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.home=Path(self.temp.name)
  self.db=self.home/'snapshot.sqlite3';shutil.copy2(DB,self.db)
  self.old=os.environ.get('SKILLSPULSE_STATE_DIR');os.environ['SKILLSPULSE_STATE_DIR']=str(self.home/'state')
  self.original=sha(self.db);self.m=Maintenance(self.db,RAW)
 def tearDown(self):
  if self.old is None:os.environ.pop('SKILLSPULSE_STATE_DIR',None)
  else:os.environ['SKILLSPULSE_STATE_DIR']=self.old
  self.temp.cleanup()
 def test_busy_target_no_stage_or_mutation(self):
  with FileLease(db_lease_path(self.db)):
   self.assertTrue(self.m.status()['target_busy'])
   with self.assertRaises(LeaseBusy):self.m.stage()
  self.assertEqual(self.original,sha(self.db));self.assertEqual(self.m.status()['candidates'],[])
 def test_real_stage_receipt_confirmation_activation_and_rollback(self):
  candidate=self.m.stage()['id'];self.assertEqual(self.original,sha(self.db))
  review=self.m.review(candidate,'activate');digest=review['receipt']['review_sha256'];self.assertTrue(review['receipt']['review']['allowed'])
  for bad in ('wrong',''):
   with self.assertRaises(ValueError): self.m.apply(candidate,'activate',digest,bad)
  self.assertEqual(self.original,sha(self.db))
  self.m.cancel(candidate,'activate',digest)
  with self.assertRaises(ValueError):self.m.apply(candidate,'activate',digest,'ACTIVATE')
  review=self.m.review(candidate,'activate');digest=review['receipt']['review_sha256']
  with FileLease(db_lease_path(self.db)):
   with self.assertRaises(LeaseBusy):self.m.apply(candidate,'activate',digest,'ACTIVATE')
  result=self.m.apply(candidate,'activate',digest,'ACTIVATE');self.assertEqual(result['preserved_current_sha256'],self.original)
  backup=result['backup_id'];self.assertEqual(self.original,sha(self.m._file(backup,'backup')))
  with self.assertRaises(ValueError):self.m.apply(candidate,'activate',digest,'ACTIVATE')
  rollback=self.m.review(backup,'rollback');r=self.m.apply(backup,'rollback',rollback['receipt']['review_sha256'],'ROLLBACK')
  self.assertEqual(self.original,sha(self.db));self.assertEqual(self.original,sha(self.m._file(backup,'backup')));self.assertEqual(result['active_sha256'],r['preserved_current_sha256'])
 def test_path_and_receipt_bypass(self):
  for bad in ('../snapshot.sqlite3','C:/other','f'*64,'..',''):
   with self.assertRaises(ValueError):self.m.review(bad,'activate')
   with self.assertRaises(ValueError):self.m.apply(bad,'activate','f'*64,'ACTIVATE')
  self.assertEqual(self.original,sha(self.db))
 def test_http_security_real(self):
  server=make_server(self.m,'a'*64);worker=threading.Thread(target=server.serve_forever);worker.start()
  base='http://127.0.0.1:'+str(server.server_port)
  def request(path='/api/status',token='a'*64,content=None,origin=None):
   headers={'Authorization':'Bearer '+token}
   if origin is not None:headers['Origin']=origin
   if content is not None:headers['Content-Type']='application/json'
   req=urllib.request.Request(base+path,data=content,headers=headers)
   try:
    with urllib.request.urlopen(req) as r:return r.status,json.loads(r.read()) if path.startswith('/api/') else r.read()
   except urllib.error.HTTPError as e:return e.code,json.loads(e.read())
  try:
   self.assertEqual(request(token='b'*64)[0],403)
   self.assertEqual(request(origin='http://remote.invalid')[0],403)
   self.assertEqual(request('/api/stage',content=b'{}')[0],403)
   self.assertEqual(request('/api/stage',content=b'{"path":"/tmp/not-allowed"}',origin=base)[0],400)
   self.assertEqual(request('/api/apply',content=b'{"id":"../x","purpose":"activate","digest":"x","confirm":"ACTIVATE"}',origin=base)[0],400)
   self.assertEqual(request('/api/status')[0],200)
   self.assertEqual(request('/api/status?token='+'a'*64)[0],404)
   self.assertEqual(self.original,sha(self.db))
  finally:server.shutdown();worker.join();server.server_close()
if __name__=='__main__':unittest.main()
