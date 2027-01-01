"""Local threshold watch from verified saved official evidence, no external notifications."""
import hashlib,json,os,shutil,tempfile,threading,unittest,urllib.request,urllib.error,urllib.parse
from unittest.mock import patch
from skillspulse.workspace import freeze
from pathlib import Path
from skillspulse.workspace import make_item
from skillspulse.watch import WatchCatalog,evaluate
from skillspulse.query_cache import list_releases
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class WatchTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.dir=Path(self.tmp.name);self.db=self.dir/'test.sqlite3';shutil.copy2(DB,self.db);self.path=self.dir/'watch-v1.json';self.release=next(r['id'] for r in list_releases(self.db) if r['dataset']=='stats-lms');self.series='HLFQ.S1F3S'
  self.item=make_item(self.db,{'kind':'observation','release':self.release,'series':[self.series],'period':'2025-Q3'})
  self.board={'revision':3,'active_id':'a'*32,'items':[self.item|{'verified':True}],'migration_required':False}
  self.catalog=WatchCatalog(self.db,self.path,lambda:self.board)
 def tearDown(self):self.tmp.cleanup()
 def create(self,threshold=5.5,operator='at_or_above'):
  return self.catalog.mutate({'action':'create','revision':0,'board_revision':3,'board_id':'a'*32,'item_id':self.item['id'],'operator':operator,'threshold':threshold})
 def test_real_historical_baseline_and_latest_crossing_persist(self):
  result=self.create();w=result['watches'][0];self.assertEqual(w['evaluation']['baseline']['value'],5.3);self.assertEqual(w['evaluation']['latest']['value'],5.7);self.assertEqual(w['evaluation']['state'],'crossed');self.assertEqual(w['evaluation']['latest']['period'],'2026-Q3')
  self.assertEqual(WatchCatalog(self.db,self.path,lambda:self.board).view()['watches'],result['watches'])
  raw=self.path.read_text();self.assertNotIn('question',raw);self.assertNotIn('5.3',raw);self.assertNotIn('5.7',raw)
  report=self.catalog.export(result['revision'],result['display_digest']).decode();self.assertIn('5.3',report);self.assertIn('5.7',report);self.assertIn('2025-Q3',report);self.assertIn('2026-Q3',report);self.assertIn('crossed',report);self.assertIn('Licence:',report);self.assertIn('Stats NZ',report)
  with self.assertRaises(ValueError):self.catalog.export(result['revision'],'f'*64)
  removed=self.catalog.mutate({'action':'remove','revision':result['revision'],'id':w['id']});self.assertEqual(removed['watches'],[])
 def test_invalid_stale_and_current_baseline_no_signal(self):
  for operator,threshold in [('bad',1),([],1),('at_or_above',True),('at_or_above',1e100),('at_or_above',10**400)]:
   with self.assertRaises(ValueError):self.create(threshold,operator)
  self.board['revision']=4
  with self.assertRaises(ValueError):self.create()
  self.board['revision']=3;self.item=make_item(self.db,{'kind':'observation','release':self.release,'series':[self.series],'period':'2026-Q3'});self.board['items']=[self.item|{'verified':True}]
  self.assertEqual(self.create()['watches'][0]['evaluation']['state'],'no_newer')
 def test_missing_or_modified_reference_no_signal(self):
  w=self.create()['watches'][0]['rule'];w['baseline_digest']='a'*64
  self.assertEqual(evaluate(self.db,w)['state'],'unverified')
  self.path.write_text('untrusted truncation')
  with self.assertRaises(RuntimeError):self.catalog.view()
  self.assertEqual(self.path.read_text(),'untrusted truncation')
 def test_no_false_crossings_and_synthetic_latest_missing_or_incompatible(self):
  r=self.create(5.0)['watches'][0]['rule'];self.assertEqual(evaluate(self.db,r)['state'],'already_met')
  r['threshold']=6.0;self.assertEqual(evaluate(self.db,r)['state'],'not_met')
  r['threshold']=5.5;r['operator']='at_or_below';self.assertEqual(evaluate(self.db,r)['state'],'not_met')
  r['operator']='at_or_above';real_freeze=freeze
  def synthetic(db,ref):
   e=real_freeze(db,ref)
   if ref['period']=='2026-Q3':e['rows'][0]['value']=None;e['rows'][0]['status']='SUPPRESSED'
   return e
  with patch('skillspulse.watch.freeze',side_effect=synthetic):self.assertEqual(evaluate(self.db,r)['state'],'latest_missing')
  with patch('skillspulse.watch.same_measure',return_value=False):self.assertEqual(evaluate(self.db,r)['state'],'incompatible')
 def test_capacity_duplicate_and_corrupt_state_retained(self):
  for n in range(24):
   result=self.catalog.mutate({'action':'create','revision':n,'board_revision':3,'board_id':'a'*32,'item_id':self.item['id'],'operator':'at_or_above','threshold':n})
  self.assertEqual(len(result['watches']),24)
  before=self.path.read_bytes()
  for threshold in (0,24):
   with self.assertRaises(ValueError):self.catalog.mutate({'action':'create','revision':24,'board_revision':3,'board_id':'a'*32,'item_id':self.item['id'],'operator':'at_or_above','threshold':threshold})
  self.assertEqual(self.path.read_bytes(),before)
 def test_repeated_view_cache_isolated_and_revision_sensitive(self):
  self.create()
  with patch('skillspulse.watch.evaluate',wraps=evaluate) as counted:
   # New catalog instance begins without a cached evaluation.
   c=WatchCatalog(self.db,self.path,lambda:self.board);first=c.view();self.assertEqual(counted.call_count,1)
   first['watches'][0]['evaluation']['state']='tampered'
   second=c.view();self.assertEqual(counted.call_count,1);self.assertEqual(second['watches'][0]['evaluation']['state'],'crossed')
   st=self.db.stat();os.utime(self.db,ns=(st.st_atime_ns,st.st_mtime_ns+1_000_000_000));self.assertEqual(c.view()['watches'][0]['evaluation']['state'],'crossed');self.assertEqual(counted.call_count,2)
   c.mutate({'action':'remove','revision':second['revision'],'id':second['watches'][0]['id']})
   self.assertEqual(c.view()['watches'],[])
 def test_real_http_csrf_stale_board_and_backup_integrity(self):
  server=create_server(self.db,port=0,workspace_path=self.dir/'boards.json',watch_path=self.path);worker=threading.Thread(target=server.serve_forever);worker.start();base='http://127.0.0.1:'+str(server.server_port)
  def get(p):
   with urllib.request.urlopen(base+p) as r:return json.load(r)
  def post(p,payload,header,token,code=200,origin=None):
   headers={'Content-Type':'application/json',header:token}
   if origin:headers['Origin']=origin
   try:
    with urllib.request.urlopen(urllib.request.Request(base+p,data=json.dumps(payload).encode(),headers=headers),timeout=10) as r:self.assertEqual(r.status,code);return json.load(r)
   except urllib.error.HTTPError as e:self.assertEqual(e.code,code);return json.loads(e.read())
  try:
   existing=get('/api/workspace');answer=get('/api/question?q=NZ+unemployment+rate+2025+Q3')
   b=post('/api/workspace',{'action':'save_answer','revision':existing['revision'],'board_id':existing['active_id'],'question':'NZ unemployment rate 2025 Q3','display_digest':answer['evidence_digest']},'X-SkillsPulse-Workspace',existing['csrf'])
   boardsha=hashlib.sha256((self.dir/'boards.json').read_bytes()).hexdigest();state=get('/api/watch');payload={'action':'create','revision':state['revision'],'board_id':b['active_id'],'board_revision':b['revision'],'item_id':b['items'][0]['id'],'operator':'at_or_above','threshold':5.5}
   post('/api/watch',payload,'X-SkillsPulse-Watch','wrong',403);post('/api/watch',payload,'X-SkillsPulse-Watch',state['csrf'],403,'https://example.invalid')
   created=post('/api/watch',payload,'X-SkillsPulse-Watch',state['csrf']);self.assertEqual(created['watches'][0]['evaluation']['state'],'crossed')
   post('/api/watch',payload,'X-SkillsPulse-Watch',state['csrf'],409)
   q=urllib.parse.urlencode({'revision':created['revision'],'digest':created['display_digest']})
   with self.assertRaises(urllib.error.HTTPError) as no:self.assertIsNone(urllib.request.urlopen(base+'/api/watch/export?'+q))
   self.assertEqual(no.exception.code,403)
   with urllib.request.urlopen(urllib.request.Request(base+'/api/watch/export?'+q,headers={'X-SkillsPulse-Watch':created['csrf']})) as f:self.assertIn(b'crossed',f.read())
   with self.assertRaises(urllib.error.HTTPError) as stale:urllib.request.urlopen(urllib.request.Request(base+'/api/watch/export?revision=1&digest='+'f'*64,headers={'X-SkillsPulse-Watch':created['csrf']}))
   self.assertEqual(stale.exception.code,409)
   d=get('/api/diagnostics-export');self.assertNotIn('watch',json.dumps(d).lower());self.assertEqual(boardsha,hashlib.sha256((self.dir/'boards.json').read_bytes()).hexdigest())
  finally:server.shutdown();worker.join();server.server_close()
if __name__=='__main__':unittest.main()
