"""Returning review: exact original evidence and explicit non-published suppression fixture."""
import hashlib,json,shutil,sqlite3,tempfile,unittest
from pathlib import Path
from skillspulse.db import list_releases
from skillspulse.watch import WatchCatalog
from skillspulse.workspace import make_item

ROOT=Path(__file__).resolve().parents[1]
class WeeklyWatchReview(unittest.TestCase):
 def test_original_data_and_exact_inclusive_threshold_export(self):
  db=ROOT/'data/skillspulse.sqlite3';before=hashlib.sha256(db.read_bytes()).hexdigest()
  with tempfile.TemporaryDirectory() as d:
   rid=next(r['id'] for r in list_releases(db) if r['dataset']=='stats-lms')
   refs=[make_item(db,{'kind':'observation','release':rid,'series':['HLFQ.S1F3S'],'period':p})|{'verified':True} for p in ('2025-Q3','2026-Q3')]
   board={'revision':0,'active_id':'a'*32,'items':refs,'migration_required':False}
   path=Path(d)/'watch.json';cat=WatchCatalog(db,path,lambda:board)
   self.assertFalse(path.exists());self.assertEqual(cat.view()['watches'],[]);self.assertFalse(path.exists())
   for n,(item,op,value,state) in enumerate([(refs[0],'at_or_above',5.7,'crossed'),(refs[0],'at_or_below',5.3,'not_met'),(refs[1],'at_or_above',5.7,'no_newer')]):
    view=cat.mutate({'action':'create','revision':n,'board_revision':0,'board_id':'a'*32,'item_id':item['id'],'operator':op,'threshold':value})
    self.assertEqual(view['watches'][-1]['evaluation']['state'],state)
   saved=path.read_bytes();reopened=WatchCatalog(db,path,lambda:board).view();self.assertEqual(reopened['display_digest'],view['display_digest']);self.assertEqual(path.read_bytes(),saved)
   exported=cat.export(view['revision'],view['display_digest']).decode()
   for term in ('Exact baseline release: '+rid,'series: HLFQ.S1F3S','Measurement: Unemployment rate · Seasonally adjusted · Percent rate','Rule created UTC:','2025-Q3','2026-Q3','2026-11-04','5.3','5.7','No later comparable quarter','does not establish'):
    self.assertIn(term,exported)
  self.assertEqual(hashlib.sha256(db.read_bytes()).hexdigest(),before)
 def test_synthetic_suppression_not_older_numeric_substitution(self):
  src=ROOT/'data/skillspulse.sqlite3';before=hashlib.sha256(src.read_bytes()).hexdigest()
  with tempfile.TemporaryDirectory() as d:
   # Explicitly synthetic private test DB only: this is NOT a published release.
   p=Path(d);db=p/'synthetic.sqlite3';shutil.copy2(src,db)
   rid=next(r['id'] for r in list_releases(db) if r['dataset']=='stats-lms')
   with sqlite3.connect(db) as c:
    result=c.execute("update observations set value=NULL,status='SUPPRESSED',raw='TEST_ONLY' where release_id=? and series_id='HLFQ.S1F3S' and period='2026-Q3'",(rid,));self.assertEqual(result.rowcount,1)
   item=make_item(db,{'kind':'observation','release':rid,'series':['HLFQ.S1F3S'],'period':'2025-Q3'})|{'verified':True}
   board={'revision':0,'active_id':'a'*32,'items':[item],'migration_required':False}
   cat=WatchCatalog(db,p/'watch.json',lambda:board);view=cat.mutate({'action':'create','revision':0,'board_revision':0,'board_id':'a'*32,'item_id':item['id'],'operator':'at_or_above','threshold':5.5})
   e=view['watches'][0]['evaluation'];self.assertEqual(e['state'],'latest_missing');self.assertEqual(e['baseline']['value'],5.3);self.assertEqual(e['latest']['period'],'2026-Q3');self.assertIsNone(e['latest']['value']);self.assertEqual(e['latest']['status'],'SUPPRESSED')
   report=cat.export(view['revision'],view['display_digest']).decode();self.assertIn('Unavailable Percent rate · SUPPRESSED',report);self.assertNotIn('5.7 Percent rate',report);self.assertNotIn('Status: crossed',report)
  self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(),before)
if __name__=='__main__':unittest.main()
