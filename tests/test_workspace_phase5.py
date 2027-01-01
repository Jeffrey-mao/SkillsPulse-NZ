from __future__ import annotations
import json,shutil,tempfile,threading,unittest,urllib.request,urllib.error,urllib.parse
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.questions import answer
from skillspulse.evidence import decorate
ROOT=Path(__file__).resolve().parents[1]; DB=ROOT/'data/skillspulse.sqlite3'
class WorkspaceHTTP(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'private.json';self.start()
 def start(self):
  self.server=create_server(DB,port=0,workspace_path=self.path);self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.base='http://127.0.0.1:'+str(self.server.server_address[1]);self.state=self.get('/api/workspace');self.token=self.state['csrf']
 def stop(self):self.server.shutdown();self.server.server_close();self.thread.join()
 def tearDown(self):
  if hasattr(self,'server'):self.stop()
  self.temp.cleanup()
 def get(self,url):return json.load(urllib.request.urlopen(self.base+url,timeout=10))
 def post(self,payload,token=True,headers=None,status=200):
  hdr={'Content-Type':'application/json'};hdr.update(headers or {})
  if token:hdr['X-SkillsPulse-Workspace']=self.token
  req=urllib.request.Request(self.base+'/api/workspace',data=json.dumps(payload).encode(),headers=hdr,method='POST')
  try:
   with urllib.request.urlopen(req,timeout=10) as r:self.assertEqual(r.status,status);return json.load(r)
  except urllib.error.HTTPError as e:self.assertEqual(e.code,status);return json.load(e)
 def save_answer(self,question='NZ unemployment rate',revision=0,digest=None,**kw):
  result=self.get('/api/question?'+urllib.parse.urlencode({'q':question}));return self.post({'action':'save_answer','revision':revision,'question':question,'display_digest':digest or result['evidence_digest']},**kw)
 def test_save_restore_exact_and_no_prompt_persisted(self):
  self.assertEqual(self.state['items'],[]);self.assertFalse(self.path.exists());r=self.save_answer();self.assertEqual(r['revision'],1);i=r['items'][0];self.assertTrue(i['verified']);self.assertEqual(i['evidence']['rows'][0]['value'],5.7);self.assertEqual(i['ref']['period'],'2026-Q3');self.assertNotIn('NZ unemployment rate',self.path.read_text());self.assertNotIn(self.token,self.path.read_text());self.stop();self.start();self.assertEqual(self.state['items'][0]['id'],i['id']);self.assertEqual(self.state['items'][0]['evidence']['rows'][0]['value'],5.7)
 def test_stale_revision_invalid_evidence_and_wrong_origin_do_not_write(self):
  self.save_answer(digest='0'*64,status=409);self.assertFalse(self.path.exists());self.save_answer(token=False,status=403);self.save_answer(headers={'Origin':'https://other.invalid'},status=403);self.assertFalse(self.path.exists());r=self.save_answer();before=self.path.read_bytes();self.save_answer('NZ employment rate',revision=0,status=409);self.assertEqual(self.path.read_bytes(),before)
 def test_duplicate_is_idempotent_and_remove_requires_current_revision(self):
  r=self.save_answer();r2=self.save_answer(revision=1);self.assertEqual(r2['revision'],1);self.assertEqual(len(r2['items']),1);self.post({'action':'remove','revision':0,'id':r['items'][0]['id']},status=409);r3=self.post({'action':'remove','revision':1,'id':r['items'][0]['id']});self.assertEqual(r3['items'],[]);self.assertEqual(r3['revision'],2)
 def test_compare_save_and_verified_export_import(self):
  r=self.get('/api/releases');rel=next(x for x in r if x['dataset']=='stats-lms');cat=self.get('/api/catalog?'+urllib.parse.urlencode({'release':rel['id']}));ids=[x['id'] for x in cat if x['metric']=='Unemployment rate' and x['grp']=='Region'][:2];p={'release':rel['id'],'series':','.join(ids),'period':'2026-Q3'};c=self.get('/api/compare?'+urllib.parse.urlencode(p));r=self.post({'action':'save_compare','revision':0,'release':rel['id'],'series':ids,'period':'2026-Q3','display_digest':c['evidence_digest']});self.assertEqual(len(r['items'][0]['evidence']['rows']),2);backup=self.get('/api/workspace/export?format=json&revision=1');report=urllib.request.urlopen(self.base+'/api/workspace/export?format=md&revision=1').read().decode();self.assertIn('2026-Q3',report);self.assertIn(rel['sha256'],report);self.assertIn('Categories may overlap',report);self.assertNotIn(self.token,report)
  self.post({'action':'remove','revision':1,'id':r['items'][0]['id']});r=self.post({'action':'import','revision':2,'backup':backup});self.assertEqual(r['revision'],3);self.assertEqual(len(r['items']),1);backup['items'][0]['digest']='0'*64;before=self.path.read_bytes();self.post({'action':'import','revision':3,'backup':backup},status=409);self.assertEqual(before,self.path.read_bytes())
 def test_stale_export_and_tampered_disk_reference_are_not_asserted(self):
  r=self.save_answer();doc=json.loads(self.path.read_text());doc['boards'][0]['items'][0]['digest']='0'*64;self.path.write_text(json.dumps(doc));x=self.get('/api/workspace');self.assertFalse(x['items'][0]['verified']);self.assertIsNone(x['items'][0]['evidence']);report=urllib.request.urlopen(self.base+'/api/workspace/export?format=md&revision=1').read().decode();self.assertIn('Not reverified',report);self.assertNotIn('5.7',report)
  with self.assertRaises(urllib.error.HTTPError) as e:urllib.request.urlopen(self.base+'/api/workspace/export?format=json&revision=0')
  self.assertEqual(e.exception.code,409)
 def test_concurrent_edit_only_one_revision_wins(self):
  from concurrent.futures import ThreadPoolExecutor
  payload=[]
  for question in ['NZ unemployment rate','NZ employment rate']:
   a=self.get('/api/question?'+urllib.parse.urlencode({'q':question}));payload.append({'action':'save_answer','revision':0,'question':question,'display_digest':a['evidence_digest']})
  def submit(body):
   request=urllib.request.Request(self.base+'/api/workspace',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','X-SkillsPulse-Workspace':self.token},method='POST')
   try:
    with urllib.request.urlopen(request,timeout=10) as r:return r.status
   except urllib.error.HTTPError as e:return e.code
  with ThreadPoolExecutor(2) as pool:status=list(pool.map(submit,payload))
  self.assertEqual(sorted(status),[200,409]);self.assertEqual(len(self.get('/api/workspace')['items']),1)
 def test_future_comparison_with_no_published_common_period_cannot_save(self):
  release=next(x for x in self.get('/api/releases') if x['dataset']=='stats-lms');cat=self.get('/api/catalog?'+urllib.parse.urlencode({'release':release['id']}));ids=[x['id'] for x in cat if x['metric']=='Unemployment rate' and x['grp']=='Region'][:2];period='2099-Q1';params={'release':release['id'],'series':','.join(ids),'period':period};result=self.get('/api/compare?'+urllib.parse.urlencode(params));self.assertNotIn(period,result['available_periods']);self.assertTrue(all(r['value'] is None for r in result['rows']));self.post({'action':'save_compare','revision':0,'release':release['id'],'series':ids,'period':period,'display_digest':result['evidence_digest']},status=400);self.assertFalse(self.path.exists())
 def test_corrupt_store_fails_safe(self):
  self.path.write_text('{BROKEN');before=self.path.read_bytes();self.save_answer(status=503);self.assertEqual(before,self.path.read_bytes());
if __name__=='__main__':unittest.main()
