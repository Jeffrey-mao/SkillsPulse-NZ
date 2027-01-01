"""Combined executive brief and bounded trend CSV against real official records."""
import csv,io,json,shutil,tempfile,threading,unittest,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from skillspulse.workspace import make_item
from skillspulse.workspace_catalog import WorkspaceCatalog
from skillspulse.watch import WatchCatalog
from skillspulse.recovery import Recovery
from skillspulse.query_cache import list_releases,trend
from skillspulse.decision_brief import trend_window_csv
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
def rows(b):return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
class DecisionBriefTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.base=Path(self.tmp.name);self.db=self.base/'test.sqlite3';shutil.copy2(DB,self.db)
  self.rel=next(r['id'] for r in list_releases(self.db) if r['dataset']=='stats-lms');self.bed=next(r['id'] for r in list_releases(self.db) if r['dataset']=='stats-bed')
  self.w=WorkspaceCatalog(self.db,self.base/'boards.json');self.watch=WatchCatalog(self.db,self.base/'watch.json',self.w.view);self.recovery=Recovery(self.w,self.watch)
  self.item=make_item(self.db,{'kind':'observation','release':self.rel,'series':['HLFQ.S1F3S'],'period':'2025-Q3'})
  self.cmp=make_item(self.db,{'kind':'comparison','release':self.rel,'series':['HLFQ.S2F3QC','HLFQ.S2F3QB'],'period':'2025-Q4'})
  d,_=self.w._load();d['boards'][0]['name']='=HYPERLINK("<script>")';d['boards'][0]['items']=[self.item,self.cmp];d['revision']=1;self.w._save(d)
  self.watch.mutate({'action':'create','revision':0,'board_revision':1,'board_id':d['active_id'],'item_id':self.item['id'],'operator':'at_or_above','threshold':5.5})
 def tearDown(self):self.tmp.cleanup()
 def exp(self,fmt):return self.recovery.export(fmt,self.recovery.view()['display_digest'])
 def test_summary_source_and_actual_csv(self):
  html=self.exp('html').decode()
  for x in ('2/2','1/1','Unemployment rate','Percent rate','5.3','5.7','2025-Q3','2026-Q3','Stats NZ','Source register','Licence','Source SHA-256','Threshold crossed since baseline','&lt;script&gt;','Missing is not zero'):self.assertIn(x,html)
  self.assertNotIn('<script>',html)
  actual=rows(self.exp('csv'));self.assertEqual(len(actual),5)
  self.assertEqual([r['value'] for r in actual if r['record_kind']=='watch'],['5.3','5.7'])
  self.assertEqual({r['publisher'] for r in actual},{'Stats NZ'})
  self.assertEqual(actual[0]['workspace'][0],"'")
  self.assertEqual(actual[1]['selected_count'],'2')
  self.assertEqual(actual[0]['evidence_sha256'],self.item['digest'])
  self.assertEqual({r['verification'] for r in actual},{'verified'})
  self.assertTrue(all(r['licence'] and r['source_sha256'] and r['display_sha256'] for r in actual))
 def test_unverified_reference_never_repeats_old_numbers(self):
  d,_=self.w._load();d['boards'][0]['items'][1]['digest']='f'*64;self.w._save(d)
  data=rows(self.exp('csv'));bad=[r for r in data if r['verification']=='unverified'];self.assertEqual(len(bad),2)
  self.assertTrue(all(not r['value'] and not r['publisher'] and r['release_id']==self.rel and r['quarter']=='2025-Q4' and r['evidence_sha256']=='f'*64 for r in bad))
  html=self.exp('html').decode();self.assertIn('1/2',html);self.assertIn('<strong>2</strong> unverified',html)
 def test_trend_range_source_and_exact_endpoint(self):
  data=rows(trend_window_csv(self.db,self.rel,'HLFQ.S1F3S','2025-Q3','2026-Q3'))
  self.assertEqual([r['quarter'] for r in data],['2025-Q3','2025-Q4','2026-Q1','2026-Q2','2026-Q3'])
  self.assertEqual((data[0]['value'],data[-1]['value']),('5.3','5.7'))
  self.assertEqual(len({r['window_sha256'] for r in data}),1)
  self.assertTrue(all(r['release_id']==self.rel and r['publisher']=='Stats NZ' and r['record_count']=='5' and r['numeric_count']=='5' for r in data))
  self.assertEqual(len(rows(trend_window_csv(self.db,self.rel,'HLFQ.S1F3S','2025-Q3','2025-Q3'))),1)
  for start,end in [('2025-Q3','2025-Q2'),('2025-Q3','2099-Q1'),('2025-Q9','2026-Q3')]:
   with self.assertRaises(ValueError):trend_window_csv(self.db,self.rel,'HLFQ.S1F3S',start,end)
 def test_real_suppressed_cell_preserved(self):
  from skillspulse.query_cache import catalog
  s=next(x for x in catalog(self.db,self.bed) if 'Area Outside Territorial Authority' in x['label'] and x['unit']=='Filled jobs (count)')
  t=trend(self.db,self.bed,s['id']);o=next(x for x in t['observations'] if x['value'] is None)
  data=rows(trend_window_csv(self.db,self.bed,s['id'],o['period'],o['period']))
  self.assertEqual(data[0]['value'],'');self.assertEqual(data[0]['numeric_count'],'0');self.assertEqual(data[0]['source_status'],o['status'])
 def test_real_http_receipt_and_range(self):
  srv=create_server(self.db,port=0,workspace_path=self.w.path,watch_path=self.watch.path);worker=threading.Thread(target=srv.serve_forever);worker.start();base='http://127.0.0.1:'+str(srv.server_port)
  def get(p,headers=None,code=200):
   try:
    with urllib.request.urlopen(urllib.request.Request(base+p,headers=headers or {}),timeout=10) as r:self.assertEqual(r.status,code);return r.read()
   except urllib.error.HTTPError as e:self.assertEqual(e.status,code);return e.read()
  try:
   v=json.loads(get('/api/recovery'));q='/api/recovery/export?format=csv&digest='+v['display_digest'];h={'X-SkillsPulse-Recovery-CSRF':v['csrf']}
   get(q,code=403);self.assertEqual(len(rows(get(q,h))),5);get('/api/recovery/export?format=csv&digest='+'f'*64,h,409)
   params={'release':self.rel,'series':'HLFQ.S1F3S','start':'2025-Q3','end':'2026-Q3'};url='/api/trend-window-csv?';self.assertEqual(len(rows(get(url+urllib.parse.urlencode(params)))),5)
   get(url+urllib.parse.urlencode(params|{'end':'2099-Q1'}),code=400)
   get(url+urllib.parse.urlencode(params|{'series':'missing'}),code=404)
  finally:srv.shutdown();worker.join();srv.server_close()
if __name__=='__main__':unittest.main()
