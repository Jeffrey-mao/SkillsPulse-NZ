"""Portable data allowlist must not include operational backups, receipts or state."""
import shutil,tempfile,unittest
from pathlib import Path
from tools.package_windows import copy_reviewed_data
ROOT=Path(__file__).resolve().parents[1]
class PackageData(unittest.TestCase):
 def test_verified_public_snapshot_only_without_any_operational_files(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);src=p/'data';shutil.copytree(ROOT/'data',src);(src/'prior.sqlite3').write_text('DISPOSABLE TEST BACKUP');(src/'rollback-review.json').write_text('DISPOSABLE TEST RECEIPT');(src/'workspaces-v2.json').write_text('SYNTHETIC LOCAL STATE');(src/'watch-v1.json').write_text('SYNTHETIC WATCH');(src/'preferences-v1.json').write_text('SYNTHETIC PREFERENCES');(src/'.skillspulse-recovery-fixture.json').write_text('SYNTHETIC JOURNAL');(src/'raw'/'unreviewed-new.csv').write_text('UNREVIEWED');(src/'.maintenance-fixture').mkdir();(src/'.maintenance-fixture'/'receipt.json').write_text('SYNTHETIC REVIEW');(src/'.maintenance-fixture-backup-a.sqlite3').write_text('SYNTHETIC BACKUP');dest=p/'out';result=copy_reviewed_data(src,dest);self.assertEqual(result['observations'],37081);self.assertEqual(len(list((dest/'raw').glob('*'))),7);self.assertTrue((dest/'skillspulse.sqlite3').is_file());self.assertEqual({p.name for p in dest.iterdir()},{'skillspulse.sqlite3','raw'});self.assertEqual((src/'prior.sqlite3').read_text(),'DISPOSABLE TEST BACKUP');self.assertFalse((dest/'raw'/'unreviewed-new.csv').exists())
