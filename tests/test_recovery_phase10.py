"""Isolated synthetic local files, real official observations and actual loopback HTTP."""
import json,shutil,tempfile,threading,unittest,urllib.request,urllib.error,urllib.parse
from pathlib import Path
from unittest.mock import patch
from skillspulse.recovery import Recovery, durable_write, envelope, payload,validate_backup
from skillspulse.workspace import make_item,WorkspaceConflict,WorkspaceUnavailable,sha
from skillspulse.workspace_catalog import WorkspaceCatalog
from skillspulse.watch import WatchCatalog
from skillspulse.query_cache import list_releases
from skillspulse.evidence import canonical
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class RecoveryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/'data.sqlite3';shutil.copy2(DB,self.db)
  self.release=next(r['id'] for r in list_releases(self.db) if r['dataset']=='stats-lms')
  self.item=make_item(self.db,{'kind':'observation','release':self.release,'series':['HLFQ.S1F3S'],'period':'2025-Q3'})
  self.src=self.service('src');self.dst=self.service('dst')
  self.create_source()
 def tearDown(self):self.tmp.cleanup()
 def service(self,name):
  folder=self.root/name;folder.mkdir(exist_ok=True)
  w=WorkspaceCatalog(self.db,folder/'workspaces.json',folder/'legacy.json');a=WatchCatalog(self.db,folder/'watch.json',w.view);return Recovery(w,a)
 def create_source(self):
  w=self.src.workspace;a=self.src.watches
  d,_=w._load();d['boards'][0]['items']=[self.item];d['boards'][0]['name']='<script>alert(1)</script>';d['revision']=1;w._save(d)
  a.mutate({'action':'create','revision':0,'board_revision':1,'board_id':d['active_id'],'item_id':self.item['id'],'operator':'at_or_above','threshold':5.5})
  self.backup=self.src.export('json',self.src.view()['display_digest']).decode()
 def preview(self,target=None,backup=None):
  target=target or self.dst;req={'action':'preview','backup_text':backup if backup is not None else self.backup,'display_digest':target.view()['display_digest']};result=target.mutate(req);return req,result
 def commit(self,target=None,backup=None):
  target=target or self.dst;req,result=self.preview(target,backup);return target.mutate(req|{'action':'commit','preview_digest':result['preview_digest']})
 def test_review_restore_exact_and_restart(self):
  req,review=self.preview();self.assertEqual((review['workspace_count'],review['item_count'],review['watch_count'],review['orphan_watch_count']),(1,1,1,0))
  self.assertFalse(any(p.exists() for p in self.dst.targets));self.assertFalse(self.dst.journal.exists())
  final=self.dst.mutate(req|{'action':'commit','preview_digest':review['preview_digest']});self.assertTrue(final['restored']);self.assertFalse(final['empty_target'])
  restarted=self.service('dst');restarted.startup();self.assertEqual(restarted.workspace.view()['items'][0]['digest'],self.item['digest']);self.assertEqual(restarted.watches.view()['watches'][0]['evaluation']['state'],'crossed')
  self.assertEqual(restarted.export('json',restarted.view()['display_digest']).decode(),self.backup);self.assertFalse(restarted.journal.exists())
 def test_html_all_evidence_and_escaping(self):
  report=self.src.export('html',self.src.view()['display_digest']).decode()
  for x in ('5.3','5.7','2025-Q3','2026-Q3','crossed','Licence','Stats NZ','&lt;script&gt;alert(1)&lt;/script&gt;','@page{size:A4','Evidence SHA-256'):self.assertIn(x,report)
  self.assertNotIn('<script>',report);self.assertNotIn(self.src.csrf,report);self.assertNotIn('question',self.backup)
 def test_invalid_checksum_and_rehashed_forgery_rejected(self):
  bad=json.loads(self.backup);bad['payload']['workspaces']['boards'][0]['items'][0]['digest']='a'*64
  with self.assertRaises(WorkspaceConflict):self.preview(backup=json.dumps(bad))
  forged=envelope(bad['payload'])
  with self.assertRaises(WorkspaceConflict):self.preview(backup=json.dumps(forged))
  bad=json.loads(self.backup);r=bad['payload']['watches'][0];r['baseline_digest']='a'*64;r['id']=sha({k:r[k] for k in ('ref','baseline_digest','operator','threshold')})[:32]
  with self.assertRaises(WorkspaceConflict):self.preview(backup=json.dumps(envelope(bad['payload'])))
  self.assertFalse(any(x.exists() for x in self.dst.targets))
 def test_cancel_invalidates_exact_preview(self):
  req,review=self.preview()
  cancelled=self.dst.mutate({'action':'cancel','display_digest':req['display_digest'],'preview_digest':review['preview_digest']});self.assertTrue(cancelled['cancelled'])
  with self.assertRaises(WorkspaceConflict):self.dst.mutate(req|{'action':'commit','preview_digest':review['preview_digest']})
  req2,review2=self.preview();self.assertNotEqual(review['preview_digest'],review2['preview_digest']);self.assertTrue(self.dst.mutate(req2|{'action':'commit','preview_digest':review2['preview_digest']})['restored'])
 def test_conflicts_and_stale_preview(self):
  req,review=self.preview()
  with self.assertRaises(WorkspaceConflict):self.dst.mutate(req|{'action':'commit','preview_digest':'a'*64})
  d,_=self.dst.workspace._load();self.dst.workspace._save(d) # even empty persisted state is not pristine
  original=self.dst.workspace.path.read_bytes()
  with self.assertRaises(WorkspaceConflict):self.dst.mutate(req|{'action':'commit','preview_digest':review['preview_digest']})
  self.assertEqual(self.dst.workspace.path.read_bytes(),original);self.assertFalse(self.dst.watches.path.exists())
 def test_valid_orphan_watch_is_counted_after_saved_item_removal(self):
  p=json.loads(self.backup)['payload'];p['workspaces']['boards'][0]['items']=[]
  self.assertEqual(self.preview(backup=json.dumps(envelope(p)))[1]['orphan_watch_count'],1)
  self.commit(backup=json.dumps(envelope(p)));self.assertEqual(self.dst.watches.view()['watches'][0]['evaluation']['state'],'crossed')
 def test_second_write_injected_error_rolls_back(self):
  req,review=self.preview()
  def fail(path,body):
   if path==self.dst.watches.path:raise OSError('injected')
   return durable_write(path,body)
  with patch('skillspulse.recovery.durable_write',side_effect=fail),self.assertRaises(WorkspaceUnavailable):
   self.dst.mutate(req|{'action':'commit','preview_digest':review['preview_digest']})
  self.assertFalse(self.dst.journal.exists());self.assertFalse(any(x.exists() for x in self.dst.targets));self.assertTrue(self.dst.view()['empty_target'])
  self.commit()
 def test_crash_journal_restart_rollback_and_unexpected_file_fail_closed(self):
  p=validate_backup(json.loads(self.backup));values=(canonical(p['workspaces']|{'revision':1,'migration':None}),canonical({'format':'skillspulse-watch','version':1,'revision':1,'rules':p['watches']}))
  durable_write(self.dst.journal,canonical(self.dst._journal_body(values)));durable_write(self.dst.workspace.path,values[0])
  with self.assertRaises(WorkspaceUnavailable):self.dst.workspace.view()
  with self.assertRaises(WorkspaceUnavailable):self.dst.watches.view()
  recovered=self.service('dst');recovered.startup();self.assertTrue(recovered.view()['empty_target']);self.assertFalse(recovered.journal.exists())
  durable_write(self.dst.journal,canonical(self.dst._journal_body(values)));durable_write(self.dst.workspace.path,b'foreign state')
  blocked=self.service('dst')
  with self.assertRaises(WorkspaceUnavailable):blocked.startup()
  self.assertEqual(blocked.workspace.path.read_bytes(),b'foreign state');self.assertTrue(blocked.journal.exists())
 def test_symlink_after_interrupted_restore_preserves_external_file(self):
  import os
  if os.name=='nt':self.skipTest('symlink creation requires platform privileges')
  p=validate_backup(json.loads(self.backup));values=(canonical(p['workspaces']|{'revision':1,'migration':None}),canonical({'format':'skillspulse-watch','version':1,'revision':1,'rules':p['watches']}))
  durable_write(self.dst.journal,canonical(self.dst._journal_body(values)))
  unrelated=self.root/'unrelated.json';unrelated.write_bytes(b'never touch')
  self.dst.workspace.path.symlink_to(unrelated)
  recovered=self.service('dst');self.assertEqual(recovered.journal,self.dst.journal)
  with self.assertRaises(WorkspaceUnavailable):recovered.startup()
  self.assertEqual(unrelated.read_bytes(),b'never touch');self.assertTrue(recovered.workspace.path.is_symlink());self.assertTrue(recovered.journal.exists())
 def test_legacy_never_overwritten_and_other_formats_preserved(self):
  d={'format':'skillspulse-workspace','version':1,'revision':1,'items':[self.item]};durable_write(self.dst.workspace.legacy_path,canonical(d));self.assertFalse(self.dst.view()['empty_target'])
  with self.assertRaises(WorkspaceConflict):self.preview()
  self.assertEqual(self.dst.workspace.legacy_path.read_bytes(),canonical(d))
  w=self.src.workspace.view();self.assertIn(b'skillspulse-workspaces',self.src.workspace.export('json-all',w['revision']))
  wt=self.src.watches.view();self.assertIn(b'crossed',self.src.watches.export(wt['revision'],wt['display_digest']))
 def test_http_authorization_preview_commit_and_download(self):
  sp=self.root/'http';sp.mkdir();server=create_server(self.db,port=0,workspace_path=sp/'boards.json',watch_path=sp/'watch.json')
  worker=threading.Thread(target=server.serve_forever);worker.start();base='http://127.0.0.1:'+str(server.server_port);header='X-SkillsPulse-Recovery-CSRF'
  def request(path,body=None,token=None,code=200,origin=None):
   headers={}
   if body is not None:headers['Content-Type']='application/json'
   if token is not None:headers[header]=token
   if origin is not None:headers['Origin']=origin
   req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers=headers)
   try:
    with urllib.request.urlopen(req,timeout=10) as r:self.assertEqual(r.status,code);return r.read()
   except urllib.error.HTTPError as e:self.assertEqual(e.code,code);return e.read()
  try:
   v=json.loads(request('/api/recovery'));token=v['csrf'];req={'action':'preview','backup_text':self.backup,'display_digest':v['display_digest']}
   request('/api/recovery',req,'bad',403);request('/api/recovery',req,token,403,'https://outside.invalid')
   result=json.loads(request('/api/recovery',req,token));self.assertEqual(result['item_count'],1);self.assertFalse((sp/'boards.json').exists())
   final=json.loads(request('/api/recovery',req|{'action':'commit','preview_digest':result['preview_digest']},token));self.assertTrue(final['restored'])
   request('/api/recovery/export?format=json&digest='+v['display_digest'],token=token,code=409)
   query=urllib.parse.urlencode({'format':'json','digest':final['display_digest']});request('/api/recovery/export?'+query,code=403)
   self.assertEqual(request('/api/recovery/export?'+query,token=token).decode(),self.backup)
   self.assertIn(b'crossed',request('/api/recovery/export?format=html&digest='+final['display_digest'],token=token))
  finally:server.shutdown();worker.join();server.server_close()
if __name__=='__main__':unittest.main()
