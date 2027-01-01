"""Real HTTP, package allowlist and immutable reference tests; disposable public-data copies."""
import csv,hashlib,io,json,os,shutil,sqlite3,tempfile,threading,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode
from skillspulse.server import create_server
from skillspulse import census_occupation as ce
from skillspulse.occupation_service import NAME,RAW_NAME
from tools.package_windows import copy_census_reference
ROOT=Path(__file__).resolve().parents[1]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

class ProfileHTTP(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.p=Path(self.temp.name);self.db=self.p/'skillspulse.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',self.db)
        self.reference=self.p/NAME;shutil.copy2(ROOT/'data'/NAME,self.reference)
        self.quarter_sha=sha(self.db);self.census_sha=sha(self.reference);self.server=None
    def tearDown(self):
        if self.server:self.server.shutdown();self.server.server_close();self.thread.join()
        self.assertEqual(sha(self.db),self.quarter_sha)
        self.temp.cleanup()
    def start(self):
        self.server=create_server(self.db,port=0,workspace_path=self.p/'boards.json',watch_path=self.p/'watch.json',freshness_path=self.p/'fresh.json',preferences_path=self.p/'prefs.json')
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start();self.url='http://127.0.0.1:'+str(self.server.server_address[1])
    def get(self,path,params=None,headers=None):
        q='?'+urlencode(params) if params else ''
        req=Request(self.url+path+q,headers=headers or {})
        try:
            with urlopen(req,timeout=10) as r:return r.status,r.read(),r.headers
        except HTTPError as e:return e.code,e.read(),e.headers
    def obj(self,path,params=None):
        code,body,_=self.get(path,params);self.assertEqual(code,200,body);return json.loads(body)
    def test_exact_profile_and_compare_digest_exports(self):
        self.start();catalog=self.obj('/api/occupation/catalog');self.assertEqual(catalog['coverage'],ce.COVERAGE);self.assertEqual(catalog['logical_sha256'],ce.LOGICAL_SHA)
        self.assertEqual(len(catalog['regions']),17);self.assertEqual(len(catalog['occupations']),358)
        args={'region':'Waikato Region','occupation':'2613'};row=self.obj('/api/occupation/profile',args);self.assertEqual(row['value'],2286);self.assertEqual(row['reference_date'],'2023-03-07');self.assertEqual(row['source']['sha256'],ce.SOURCE_SHA)
        q={'mode':'occupation_across_regions','fixed':'2613','selected':'Waikato Region,Total New Zealand'}
        comparison=self.obj('/api/occupation/compare',q);self.assertEqual([x['value'] for x in comparison['rows']],[2286,38946]);self.assertEqual(comparison['coverage']['numeric_count'],2)
        for kind,args,result,values in [('profile',args,row,['2286']),('compare',q,comparison,['2286','38946'])]:
            code,body,h=self.get('/api/occupation/'+kind+'-csv',args|{'digest':result['evidence_digest']});self.assertEqual(code,200);self.assertIn('attachment',h['Content-Disposition'])
            rows=list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))));self.assertEqual([x['value'] for x in rows],values);self.assertTrue(all(x['reference_date']=='2023-03-07' and x['source_sha256']==ce.SOURCE_SHA and x['snapshot_logical_sha256']==ce.LOGICAL_SHA and x['display_sha256']==result['evidence_digest'] for x in rows))
            self.assertEqual(self.get('/api/occupation/'+kind+'-csv',args|{'digest':'0'*64})[0],409)
        within=self.obj('/api/occupation/compare',{'mode':'region_across_occupations','fixed':'Waikato Region','selected':'2613,2544'})
        self.assertEqual([x['value'] for x in within['rows']],[2286,4575])
        self.assertEqual(sha(self.reference),self.census_sha)
        self.assertFalse((self.p/'boards.json').exists());self.assertFalse((self.p/'watch.json').exists())
        quality=self.obj('/api/quality');self.assertEqual((quality['series'],quality['observations'],quality['missing']),(576,37081,2839))
    def test_real_confidential_and_invalid_or_hostile_requests(self):
        self.start()
        with sqlite3.connect(self.reference) as con:region,occupation=con.execute("SELECT region_code,occupation_code FROM profile WHERE status='confidential' LIMIT 1").fetchone()
        args={'region':region,'occupation':occupation};r=self.obj('/api/occupation/profile',args)
        self.assertIsNone(r['value']);self.assertEqual(r['raw_value'],'');self.assertEqual(r['status'],'confidential')
        code,body,_=self.get('/api/occupation/profile-csv',args|{'digest':r['evidence_digest']});self.assertEqual(code,200)
        exported=list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))[0];self.assertEqual(exported['value'],'');self.assertEqual(exported['status'],'confidential')
        for bad in [{'region':'../private','occupation':'2613'},{'region':'Waikato Region','occupation':'2613 OR 1=1'},{'region':'Waikato Region','occupation':'111111'},{'region':'Waikato Region','occupation':'2613','period':'2026-Q3'}]:
            self.assertEqual(self.get('/api/occupation/profile',bad)[0],400)
        self.assertEqual(self.get('/api/occupation/catalog',{'private':'anything'})[0],400)
        self.assertEqual(self.get('/api/occupation/compare',{'mode':'occupation_across_regions','fixed':'2613','selected':'Waikato Region,Waikato Region'})[0],400)
        self.assertEqual(self.get('/api/occupation/compare',{'mode':'unknown','fixed':'2613','selected':'Waikato Region,Auckland Region'})[0],400)
        self.assertEqual(self.get('/api/occupation/profile',args,{'Origin':'https://outside.example'})[0],403)
        self.assertEqual(self.get('/api/occupation/profile',args,{'Host':'outside.example'})[0],400)
        self.assertEqual(self.get('/data/census-occupation.sqlite3')[0],404)
    def test_reference_absent_stays_unavailable_until_restart(self):
        self.reference.unlink();self.start();self.assertEqual(self.get('/api/occupation/catalog')[0],503)
        self.assertFalse(self.reference.exists());shutil.copy2(ROOT/'data'/NAME,self.reference);self.assertEqual(self.get('/api/occupation/catalog')[0],503)
        self.assertEqual(self.obj('/api/overview')[0]['value'],5.7)
    def test_tamper_before_start_fails_closed_independent_quarterly(self):
        with sqlite3.connect(self.reference) as con:con.execute("UPDATE profile SET value=9999 WHERE region_code='Waikato Region' AND occupation_code='2613'")
        self.start();self.assertEqual(self.get('/api/occupation/catalog')[0],503);self.assertEqual(self.obj('/api/overview')[0]['value'],5.7)
    def test_reference_change_after_ready_invalidates_only_reference(self):
        self.start();args={'region':'Waikato Region','occupation':'2613'};profile=self.obj('/api/occupation/profile',args)
        with sqlite3.connect(self.reference) as con:con.execute("UPDATE profile SET value=9999 WHERE region_code='Waikato Region' AND occupation_code='2613'")
        self.assertEqual(self.get('/api/occupation/catalog')[0],503);self.assertEqual(self.get('/api/occupation/profile',args)[0],503)
        self.assertEqual(self.get('/api/occupation/profile-csv',args|{'digest':profile['evidence_digest']})[0],503)
        self.assertEqual(self.obj('/api/overview')[0]['value'],5.7)

class CensusPackage(unittest.TestCase):
    def test_new_reference_positive_allowlist_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/'src';dest=p/'dest';src.mkdir();dest.mkdir();(src/'reference').mkdir();shutil.copy2(ROOT/'data'/NAME,src/NAME);shutil.copy2(ROOT/'data'/'reference'/RAW_NAME,src/'reference'/RAW_NAME)
            (src/'reference'/'unreviewed.csv').write_text('synthetic extra,not approved');(src/'watch-v1.json').write_text('synthetic local watch')
            result=copy_census_reference(src,dest);self.assertEqual(result['coverage'],ce.COVERAGE);self.assertEqual({x.name for x in dest.iterdir()},{NAME,'reference'});self.assertEqual({x.name for x in (dest/'reference').iterdir()},{RAW_NAME})
            self.assertEqual(sha(dest/NAME),sha(src/NAME));self.assertEqual(sha(dest/'reference'/RAW_NAME),ce.SOURCE_SHA)
            bad=p/'bad';bad.mkdir();(src/'reference'/RAW_NAME).write_bytes(b'tampered')
            with self.assertRaises(ValueError):copy_census_reference(src,bad)
            self.assertFalse((bad/NAME).exists());self.assertFalse((bad/'reference').exists())

if __name__=='__main__':unittest.main()
