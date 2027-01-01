"""Actual local HTTP freshness/diagnostic acceptance; due publisher responses are explicit fixtures."""
import datetime as dt,json,tempfile,threading,time,unittest,urllib.request,urllib.error
from pathlib import Path
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class FreshnessHTTP(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name);self.path=self.folder/'source-check-v1.json';self.calls=[]
 def tearDown(self):
  if hasattr(self,'server'):self.stop()
  self.tmp.cleanup()
 def start(self,date,reader):
  self.server=create_server(DB,port=0,workspace_path=self.folder/'board.json',freshness_path=self.path,freshness_clock=lambda:date,freshness_reader=reader);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base=f'http://127.0.0.1:{self.server.server_address[1]}';self.state=self.get('/api/freshness');self.token=self.state['csrf'];return self.state
 def stop(self):self.server.shutdown();self.server.server_close();self.thread.join();del self.server
 def get(self,path,code=200):
  try:
   with urllib.request.urlopen(self.base+path,timeout=10) as r:self.assertEqual(r.status,code);return json.load(r)
  except urllib.error.HTTPError as e:self.assertEqual(e.code,code);return json.load(e)
 def post(self,token=True,origin=None,code=200):
  h={'Content-Type':'application/json'}
  if token:h['X-SkillsPulse-Freshness']=self.token
  if origin:h['Origin']=origin
  req=urllib.request.Request(self.base+'/api/freshness/check',data=b'{"action":"check"}',headers=h,method='POST')
  try:
   with urllib.request.urlopen(req,timeout=10) as r:self.assertEqual(r.status,code);return json.load(r)
  except urllib.error.HTTPError as e:self.assertEqual(e.code,code);return json.load(e)
 def forbidden_reader(self,url):self.calls.append(url);raise AssertionError('no network expected')
 def wait(self):
  for _ in range(50):
   s=self.get('/api/freshness')
   if s['check_state']!='checking':return s
   time.sleep(.05)
  self.fail('metadata check did not finish')
 def test_actual_not_due_readonly_check_persistence_and_diagnostics(self):
  s=self.start(dt.date(2027,1,1),self.forbidden_reader);self.assertEqual(s['check_state'],'not_checked');self.assertEqual(s['latest_included_period'],'2026-Q3');self.assertFalse(self.path.exists());self.assertEqual(len(s['releases']),7);self.assertTrue(any(r['period_to']=='2025-Q4' for r in s['releases']));self.post(token=False,code=403);self.post(origin='https://other.invalid',code=403);self.assertFalse(self.path.exists());s=self.post();self.assertEqual(s['check_state'],'checked');self.assertEqual(self.calls,[]);self.assertTrue(all(x['discovery']=='not_due' for x in s['last_check']['results']));self.assertTrue(self.path.exists());self.get('/api/question?q=NZ+unemployment+rate');report=self.get('/api/diagnostics-export');raw=json.dumps(report);self.assertNotIn(self.token,raw);self.assertNotIn('unemployment rate',raw);self.assertNotIn(str(self.folder),raw);self.assertNotIn('csrf',raw);self.assertEqual(report['freshness']['last_check']['results'],s['last_check']['results']);self.stop();s=self.start(dt.date(2027,1,1),self.forbidden_reader);self.assertEqual(s['check_state'],'checked');self.assertEqual(self.calls,[])
 def test_due_fixture_candidate_and_access_block_failure_not_publication(self):
  def reader(url):
   self.calls.append(url)
   if 'stats.govt.nz' in url:raise urllib.error.HTTPError(url,403,'blocked',None,None)
   return '<h2>Overview of key results – Year ended December 2026 quarter</h2><a href="/dmsdocument/1-jobs-online-december-2026-pdf">candidate</a><a href="https://evil.invalid/december-2026.pdf">bad</a>'
  self.start(dt.date(2027,2,4),reader);self.post(code=202);s=self.wait();self.assertEqual(s['check_state'],'checked');results={x['dataset']:x for x in s['last_check']['results']};self.assertEqual(results['mbie-report-snapshot']['discovery'],'publication_candidate');self.assertEqual(results['mbie-report-snapshot']['candidate_count'],1);self.assertEqual(results['stats-lms']['discovery'],'access_blocked');self.assertEqual(results['stats-bed']['discovery'],'not_due');self.assertEqual(len(self.calls),2);self.assertEqual(s['latest_included_period'],'2026-Q3');self.assertNotIn('evil.invalid',json.dumps(s));self.assertFalse(s['automatically_activated'])
 def test_corrupt_check_record_preserved_without_overwrite(self):
  self.path.write_bytes(b'{broken');before=self.path.read_bytes();s=self.start(dt.date(2027,1,1),self.forbidden_reader);self.assertEqual(s['check_state'],'record_invalid');self.post(code=503);self.assertEqual(self.path.read_bytes(),before);self.assertEqual(self.calls,[])
 def test_future_record_is_not_misrepresented_or_overwritten(self):
  self.start(dt.date(2027,1,1),self.forbidden_reader);self.post();record=json.loads(self.path.read_text());record['calendar_as_of_utc']='2027-01-02';self.path.write_text(json.dumps(record));before=self.path.read_bytes();s=self.get('/api/freshness');self.assertEqual(s['check_state'],'record_invalid');self.assertIsNone(s['last_check']);self.post(code=503);self.assertEqual(self.path.read_bytes(),before)
if __name__=='__main__':unittest.main()
