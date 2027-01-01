"""Exact stopped-target metadata, chronology and unavailable coverage with no private path leakage."""
import hashlib,json,os,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from skillspulse.maintenance import Maintenance
from skillspulse.leases import FileLease,db_lease_path
ROOT=Path(__file__).resolve().parents[1]
class MaintenanceReviewState(unittest.TestCase):
 def test_readable_current_metadata_and_chronological_options(self):
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'SKILLSPULSE_STATE_DIR':str(Path(d)/'state')}):
   p=Path(d);db=p/'local-target.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);safe=hashlib.sha256(db.read_bytes()).hexdigest();m=Maintenance(db,ROOT/'data/raw')
   earlier='e'*24;later='1'*24
   for n,i in enumerate((earlier,later)):
    f=m._file(i,'candidate');shutil.copy2(db,f);os.utime(f,ns=(1700000000000000000+n,1700000000000000000+n))
   r=m.status();self.assertFalse(r['target_busy']);self.assertTrue(r['current_readable']);self.assertEqual(r['current_snapshot'],{'active_releases':7,'latest_publication_date':'2026-12-08','latest_included_period':'2026-Q3'});self.assertEqual(r['target_sha256'],safe);self.assertEqual([x['id'] for x in r['candidates']],[earlier,later]);self.assertEqual([x['period'] for x in r['calendar']],['2026-Q4']*3);self.assertNotIn(d,json.dumps(r));self.assertFalse(r['automatic_activation'])
   with FileLease(db_lease_path(db)):
    busy=m.status();self.assertTrue(busy['target_busy']);self.assertIsNone(busy['current_snapshot']);self.assertIsNone(busy['current_readable']);self.assertIsNone(busy['target_sha256'])
   self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(),safe)
 def test_corrupt_copy_no_invented_coverage(self):
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'SKILLSPULSE_STATE_DIR':str(Path(d)/'state')}):
   p=Path(d);db=p/'damaged.sqlite3';db.write_bytes(b'synthetic unreadable fixture');m=Maintenance(db,ROOT/'data/raw')
   r=m.status();self.assertFalse(r['target_busy']);self.assertFalse(r['current_readable']);self.assertIsNone(r['current_snapshot']);self.assertEqual(r['target_sha256'],hashlib.sha256(b'synthetic unreadable fixture').hexdigest());self.assertFalse(r['automatic_activation']);self.assertEqual(db.read_bytes(),b'synthetic unreadable fixture')
if __name__=='__main__':unittest.main()
