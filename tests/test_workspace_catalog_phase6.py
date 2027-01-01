"""Real local HTTP contract for named workspace migration and export."""
import csv,io,json,tempfile,threading,unittest,urllib.request,urllib.error,urllib.parse,hashlib
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.workspace import make_item,FORMAT,VERSION
from skillspulse.query_cache import list_releases,catalog
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class BoardHTTP(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.dir=Path(self.tmp.name);self.path=self.dir/'workspaces-v2.json';self.legacy=self.dir/'workspace-v1.json'
 def tearDown(self):
  if hasattr(self,'server'):self.stop()
  self.tmp.cleanup()
 def start(self):
  self.server=create_server(DB,port=0,workspace_path=self.path,legacy_workspace_path=self.legacy);self.t=threading.Thread(target=self.server.serve_forever,daemon=True);self.t.start();self.base=f'http://127.0.0.1:{self.server.server_address[1]}';self.state=self.get('/api/workspace');self.token=self.state['csrf'];return self.state
 def stop(self):self.server.shutdown();self.server.server_close();self.t.join();del self.server
 def get(self,path,code=200,raw=False):
  try:
   with urllib.request.urlopen(self.base+path,timeout=10) as r:self.assertEqual(r.status,code);return r.read() if raw else json.load(r)
  except urllib.error.HTTPError as e:self.assertEqual(e.code,code);return json.load(e)
 def post(self,action,revision=None,board_id=None,code=200,**kw):
  b={'action':action,'revision':self.state['revision'] if revision is None else revision,**kw}
  if board_id is not None:b['board_id']=board_id
  req=urllib.request.Request(self.base+'/api/workspace',data=json.dumps(b).encode(),headers={'Content-Type':'application/json','X-SkillsPulse-Workspace':self.token},method='POST')
  try:
   with urllib.request.urlopen(req,timeout=10) as r:self.assertEqual(r.status,code);self.state=json.load(r);return self.state
  except urllib.error.HTTPError as e:self.assertEqual(e.code,code);return json.load(e)
 def save(self,q,**kw):
  r=self.get('/api/question?'+urllib.parse.urlencode({'q':q}));return self.post('save_answer',question=q,display_digest=r['evidence_digest'],board_id=self.state['active_id'],**kw)
 def old_document(self):
  rel=next(r for r in list_releases(DB) if r['dataset']=='stats-lms');item=make_item(DB,{'kind':'observation','release':rel['id'],'series':['HLFQ.S1F3S'],'period':'2026-Q3'});return {'format':FORMAT,'version':VERSION,'revision':7,'items':[item]}
 def export(self,fmt,**kw):return self.get('/api/workspace/export?'+urllib.parse.urlencode({'format':fmt,'revision':self.state['revision'],'board':self.state['active_id']}),**kw)
 def test_explicit_migration_preserves_exact_legacy_and_activates_v2(self):
  old=json.dumps(self.old_document(),indent=2).encode();self.legacy.write_bytes(old);s=self.start();self.assertTrue(s['migration_required']);self.assertEqual(s['items'][0]['evidence']['rows'][0]['value'],5.7);self.assertFalse(self.path.exists());self.post('create_board',name='No implicit migration',code=409);self.assertEqual(self.legacy.read_bytes(),old);self.assertFalse(self.path.exists());self.post('migrate',legacy_digest='0'*64,code=409);self.assertFalse(self.path.exists());s=self.post('migrate',legacy_digest=s['legacy_digest']);self.assertFalse(s['migration_required']);self.assertEqual(s['revision'],8);self.assertEqual(self.legacy.read_bytes(),old);self.assertEqual(json.loads(self.path.read_text())['migration']['legacy_sha256'],hashlib.sha256(old).hexdigest());self.stop();s=self.start();self.assertFalse(s['migration_required']);self.assertEqual(s['items'][0]['evidence']['rows'][0]['value'],5.7)
 def test_multiple_named_boards_recover_and_revision_guard(self):
  s=self.start();default=s['active_id'];self.save('NZ unemployment rate');s=self.post('create_board',name='Waikato planning');second=s['active_id'];self.assertNotEqual(default,second);self.assertEqual(s['items'],[]);self.save('NZ employment rate');oldrev=self.state['revision'];s=self.post('switch_board',board_id=default);self.assertEqual(s['items'][0]['evidence']['rows'][0]['value'],5.7);self.post('rename_board',revision=oldrev,board_id=second,name='stale',code=409);self.post('rename_board',board_id=second,name='wrong active',code=409);s=self.post('rename_board',board_id=default,name='National overview');self.assertEqual(s['active_name'],'National overview');self.stop();s=self.start();self.assertEqual(s['active_id'],default);self.assertEqual(s['active_name'],'National overview');self.assertEqual(len(s['boards']),2);s=self.post('switch_board',board_id=second);self.assertEqual(s['items'][0]['evidence']['rows'][0]['value'],66.4)
 def test_safe_names_formula_and_html_escape_and_csv_values(self):
  self.start();s=self.post('create_board',name='=SUM(1,2) <script>alert(1)</script>');self.save('NZ unemployment rate');csvbytes=self.export('csv',raw=True);rows=list(csv.DictReader(io.StringIO(csvbytes.decode('utf-8-sig'))));self.assertEqual(rows[0]['value'],'5.7');self.assertTrue(rows[0]['workspace'].startswith("'=SUM"));self.assertIn('2026-Q3',rows[0]['quarter']);self.assertTrue(rows[0]['source_sha256']);ht=self.export('html',raw=True).decode();self.assertIn('&lt;script&gt;',ht);self.assertNotIn('<script>',ht);self.assertIn('5.7',ht);self.assertIn('@media print',ht);self.assertIn('Content-Security-Policy',ht);self.post('create_board',name='\u202eunsafe',code=400);self.post('create_board',name='=sum(1,2) <script>alert(1)</script>',code=409)
 def test_merge_all_preserves_other_boards_and_rejects_tampered(self):
  self.start();self.save('NZ unemployment rate');first=self.state['active_id'];self.post('create_board',name='Manufacturing');second=self.state['active_id'];self.save('NZ employment rate');backup=self.export('json-all');self.assertEqual(len(backup['boards']),2);self.assertNotIn(self.token,json.dumps(backup));self.assertNotIn('NZ unemployment rate',json.dumps(backup));self.post('switch_board',board_id=first);self.post('remove',board_id=first,id=self.state['items'][0]['id']);self.post('import_all',backup=backup);self.assertEqual(len(self.state['boards']),2);self.assertEqual(self.state['items'][0]['evidence']['rows'][0]['value'],5.7);before=self.path.read_bytes();backup['boards'][0]['items'][0]['digest']='0'*64;self.post('import_all',backup=backup,code=409);self.assertEqual(self.path.read_bytes(),before)
 def test_empty_board_only_removal_and_legacy_conflict(self):
  self.start();first=self.state['active_id'];self.save('NZ unemployment rate');self.post('remove_board',board_id=first,confirm=first,code=409);s=self.post('create_board',name='Empty');second=s['active_id'];self.post('remove_board',board_id=second,confirm=second);self.assertEqual(self.state['active_id'],first);self.assertEqual(len(self.state['boards']),1);self.assertEqual(self.state['items'][0]['evidence']['rows'][0]['value'],5.7)
 def test_migration_race_failure_and_corrupt_v2_never_fall_back(self):
  from unittest.mock import patch
  original=json.dumps(self.old_document()).encode();self.legacy.write_bytes(original);s=self.start();self.legacy.write_bytes(original+b' ');self.post('migrate',legacy_digest=s['legacy_digest'],code=409);self.assertFalse(self.path.exists());self.state=self.get('/api/workspace');fresh=self.state['legacy_digest'];before=self.legacy.read_bytes()
  with patch('skillspulse.workspace_catalog.WorkspaceCatalog._save',side_effect=OSError('simulated disk failure')):self.post('migrate',legacy_digest=fresh,code=503)
  self.assertFalse(self.path.exists());self.assertEqual(self.legacy.read_bytes(),before);self.post('migrate',legacy_digest=fresh);self.path.write_text('{bad');self.get('/api/workspace',code=503);self.assertEqual(self.legacy.read_bytes(),before);self.assertEqual(self.path.read_text(),'{bad')
 def test_unresolved_legacy_reference_preserved_without_asserted_value(self):
  old=self.old_document();old['items'][0]['digest']='0'*64;self.legacy.write_text(json.dumps(old));s=self.start();self.assertFalse(s['items'][0]['verified']);self.assertIsNone(s['items'][0]['evidence']);s=self.post('migrate',legacy_digest=s['legacy_digest']);self.assertEqual(s['items'][0]['digest'],'0'*64);self.assertFalse(s['items'][0]['verified']);self.assertIsNone(s['items'][0]['evidence']);self.assertIn('0'*64,self.path.read_text());rows=list(csv.DictReader(io.StringIO(self.export('csv',raw=True).decode('utf-8-sig'))));self.assertEqual(rows[0]['value'],'');self.assertEqual(rows[0]['evidence_state'],'unverified')
 def test_raw_import_rejects_duplicate_json_keys_and_capacity(self):
  s=self.start();self.save('NZ unemployment rate');before=self.path.read_bytes();self.post('import_file',board_id=self.state['active_id'],backup_text='{"format":"skillspulse-workspace","version":1,"version":1,"items":[]}',code=400);self.assertEqual(self.path.read_bytes(),before)
  for i in range(1,12):self.post('create_board',name=f'Workspace {i}')
  self.assertEqual(len(self.state['boards']),12);old=self.path.read_bytes();self.post('create_board',name='Thirteenth',code=409);self.assertEqual(self.path.read_bytes(),old)
if __name__=='__main__':unittest.main()
