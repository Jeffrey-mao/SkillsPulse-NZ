"""Exact selected-workspace report handoff across real published sources and missing cells."""
import csv,io,json,shutil,tempfile,threading,unittest,hashlib
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from skillspulse.server import create_server
from skillspulse.query_cache import list_releases
ROOT=Path(__file__).resolve().parents[1]
QUERIES=['NZ unemployment rate 2025 Q3','NZ unemployment rate','average hourly earnings manufacturing','Waikato annual advertisement index change','IT job advertisement index']
SERIES=['HLFQ.S1F3S','HLFQ.S1F3S','QEMQ.SAAC9A','report-c4873d0f0b12dc8a','figure-1fd3b8147cf99cf6','BDCQ.SEE3999A','BDCQ.SEE3063A']
VALUES=['5.3','5.7','41.65','5.0','47.26','','12605.0']

class Client:
 def __init__(self,dir):
  self.dir=dir;dir.mkdir(exist_ok=True);self.db=dir/'skillspulse.sqlite3';self.path=dir/'workspaces-v2.json'
  if not self.db.exists():shutil.copy2(ROOT/'data'/self.db.name,self.db)
  self.server=create_server(self.db,port=0,workspace_path=self.path,preferences_path=dir/'prefs.json')
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base='http://127.0.0.1:'+str(self.server.server_port);self.state=self.get('/api/workspace')
 def close(self):
  self.server.shutdown();self.server.server_close();self.thread.join()
 def get(self,path,params=None,raw=False):
  with urlopen(self.base+path+('?' + urlencode(params) if params else ''),timeout=20) as r:return r.read() if raw else json.load(r)
 def post(self,action,**fields):
  body={'revision':self.state['revision'],'action':action,**fields}
  with urlopen(Request(self.base+'/api/workspace',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-SkillsPulse-Workspace':self.state['csrf']}),timeout=20) as r:self.state=json.load(r)
  return self.state
 def save(self,question):
  a=self.get('/api/question',{'q':question});return self.post('save_answer',question=question,display_digest=a['evidence_digest'])
 def compare(self):
  rid=next(r['id'] for r in list_releases(self.db) if r['dataset']=='stats-bed')
  series=['BDCQ.SEE3999A','BDCQ.SEE3063A'];period='2011-Q2'
  a=self.get('/api/compare',{'release':rid,'series':','.join(series),'period':period})
  return self.post('save_compare',release=rid,series=series,period=period,display_digest=a['evidence_digest'])
 def export(self,fmt):
  return self.get('/api/workspace/export',{'format':fmt,'revision':self.state['revision'],'board':self.state['active_id']},raw=True)
 def rows(self):
  return list(csv.DictReader(io.StringIO(self.export('csv').decode('utf-8-sig'))))

class HandoffHTTP(unittest.TestCase):
 def setUp(self):self.temp=tempfile.TemporaryDirectory();self.p=Path(self.temp.name);self.clients=[]
 def tearDown(self):
  for c in self.clients:c.close()
  self.temp.cleanup()
 def client(self,name):
  c=Client(self.p/name);self.clients.append(c);return c
 def fill(self,c):
  c.post('rename_board',board_id=c.state['active_id'],name='QA workforce handoff')
  for q in QUERIES:c.save(q)
  c.compare()
 def test_exact_mixed_rows_and_source_metadata_colleague_restore(self):
  c=self.client('author');self.fill(c);rows=c.rows();self.assertEqual(len(rows),7)
  self.assertEqual([r['series_id'] for r in rows],SERIES)
  self.assertEqual([r['value'] for r in rows],VALUES)
  self.assertEqual([r['quarter'] for r in rows],['2025-Q3','2026-Q3','2026-Q3','2026-Q3','2025-Q4','2011-Q2','2011-Q2'])
  self.assertEqual(rows[3]['source_locator'],'Table 1, printed page 6; Figure 2, printed page 5')
  self.assertEqual(rows[-2]['coverage'],'partial');self.assertEqual(rows[-2]['selected_count'],'2');self.assertEqual(rows[-2]['numeric_count'],'1')
  self.assertIn('Suppressed',rows[-2]['source_status']);self.assertEqual(rows[-2]['evidence_state'],'verified');self.assertTrue(all(r['source_sha256'] and r['evidence_sha256'] and r['source_url'] and r['source_status'] and r['saved_at'] for r in rows))
  brief=c.export('html').decode();self.assertIn('Evidence overview',brief);self.assertIn('6 saved evidence items',brief);self.assertIn('6 numeric',brief);self.assertIn('1 missing',brief);self.assertIn('Source register',brief)
  self.assertIn('No cross-metric arithmetic',brief);self.assertIn('https://',brief)
  colleague=self.client('colleague');backup=json.loads(c.export('json'));self.assertEqual(len(backup['items']),6)
  self.assertFalse(any(q in json.dumps(backup) for q in QUERIES))
  colleague.post('import',backup=backup);new=colleague.rows()
  keys=['item_id','series_id','value','quarter','unit','adjustment','source_status','source_sha256','evidence_sha256','source_locator','coverage','selected_count','numeric_count']
  self.assertEqual([[x[k] for k in keys] for x in new],[[x[k] for k in keys] for x in rows])
  self.assertEqual(hashlib.sha256(c.db.read_bytes()).hexdigest(),hashlib.sha256(colleague.db.read_bytes()).hexdigest())
  # The label is local untrusted text, not active Markdown markup in a shared report.
  c.post('rename_board',board_id=c.state['active_id'],name='QA [link](https://example.invalid)')
  md=c.export('md').decode();self.assertIn(r'QA \[link\]\(https://example.invalid\)',md);self.assertNotIn('QA [link](https://example.invalid)',md)

 def test_unresolved_comparison_keeps_each_original_id_and_no_values(self):
  a=self.client('unresolved');a.compare();a.close();self.clients.remove(a)
  # Disposable persisted reference with unavailable original digest. Do not simulate value.
  state=json.loads(a.path.read_text());state['boards'][0]['items'][0]['digest']='0'*64;a.path.write_text(json.dumps(state))
  c=self.client('unresolved');self.assertFalse(c.state['items'][0]['verified']);self.assertIsNone(c.state['items'][0]['evidence'])
  rows=c.rows();self.assertEqual(len(rows),2);self.assertEqual([r['series_id'] for r in rows],SERIES[-2:])
  self.assertTrue(all(r['value']=='' and r['source_sha256']=='' and r['evidence_state']=='unverified' and r['coverage']=='unverified' and r['selected_count']=='2' and r['numeric_count']=='0' for r in rows))
  brief=c.export('html').decode();self.assertIn('2 unverified',brief);self.assertIn('BDCQ.SEE3999A',brief);self.assertIn('BDCQ.SEE3063A',brief);self.assertNotIn('12605',brief)
  before=c.path.read_bytes()
  empty=self.client('empty');self.assertIn('No saved evidence',empty.export('html').decode());self.assertEqual(len(empty.rows()),0)
  try:empty.post('import',backup=json.loads(c.export('json')))
  except HTTPError as ex:self.assertEqual(ex.code,409)
  else:self.fail('unverified backup import should fail')
  self.assertEqual(c.path.read_bytes(),before)
