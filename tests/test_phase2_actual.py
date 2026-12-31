import unittest,tempfile,threading,json,urllib.parse,urllib.request,urllib.error
from pathlib import Path
from skillspulse.db import import_release,list_releases,catalog,trend,connect
from skillspulse.lms import parse_lms,LMS_FILENAME,LMS_HASH
from skillspulse.questions import answer,make_report
from skillspulse.server import create_server
from skillspulse.import_data import parse_stats,parse_mbie_snapshot,parse_figure
ROOT=Path(__file__).resolve().parents[1]
class Phase2Actual(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.db=Path(cls.tmp.name)/'official.sqlite3';cls.metadata,cls.specs,cls.obs=parse_lms(ROOT/'data/raw'/LMS_FILENAME);cls.rel=import_release(cls.db,cls.metadata,cls.specs,cls.obs)['release_id']
  import_release(cls.db,*parse_stats(ROOT/'data/raw/business-employment-data-september-2026-quarter.zip'))
  import_release(cls.db,*parse_mbie_snapshot(ROOT/'data/raw/mbie-sep-2026-report-extract.csv'))
  for kind in ['region','occupation']:import_release(cls.db,*parse_figure(ROOT/'data/raw'/f'figure-{kind}.csv',kind))
  cls.s=create_server(cls.db,port=0);cls.thread=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.thread.start();cls.base=f'http://127.0.0.1:{cls.s.server_address[1]}'
 @classmethod
 def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.thread.join();cls.tmp.cleanup()
 def ask(self,q):return answer(self.db,q)
 def test_audit_and_idempotence(self):
  self.assertEqual((len(self.specs),len(self.obs)),(51,8085));self.assertEqual(self.metadata['sha256'],LMS_HASH);self.assertTrue(import_release(self.db,self.metadata,self.specs,self.obs)['idempotent'])
  self.assertEqual(sum(r['series_count'] for r in list_releases(self.db)),559);self.assertEqual(sum(r['observation_count'] for r in list_releases(self.db)),36044)
  with connect(self.db,read_only=True) as c:self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok');self.assertFalse(c.execute('PRAGMA foreign_key_check').fetchall())
 def test_real_bilingual_and_source(self):
  for q,v,series in [('What is the latest unemployment rate in New Zealand?',5.7,'HLFQ.S1F3S'),('新西兰就业率',66.4,'HLFQ.S1H3S'),('怀卡托2026年第三季度失业率',6.3,'HLFQ.S2F3QC'),('Waikato employment rate',63.8,'HLFQ.S2H3QC'),('新西兰最新平均时薪',44.86,'QEMQ.SAAZ9A'),('average hourly earnings manufacturing',41.65,'QEMQ.SAAC9A'),('average hourly earnings public sector',53.14,'QEMQ.SASG9A'),('average hourly earnings private sector',42.58,'QEMQ.SASH9A'),('average hourly earnings Health Care and Social Assistance',48.26,'QEMQ.SAAQ9A')]:
   with self.subTest(q=q):
    a=self.ask(q);self.assertEqual(a['status'],'ok');self.assertEqual(a['observation']['value'],v);self.assertEqual(a['selection']['series_id'],series);self.assertEqual(a['source']['sha256'],LMS_HASH)
 def test_distinct_adjustments_and_units(self):
  a=self.ask('NZ unemployment rate');b=self.ask('NZ unemployment rate actual');self.assertEqual(a['observation']['value'],5.7);self.assertEqual(b['observation']['value'],5.5);self.assertEqual(a['comparisons']['quarter_on_quarter']['change'],.1);self.assertEqual(a['comparisons']['quarter_on_quarter']['unit'],'percentage points');self.assertNotIn('quarter_on_quarter',b['comparisons'])
  p=self.ask('average ordinary time hourly earnings');self.assertEqual(p['selection']['unit'],'NZD per hour');self.assertNotIn('quarter_on_quarter',p['comparisons']);self.assertIn('mean',p['selection']['caveat']);self.assertNotEqual(self.ask('Waikato average hourly earnings')['status'],'ok');self.assertNotEqual(self.ask('average hourly earnings seasonally adjusted')['status'],'ok')
 def test_no_fabricated_cross_comparisons_or_future(self):
  old=self.ask('Waikato job advertisement index');self.assertEqual(old['observation']['period'],'2025-Q4');self.assertEqual(old['observation']['value'],191.3)
  self.assertEqual(self.ask('Waikato job advertisement index 2026 Q3')['status'],'unavailable');snap=self.ask('招聘广告同比 奥克兰');self.assertEqual(snap['observation']['value'],-2);self.assertEqual(snap['comparisons'],{})
  for q in ['Hawke\'s Bay unemployment rate','Gisborne unemployment rate','Hamilton unemployment rate','IT occupation average hourly earnings','doctor salary','Waikato manufacturing average hourly earnings','median hourly earnings','unemployment rate 2027 Q1','NZ employment rate vs average hourly earnings','NZ unemployment rate and employment rate','average hourly earnings public sector and private sector']:
   with self.subTest(q=q):self.assertNotEqual(self.ask(q)['status'],'ok')
 def test_http_report_and_malformed(self):
  path='?'+urllib.parse.urlencode({'q':'新西兰最新平均时薪'})
  with urllib.request.urlopen(self.base+'/api/question'+path) as r:self.assertEqual(json.load(r)['observation']['value'],44.86)
  with urllib.request.urlopen(self.base+'/api/report'+path) as r:
   self.assertIn('attachment',r.headers['Content-Disposition']);report=r.read().decode();self.assertIn('44.86',report);self.assertIn(LMS_HASH,report);self.assertIn('QEMQ.SAAZ9A',report);self.assertIn('mean',report)
  for path in ['/api/question?q=one&q=two','/api/question?q='+('a'*401),'/api/question?sql=SELECT+*','/api/report?q=private+records']:
   with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(self.base+path)
   self.assertEqual(e.exception.code,400)
  with urllib.request.urlopen(self.base+'/api/question?'+urllib.parse.urlencode({'q':'unemployment rate; DROP TABLE series'})) as r:self.assertEqual(json.load(r)['status'],'unsupported')
  self.assertEqual(self.ask('unemployment rate')['observation']['value'],5.7)
if __name__=='__main__':unittest.main()
