import unittest,tempfile,csv,io,json,threading,urllib.request,urllib.error
from pathlib import Path
from skillspulse.import_data import *
from skillspulse.db import list_releases,catalog,trend,import_release,connect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
class TestRealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.db=Path(cls.tmp.name)/'real.sqlite3';cls.stats=import_release(cls.db,*parse_stats(ROOT/'data/raw/business-employment-data-september-2026-quarter.zip'))['release_id'];cls.snapshot=import_release(cls.db,*parse_mbie_snapshot(ROOT/'data/raw/mbie-sep-2026-report-extract.csv'))['release_id'];cls.hist_occ=import_release(cls.db,*parse_figure(ROOT/'data/raw/figure-occupation.csv','occupation'))['release_id'];cls.hist_reg=import_release(cls.db,*parse_figure(ROOT/'data/raw/figure-region.csv','region'))['release_id'];cls.server=create_server(cls.db,port=0);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.base='http://127.0.0.1:'+str(cls.server.server_address[1])
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.tmp.cleanup()
    def req(self,path):return urllib.request.urlopen(self.base+path,timeout=5)
    def js(self,path):
        with self.req(path) as r:return json.load(r)
    def test_actual_counts(self):
        releases=list_releases(self.db);r=next(x for x in releases if x['id']==self.stats);self.assertEqual(r['series_count'],462);self.assertEqual(r['observation_count'],26833)
        with connect(self.db,read_only=True) as c:self.assertEqual(c.execute('select count(*) from observations where release_id=? and value is null',(self.stats,)).fetchone()[0],2839)
    def test_official_published_headline(self):
        t=trend(self.db,self.stats,'BDCQ.SEA1ZS')['observations'];self.assertEqual(t[-1]['value'],2270691);self.assertEqual(t[-2]['value'],2262020);self.assertEqual(t[-1]['value']-t[-2]['value'],8671)
        self.assertEqual(trend(self.db,self.stats,'BDCQ.SED1RCA')['observations'][-1]['value'],220519);self.assertEqual(trend(self.db,self.stats,'BDCQ.SED3RCA')['observations'][-1]['value'],200406)
    def test_no_false_cross_tabs(self):
        series=catalog(self.db,self.stats);self.assertEqual({x['grp'] for x in series},{'Industry','Region','Territorial authority','Age','Sex'});self.assertTrue(all('Region' not in x['dimensions'] or 'Industry' not in x['dimensions'] for x in series));self.assertFalse(any('Occupation' in x['dimensions'] for x in series))
    def test_mbie_snapshot_distinct(self):
        c=catalog(self.db,self.snapshot);self.assertEqual(len(c),28);self.assertEqual({x['grp'] for x in c},{'National','Industry','Region','Occupation'});self.assertTrue(all(x['points']==1 and x['first']==x['last']=='2026-Q3' for x in c));self.assertTrue(all(x['unit']=='Percent change (year-on-year)' for x in c));auckland=next(x for x in c if x['dimensions'].get('Region')=='Auckland');self.assertEqual(trend(self.db,self.snapshot,auckland['id'])['observations'][0]['value'],-2)
    def test_historical_mbie_vintage(self):
        for rel,group,count in [(self.hist_occ,'Occupation',8),(self.hist_reg,'Region',10)]:
            items=catalog(self.db,rel);self.assertEqual(len(items),count);self.assertTrue(all(x['grp']==group and x['points']==61 and x['first']=='2010-Q4' and x['last']=='2025-Q4' for x in items))
            for ser in items:self.assertEqual(trend(self.db,rel,ser['id'])['observations'][0]['value'],100)
        waikato=next(x for x in catalog(self.db,self.hist_reg) if x['dimensions']['Region']=='Waikato');self.assertEqual(trend(self.db,self.hist_reg,waikato['id'])['observations'][-1]['value'],191.3)
        prof=next(x for x in catalog(self.db,self.hist_occ) if x['dimensions']['Occupation']=='Professionals');self.assertEqual(trend(self.db,self.hist_occ,prof['id'])['observations'][-1]['value'],119.5)
    def test_http_valid_and_csv_exact(self):
        release=self.js('/api/releases');self.assertEqual(len(release),4);self.assertEqual(len(self.js('/api/catalog?release='+self.stats)),462)
        with self.req('/api/download?release='+self.stats+'&series=BDCQ.SEA1ZS') as resp:
            self.assertIn('attachment',resp.headers['Content-Disposition']);data=list(csv.DictReader(io.StringIO(resp.read().decode('utf-8-sig'))));self.assertEqual(data[-1]['value'],'2270691.0');self.assertEqual(data[-1]['source_sha256'],STATS_HASH)
    def test_bad_input_and_static_boundary(self):
        for path,status in [('/api/trend?release=x&series=y',404),('/api/trend?release=x&release=y&series=z',400),('/api/catalog?release=x&region=Waikato',400),('/../data/raw/anything',404),('/data/skillspulse.sqlite3',404),('/api/releases?sql=select',400)]:
            with self.assertRaises(urllib.error.HTTPError) as e:self.req(path)
            self.assertEqual(e.exception.code,status,path)
        with self.req('/') as r:self.assertIn("default-src 'self'",r.headers['Content-Security-Policy'])
    def test_idempotence_actual_release(self):
        self.assertTrue(import_release(self.db,*parse_stats(ROOT/'data/raw/business-employment-data-september-2026-quarter.zip'))['idempotent']);self.assertEqual(len(list_releases(self.db)),4)
if __name__=='__main__':unittest.main()
