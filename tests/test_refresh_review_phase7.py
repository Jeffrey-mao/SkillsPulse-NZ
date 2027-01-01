"""Operational review/activation/rollback acceptance. Public source DB only; no user state."""
import json,shutil,tempfile,unittest,hashlib,sqlite3,os
from pathlib import Path
from skillspulse.review import prepare_review,activate_reviewed,rollback_reviewed,diff_snapshots,reconcile_known_subset
from skillspulse.refresh import stage,deep_reconcile,activate
from skillspulse.server import create_server
from skillspulse.db import connect
from skillspulse.leases import LeaseBusy
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3';RAW=ROOT/'data/raw'
class Review(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name);self.db=self.p/'current.sqlite3';self.candidate=self.p/'candidate.sqlite3';shutil.copy2(DB,self.db);shutil.copy2(DB,self.candidate)
 def tearDown(self):self.tmp.cleanup()
 def test_real_review_exact_approval_and_activation_preserve_backup(self):
  before=self.db.read_bytes();candidate=self.candidate.read_bytes();review=prepare_review(self.db,self.candidate,RAW,'activate');self.assertTrue(review['review']['allowed']);self.assertEqual(review['review']['diff']['changed_cells'],0);self.assertEqual(review['review']['current_sha256'],hashlib.sha256(before).hexdigest());self.assertEqual(review['review']['candidate_sha256'],hashlib.sha256(candidate).hexdigest());self.assertEqual(self.db.read_bytes(),before);self.assertEqual(self.candidate.read_bytes(),candidate)
  b=self.p/'before.sqlite3'
  with self.assertRaises(ValueError):activate(self.db,self.candidate,RAW,b)
  self.assertFalse(b.exists());r=activate_reviewed(self.db,self.candidate,RAW,b,review);self.assertTrue(r['activated']);self.assertEqual(b.read_bytes(),before);self.assertEqual(self.db.read_bytes(),candidate);self.assertFalse(self.candidate.exists());self.assertEqual(sum(x['observations'] for x in deep_reconcile(self.db,RAW)),37081)
 def test_receipt_tamper_and_stale_candidate_fail_without_write(self):
  before=self.db.read_bytes();review=prepare_review(self.db,self.candidate,RAW,'activate');tampered=json.loads(json.dumps(review));tampered['review']['current_sha256']='0'*64;b=self.p/'before.sqlite3'
  with self.assertRaises(ValueError):activate_reviewed(self.db,self.candidate,RAW,b,tampered)
  self.assertFalse(b.exists());self.assertEqual(self.db.read_bytes(),before)
  with connect(self.candidate) as c:
   with c:c.execute("UPDATE observations SET value=7.1 WHERE series_id='HLFQ.S1F3S' AND period='2026-Q3'")
  with self.assertRaises(ValueError):activate_reviewed(self.db,self.candidate,RAW,b,review)
  self.assertFalse(b.exists());self.assertEqual(self.db.read_bytes(),before);self.assertTrue(self.candidate.exists())
 def test_rollback_known_good_preserves_unreadable_current_and_source(self):
  old=b'not-a-database, preserve for diagnosis';self.db.write_bytes(old);source=self.candidate.read_bytes();review=prepare_review(self.db,self.candidate,RAW,'rollback');self.assertTrue(review['review']['allowed']);self.assertFalse(review['review']['current_readable']);self.assertIsNone(review['review']['diff']);preserve=self.p/'damaged-preserved.sqlite3';r=rollback_reviewed(self.db,self.candidate,RAW,preserve,review);self.assertTrue(r['rolled_back']);self.assertEqual(preserve.read_bytes(),old);self.assertEqual(self.candidate.read_bytes(),source);self.assertEqual(self.db.read_bytes(),source);self.assertEqual(sum(x['observations'] for x in deep_reconcile(self.db,RAW)),37081)
 def test_rollback_older_reviewed_subset_warns_and_preserves_current(self):
  # Build a separate synthetic older selection of unchanged actual official data, not a new release.
  before=self.db.read_bytes()
  with connect(self.candidate) as c:
   with c:
    rid=c.execute("SELECT id FROM releases WHERE dataset='mbie-historical-skill'").fetchone()[0]
    c.execute('DELETE FROM active WHERE release_id=?',(rid,));c.execute('DELETE FROM observations WHERE release_id=?',(rid,));c.execute('DELETE FROM series WHERE release_id=?',(rid,));c.execute('DELETE FROM releases WHERE id=?',(rid,))
  source=self.candidate.read_bytes();review=prepare_review(self.db,self.candidate,RAW,'rollback');self.assertTrue(review['review']['allowed']);self.assertGreater(review['review']['diff']['discarded_history_cells'],0);self.assertIn('may become unverified',' '.join(review['review']['warnings']));preserve=self.p/'all-history.sqlite3';rollback_reviewed(self.db,self.candidate,RAW,preserve,review);self.assertEqual(preserve.read_bytes(),before);self.assertEqual(self.db.read_bytes(),source);self.assertEqual(self.candidate.read_bytes(),source);self.assertEqual(len(reconcile_known_subset(self.db,RAW)),6)
  with self.assertRaises(ValueError):deep_reconcile(self.db,RAW)
 def test_hardlink_alias_cannot_be_reviewed_as_distinct_candidate(self):
  alias=self.p/'alias.sqlite3';os.link(self.db,alias);before=self.db.read_bytes()
  with self.assertRaises(ValueError):prepare_review(self.db,alias,RAW,'activate')
  self.assertEqual(alias.read_bytes(),before);self.assertEqual(self.db.read_bytes(),before)
 def test_real_live_db_lease_refuses_review_and_activation(self):
  review=prepare_review(self.db,self.candidate,RAW,'activate');server=create_server(self.db,port=0,workspace_path=self.p/'temp.json');b=self.p/'before.sqlite3';before=self.db.read_bytes()
  try:
   with self.assertRaises(LeaseBusy):prepare_review(self.db,self.candidate,RAW,'activate')
   with self.assertRaises(LeaseBusy):activate_reviewed(self.db,self.candidate,RAW,b,review)
   self.assertFalse(b.exists());self.assertEqual(self.db.read_bytes(),before)
  finally:server.server_close()
 def test_diff_distinguishes_actual_metadata_and_suppression_changes(self):
  # Synthetic in-memory release maps, no real new observation.
  old={'active':{'demo':'r1'},'releases':{'r1':{'dataset':'demo','series':{'s':{'metric':'Rate','unit':'Percent rate','group':'Region','adjustment':'Actual','label':'A','dimensions':{},'caveat':''}},'cells':{('s','2026-Q1'):(5.0,'F','5'),('s','2026-Q2'):(None,'C','')}}}}
  new={'active':{'demo':'r2'},'releases':{'r1':old['releases']['r1'],'r2':{'dataset':'demo','series':old['releases']['r1']['series'],'cells':{('s','2026-Q1'):(6.0,'R','6'),('s','2026-Q2'):(7.0,'F','7'),('s','2026-Q3'):(8.0,'F','8')}}}}
  d=diff_snapshots(old,new);self.assertEqual(d['added_release_ids'],['r2']);self.assertEqual(d['removed_release_ids'],[]);v=d['active_changes'][0];self.assertEqual(v['revised_numeric_cells'],1);self.assertEqual(v['missing_to_value'],1);self.assertEqual(v['added_cells'],1);self.assertEqual(v['removed_cells'],0);self.assertEqual(d['discarded_history_cells'],0)
if __name__=='__main__':unittest.main()
