import unittest,tempfile,hashlib,sqlite3
from pathlib import Path
from skillspulse.db import *
class TestDB(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory();self.path=Path(self.dir.name)/'test.db'
        self.meta=dict(dataset='fixture',title='SYNTHETIC fixture only',published='2026-12-01',retrieved='2026-12-31',source_url='https://example.invalid',download_url='https://example.invalid/test.csv',attribution='fixture',licence_url='https://example.invalid/licence',sha256=hashlib.sha256(b'fixture').hexdigest(),filename='fixture.csv',bytes=7,notes='not actual official data')
        self.series=[Series('one','Synthetic metric','test','Count','Actual',{},'fixture')]
        self.obs=[Observation('one','2025-Q3',10,'','10'),Observation('one','2026-Q3',None,'suppressed','S')]
    def tearDown(self):self.dir.cleanup()
    def test_identity_and_idempotence(self):
        a=import_release(self.path,self.meta,self.series,self.obs);b=import_release(self.path,self.meta,self.series,self.obs)
        self.assertEqual(a['release_id'],b['release_id']);self.assertTrue(b['idempotent']);self.assertEqual(len(list_releases(self.path)),1);self.assertEqual(trend(self.path,a['release_id'],'one')['observations'][1]['value'],None)
    def test_revisions_preserved(self):
        a=import_release(self.path,self.meta,self.series,self.obs);self.meta['sha256']=hashlib.sha256(b'fixture2').hexdigest();b=import_release(self.path,self.meta,self.series,[Observation('one','2025-Q3',11,'R','11')]);self.assertEqual(len(list_releases(self.path)),2);self.assertEqual(trend(self.path,a['release_id'],'one')['observations'][0]['value'],10);self.assertEqual(trend(self.path,b['release_id'],'one')['observations'][0]['value'],11)
    def test_invalid_and_duplicate_reject(self):
        for obs in [self.obs+self.obs,[Observation('one','2026-Q5',1,'','1')],[Observation('one','2026-Q1',None,'','')],[Observation('one','2026-Q1',-1,'','-1')]]:
            with self.assertRaises(ValueError):import_release(self.path,self.meta,self.series,obs)
        self.assertFalse(self.path.exists())
    def test_unknown_and_sql_injection(self):
        a=import_release(self.path,self.meta,self.series,self.obs)
        with self.assertRaises(LookupError):trend(self.path,a['release_id'],"one' OR 1=1--")
        self.assertEqual(len(catalog(self.path,a['release_id'])),1)
if __name__=='__main__':unittest.main()
