"""Selected-window standalone report shares CSV evidence identity and validation."""
import csv,io,json,shutil,tempfile,threading,unittest,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from unittest.mock import patch
from skillspulse.decision_brief import trend_window_html,trend_window_csv
from skillspulse.query_cache import list_releases,trend
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class TrendReportTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/'test.sqlite3';shutil.copy2(DB,self.db)
  self.releases=list_releases(self.db);self.lms=next(r for r in self.releases if r['dataset']=='stats-lms');self.bed=next(r for r in self.releases if r['dataset']=='stats-bed');self.mbie=next(r for r in self.releases if r['dataset']=='mbie-report-snapshot')
 def tearDown(self):self.tmp.cleanup()
 def html(self,r,series,start,end):return trend_window_html(self.db,r['id'],series,start,end).decode()
 def test_same_receipt_and_exact_range_real_unemployment(self):
  args=(self.db,self.lms['id'],'HLFQ.S1F3S','2025-Q3','2026-Q3')
  csvrows=list(csv.DictReader(io.StringIO(trend_window_csv(*args).decode('utf-8-sig'))));html=trend_window_html(*args).decode()
  self.assertEqual(len(csvrows),5)
  for row in csvrows:
   self.assertIn('<th scope="row">'+row['quarter']+'</th><td>'+row['value']+'</td>',html)
   for field in ('window_sha256','release_id','source_sha256','publisher','licence','attribution','metric','unit','adjustment'):self.assertIn(row[field].replace('&','&amp;'),html)
  self.assertNotIn('<th scope="row">2025-Q2</th>',html);self.assertNotIn('<th scope="row">2024-Q4</th>',html)
  self.assertIn('5 actual source records across 5 calendar quarters',html);self.assertIn('Source definition / caveat',html);self.assertIn('No interpolation.',html);self.assertIn('scope="col"',html)
 def test_real_all_missing_and_negative_single_period_not_zero(self):
  text=self.html(self.bed,'BDCQ.SEA2CS','2020-Q3','2020-Q4')
  self.assertIn('<strong>0</strong>Numeric observations',text)
  self.assertIn('<strong>2</strong>Published but missing / suppressed',text);self.assertEqual(text.count('class="unavailable">Unavailable'),2);self.assertIn('C = confidential',text)
  from skillspulse.query_cache import catalog
  a=next(s for s in catalog(self.db,self.mbie['id']) if s['dimensions'].get(s['grp'])=='Auckland')
  text=self.html(self.mbie,a['id'],'2026-Q3','2026-Q3')
  self.assertIn('<td>-2.0</td>',text);self.assertIn('this is not a time trend',text);self.assertIn('Percent change (year-on-year)',text)
 def test_missing_interior_quarter_and_hostile_source_escaped(self):
  original=trend(self.db,self.lms['id'],'HLFQ.S1F3S')
  s=original['series']|{'caveat':'<script>alert("x")</script>','label':'<img src=x onerror=alert(1)>','dimensions':original['series']['dimensions']|{'National':'<svg onload=alert(1)>'}}
  o=[x.copy() for x in original['observations'] if x['period'] in ('2025-Q3','2026-Q1')]
  o[0]['raw']='<script>alert(2)</script>';o[1]['status']='</td><script>alert(3)</script>';o[1]['value']=None
  with patch('skillspulse.decision_brief.trend',return_value={'series':s,'observations':o}):
   text=self.html(self.lms,'HLFQ.S1F3S','2025-Q3','2026-Q1')
  self.assertIn('<strong>1</strong>Quarters without a published record',text);self.assertIn('<strong>1</strong>Published but missing / suppressed',text)
  self.assertNotIn('<th scope="row">2025-Q4</th>',text);self.assertNotIn('<script>',text);self.assertNotIn('<svg onload=',text);self.assertIn('&lt;script&gt;',text)
  self.assertIn('Fewer than two numeric observations',text);self.assertIn("default-src 'none'",text)
 def test_invalid_and_unknown_both_exports(self):
  for f in (trend_window_html,trend_window_csv):
   for start,end in [('2026-Q3','2025-Q3'),('2025-Q3','2099-Q1'),('2025-Q0','2026-Q3')]:
    with self.assertRaises(ValueError):f(self.db,self.lms['id'],'HLFQ.S1F3S',start,end)
   with self.assertRaises(LookupError):f(self.db,self.lms['id'],'not-a-series','2025-Q3','2026-Q3')
 def test_real_http_download_and_stale_or_injected_params(self):
  server=create_server(self.db,port=0,workspace_path=self.root/'workspace.json',watch_path=self.root/'watch.json',freshness_path=self.root/'freshness.json',preferences_path=self.root/'prefs.json')
  thread=threading.Thread(target=server.serve_forever);thread.start();base='http://127.0.0.1:'+str(server.server_port)
  def req(params,code=200):
   url=base+'/api/trend-window-html?'+urllib.parse.urlencode(params)
   try:
    with urllib.request.urlopen(url,timeout=10) as r:
     self.assertEqual(r.status,code);self.assertEqual(r.headers['Content-Type'],'text/html; charset=utf-8');self.assertIn('attachment; filename="skillspulse-trend-window.html"',r.headers['Content-Disposition']);return r.read()
   except urllib.error.HTTPError as e:self.assertEqual(e.status,code);return e.read()
  try:
   params={'release':self.lms['id'],'series':'HLFQ.S1F3S','start':'2025-Q3','end':'2026-Q3'}
   text=req(params).decode();self.assertIn('2025-Q3 to 2026-Q3',text);self.assertNotIn('workspace.json',text);self.assertNotIn('csrf',text)
   self.assertFalse((self.root/'workspace.json').exists());self.assertFalse((self.root/'watch.json').exists())
   req(params|{'other':'injected'},400);req(params|{'end':'2099-Q1'},400);req(params|{'series':'<script>'},400);req(params|{'series':'unknown-series'},404)
  finally:server.shutdown();thread.join();server.server_close()
if __name__=='__main__':unittest.main()
