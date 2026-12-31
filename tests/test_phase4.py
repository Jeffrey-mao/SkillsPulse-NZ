"""Phase 4 regression contract, written before changes to the production code."""
import tempfile,threading,unittest,json, urllib.error,urllib.parse,urllib.request,socket,http.client
from pathlib import Path
from skillspulse.questions import answer
from skillspulse.db import list_releases,catalog
from skillspulse.compare import compare
from skillspulse.server import create_server
from skillspulse.insights import strict_json
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
class Phase4Contract(unittest.TestCase):
 def test_source_qualifiers_are_not_geographies(self):
  a=answer(DB,'Stats NZ unemployment rate Waikato');self.assertEqual(a['status'],'ok');self.assertEqual(a['observation']['value'],6.3)
  self.assertEqual(answer(DB,'Stats NZ QES average hourly earnings')['observation']['value'],44.86)
 def test_conflicting_source_refused(self):
  for q in ['MBIE NZ unemployment rate','QES NZ unemployment rate','HLFS average hourly earnings','Figure.NZ annual job ads change Auckland','Stats NZ IT job advertisement index']:
   with self.subTest(q=q):self.assertEqual(answer(DB,q)['reason'],'source')
 def test_historical_unadjusted_explicit_alias(self):
  a=answer(DB,'IT job advertisement index unadjusted');self.assertEqual(a['status'],'ok');self.assertEqual(a['observation']['value'],47.26);self.assertEqual(a['selection']['adjustment'],'Unadjusted')
  b=answer(DB,'招聘广告同比 奥克兰 未调整');self.assertEqual(b['status'],'ok');self.assertEqual(b['observation']['value'],-2)
 def test_index_comparison_cannot_imply_absolute_demand(self):
  r=next(x for x in list_releases(DB) if x['dataset']=='mbie-historical-industry');ids=[s['id'] for s in catalog(DB,r['id']) if s['dimensions']['Industry'] in ('IT','Construction')];c=compare(DB,r['id'],ids);self.assertIn('not counts or rankings of absolute demand',c['warning_en']);self.assertIn('不能据此排名实际招聘需求',c['warning_zh'])
 def test_unambiguous_quarter_and_published_source_phrasing(self):
  for q in ['Stats NZ official unemployment rate Waikato Q3 2026','Stats NZ published unemployment rate Waikato 2026 Q3']:
   self.assertEqual(answer(DB,q)['observation']['value'],6.3)
  self.assertEqual(answer(DB,'新西兰2026第三季度失业率')['observation']['value'],5.7)
 def test_nonfinite_json_rejected(self):
  for raw in ('{"a": NaN}','{"a": Infinity}','{"a": -Infinity}'):
   with self.assertRaises(ValueError):strict_json(raw)
 def test_untrusted_host_and_malformed_absolute_request(self):
  s=create_server(DB,port=0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
  try:
   c=http.client.HTTPConnection('127.0.0.1',s.server_address[1],timeout=4);c.putrequest('GET','/api/releases',skip_host=True);c.putheader('Host','localhost:'+str(s.server_address[1]));c.putheader('Host','example.invalid');c.endheaders();r=c.getresponse();self.assertEqual(r.status,400);r.read();c.close()
   c=http.client.HTTPConnection('127.0.0.1',s.server_address[1],timeout=4);c.request('GET','http://example.invalid/api/releases');r=c.getresponse();self.assertEqual(r.status,400);r.read();c.close()
  finally:s.shutdown();s.server_close();t.join()
 def test_report_snapshot_and_tampered_ai_receipt(self):
  s=create_server(DB,port=0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{s.server_address[1]}'
  try:
   q='NZ unemployment rate';qpath=urllib.parse.urlencode({'q':q});a=json.load(urllib.request.urlopen(base+'/api/question?'+qpath));self.assertEqual(len(a['evidence_digest']),64)
   req=urllib.request.Request(base+'/api/insight',data=json.dumps({'question':q}).encode(),headers={'Content-Type':'application/json'},method='POST');v=json.load(urllib.request.urlopen(req));self.assertIn('report_proof',v)
   params={'q':q,'digest':v['answer']['evidence_digest'],'focus':v['focus'],'proof':v['report_proof']};report=urllib.request.urlopen(base+'/api/report?'+urllib.parse.urlencode(params)).read().decode();self.assertIn('Evidence focus',report);self.assertIn('deterministic',report)
   for fake in [params|{'digest':'0'*64},params|{'digest':'é'*64},params|{'focus':'latest'},params|{'proof':'local_model.'+'0'*64}]:
    with self.assertRaises(urllib.error.HTTPError) as cm:urllib.request.urlopen(base+'/api/report?'+urllib.parse.urlencode(fake))
    self.assertEqual(cm.exception.code,409)
  finally:s.shutdown();s.server_close();t.join()
if __name__=='__main__':unittest.main()
