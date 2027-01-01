"""Real read-only context API and evidence-bound brief regression."""
import csv,io,json,unittest
from test_occupation_service_phase13 import ProfileHTTP as Base
from skillspulse import census_occupation as ce

class ContextHTTP(Base):
    # Reuse only setup/teardown helpers, not duplicate inherited cases.
    def test_context_exact_scopes_and_independent_evidence(self):
        self.start();args={'region':'Waikato Region','occupation':'2613','peer':'Total New Zealand'}
        r=self.obj('/api/occupation/context',args)
        self.assertEqual(r['historical']['profile']['value'],2286)
        self.assertEqual([x['value'] for x in r['historical']['compare']['rows']],[2286,38946])
        self.assertEqual(len(r['context']),8)
        self.assertEqual([x['metric_id'] for x in r['context'][:4]],['unemployment','employment','filled_jobs','advertisements'])
        self.assertTrue(all(x['observation']['period']=='2026-Q3' for x in r['context']))
        self.assertEqual(r['context'][0]['series']['id'],'HLFQ.S2F3QC')
        self.assertEqual(r['context'][2]['series']['id'],'BDCQ.SED1RCA')
        self.assertEqual(r['context'][3]['series']['id'],'report-c4873d0f0b12dc8a')
        self.assertEqual(r['context'][6]['series']['id'],'BDCQ.SEA1ZA')
        for row in r['context']:
            self.assertTrue(row['source']['sha256']);self.assertTrue(row['series']['unit']);self.assertTrue(row['warning_en'])
        self.assertNotIn('difference',r);self.assertNotIn('ratio',r)
        p=args|{'digest':r['evidence_digest']}
        code,body,h=self.get('/api/occupation/context-csv',p);self.assertEqual(code,200);self.assertIn('attachment',h['Content-Disposition'])
        rows=list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))))
        self.assertEqual(len(rows),10);self.assertEqual([x['value'] for x in rows[:2]],['2286','38946'])
        self.assertTrue(all(x['display_sha256']==r['evidence_digest'] and x['source_sha256'] for x in rows))
        self.assertEqual(rows[0]['period'],'2023-03-07');self.assertEqual(rows[2]['period'],'2026-Q3')
        code,body,h=self.get('/api/occupation/context-html',p);self.assertEqual(code,200);self.assertIn(b'2023-03-07',body);self.assertIn(b'2026-Q3',body);self.assertIn(b'No cross-source',body)
        for fmt in ('csv','html'):self.assertEqual(self.get('/api/occupation/context-'+fmt,args|{'digest':'0'*64})[0],409)
        self.assertFalse((self.p/'boards.json').exists())
    def test_missing_scope_no_substitution_and_invalid_requests(self):
        self.start();args={'region':'Bay of Plenty Region','occupation':'8392','peer':'Nelson Region'}
        r=self.obj('/api/occupation/context',args);self.assertIsNone(r['historical']['profile']['value'])
        self.assertEqual([x['status'] for x in r['context'][4:]],['scope_unavailable','scope_unavailable','published','scope_unavailable'])
        self.assertTrue(all(x['observation'] is None for x in r['context'][4:] if x['status']=='scope_unavailable'))
        code,body,_=self.get('/api/occupation/context-csv',args|{'digest':r['evidence_digest']});self.assertEqual(code,200)
        rows=list(csv.DictReader(io.StringIO(body.decode('utf-8-sig'))));self.assertEqual(rows[0]['value'],'');self.assertEqual(rows[0]['status'],'confidential')
        self.assertEqual(rows[6]['value'],'');self.assertEqual(rows[6]['status'],'scope_unavailable')
        for bad in [args|{'peer':args['region']},args|{'peer':'North Island'},args|{'period':'2026-Q3'},args|{'occupation':'2613 OR 1=1'}]:
            self.assertEqual(self.get('/api/occupation/context',bad)[0],400)
        self.assertEqual(self.get('/api/occupation/context',args,{'Origin':'https://outside.example'})[0],403)
        self.reference.unlink();self.assertEqual(self.get('/api/occupation/context-html',args|{'digest':r['evidence_digest']})[0],503)
for _n in dir(Base):
    if _n.startswith('test_'):setattr(ContextHTTP,_n,None)
del Base
