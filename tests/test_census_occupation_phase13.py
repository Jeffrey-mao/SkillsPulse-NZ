"""Pinned source bytes and separate 2023 Census occupation logical snapshot."""
import csv,hashlib,io,json,shutil,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from skillspulse import census_occupation as c
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/'data/reference/figure-nz-census-occupation-region-sex-2023.csv'
DB=ROOT/'data/census-occupation.sqlite3'
class CensusOccupationTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_exact_independent_raw_reconciliation_and_catalog(self):
  source=RAW.read_bytes();self.assertEqual(len(source),7026737);self.assertEqual(hashlib.sha256(source).hexdigest(),c.SOURCE_SHA)
  all_rows=list(csv.DictReader(io.StringIO(source.decode('utf-8-sig'))));self.assertEqual(len(all_rows),38880)
  selected={(r['Region Code'],r['Occupation Code']):(int(r['Value']) if r['Value'] else None,r['Value'],'confidential' if r['Null Reason']=='confidential' else 'published',r['Region'],r['Occupation']) for r in all_rows if r['Sex']=='Total' and r['Unit']=='Count' and len(r['Occupation Code'])==4 and r['Occupation Code'].isdigit() and r['Region Code']!='Area Outside Region'}
  self.assertEqual(len(selected),6086)
  with sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True) as con:
   stored={(rc,oc):(value,raw,status,rl,ol) for rc,rl,oc,ol,value,raw,status in con.execute('SELECT region_code,region_label,occupation_code,occupation_label,value,raw_value,status FROM profile')}
  self.assertEqual(stored,selected)
  info=c.reconcile(DB,RAW);self.assertEqual(info['coverage'],{'record_count':6086,'numeric_count':5795,'missing_count':291,'region_count':17,'occupation_count':358});self.assertEqual(info['logical_sha256'],c.LOGICAL_SHA)
  cat=c.catalog(DB);self.assertEqual(len(cat['regions']),17);self.assertEqual(len(cat['occupations']),358);self.assertEqual(cat['source']['reference_date'],'2023-03-07');self.assertIsNone(cat['source']['publication_date'])
  self.assertNotIn('Area Outside Region',[r['code'] for r in cat['regions']]);self.assertFalse(any(o['code'].startswith('TOTAL') for o in cat['occupations']))
 def test_real_profiles_same_source_confidential_and_zero(self):
  for region,occupation,n in [('Waikato Region','2613',2286),('Waikato Region','2544',4575),('Total New Zealand','2613',38946)]:
   p=c.profile(DB,region,occupation);self.assertEqual(p['value'],n);self.assertEqual(p['raw_value'],str(n));self.assertEqual(p['status'],'published');self.assertEqual(p['reference_date'],'2023-03-07');self.assertNotIn('quarter',p)
   self.assertEqual(p['evidence_digest'],c.digest({k:v for k,v in p.items() if k!='evidence_digest'}))
  rows=c.raw_records(RAW)
  raw=next(x for x in rows if x[4] is None);p=c.profile(DB,raw[0],raw[2]);self.assertIsNone(p['value']);self.assertEqual(p['raw_value'],'');self.assertEqual(p['status'],'confidential')
  # No literal zero exists in the released Total-sex Count subset. A zero shown for one of its confidential cells would be false.
  self.assertFalse(any(r[4]==0 for r in rows))
 def test_comparison_contract_same_scope_and_no_aggregation(self):
  a=c.compare(DB,'occupation_across_regions','2613',['Waikato Region','Total New Zealand']);self.assertEqual([r['value'] for r in a['rows']],[2286,38946]);self.assertEqual(a['coverage'],{'selected_count':2,'numeric_count':2,'missing_count':0});self.assertIn('do not sum',a['warning_en']);self.assertNotIn('total',a)
  b=c.compare(DB,'region_across_occupations','Waikato Region',['2613','2544']);self.assertEqual([r['value'] for r in b['rows']],[2286,4575]);self.assertNotEqual(a['evidence_digest'],b['evidence_digest'])
  self.assertEqual(a['evidence_digest'],c.digest({k:v for k,v in a.items() if k!='evidence_digest'}))
  for mode,fixed,selected in [('bad','2613',['Waikato Region','Auckland Region']),('occupation_across_regions','2613',['Waikato Region','Waikato Region']),('region_across_occupations','Waikato Region',['TOTAL','2613']),('occupation_across_regions','2613',['Area Outside Region','Waikato Region'])]:
   with self.assertRaises(ValueError):c.compare(DB,mode,fixed,selected)
  with self.assertRaises(ValueError):c.profile(DB,'Waikato Region',"2613'--")
  with self.assertRaises(LookupError):c.profile(DB,'Waikato Region','1119')
 def test_source_tamper_and_no_overwrite(self):
  raw=self.root/'raw.csv';shutil.copyfile(RAW,raw);b=raw.read_bytes();raw.write_bytes(b[:-1]+b'x')
  with self.assertRaises(ValueError):c.raw_records(raw)
  destination=self.root/'profile.sqlite3';destination.write_bytes(b'existing')
  with self.assertRaises(FileExistsError):c.build(RAW,destination)
  self.assertEqual(destination.read_bytes(),b'existing')
  with self.assertRaises(FileExistsError):c.download(raw)
 def test_db_rows_metadata_schema_tamper_fail_closed(self):
  for name,statement in [('rows',"UPDATE profile SET value=9999 WHERE region_code='Waikato Region' AND occupation_code='2613'"),('meta',"UPDATE meta SET document='{}'"),('schema','CREATE TABLE unexpected (x TEXT)')]:
   db=self.root/(name+'.sqlite3');shutil.copyfile(DB,db)
   with sqlite3.connect(db) as con:con.execute(statement)
   prior=db.read_bytes()
   for f in (c.snapshot_info,c.catalog):
    with self.assertRaises(ValueError):f(db)
   self.assertEqual(db.read_bytes(),prior)
 def test_new_build_verifies_and_reproducible_logical_receipt(self):
  path=self.root/'new.sqlite3';result=c.build(RAW,path);self.assertEqual(result['logical_sha256'],c.LOGICAL_SHA);self.assertEqual(c.reconcile(path,RAW),c.snapshot_info(DB))
  prior=path.read_bytes()
  with self.assertRaises(FileExistsError):c.build(RAW,path)
  self.assertEqual(path.read_bytes(),prior)
 def test_explicit_download_checks_exact_url_and_hash_before_write(self):
  class Response(io.BytesIO):
   status=200
   class headers:
    @staticmethod
    def get_content_type():return 'text/csv'
   def geturl(self):return c.SOURCE['download_url']
  target=self.root/'source.csv'
  with patch('skillspulse.census_occupation.urllib.request.build_opener') as call:
   call.return_value.open.return_value=Response(RAW.read_bytes());self.assertTrue(c.download(target)['downloaded']);self.assertEqual(call.return_value.open.call_args[0][0],c.SOURCE['download_url'])
  self.assertEqual(target.read_bytes(),RAW.read_bytes())
  bad=self.root/'bad.csv'
  with patch('skillspulse.census_occupation.urllib.request.build_opener') as call:
   call.return_value.open.return_value=Response(b'not the source')
   with self.assertRaises(ValueError):c.download(bad)
  self.assertFalse(bad.exists())
  with self.assertRaises(ValueError):c._PinnedDownload().redirect_request(None,None,302,'redirect',{},'https://outside.example/data')
if __name__=='__main__':unittest.main()
