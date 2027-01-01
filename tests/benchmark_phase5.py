"""Stress an actual maximum-capacity decision workspace via bounded localhost HTTP."""
import concurrent.futures,json,statistics,tempfile,threading,time,urllib.request,urllib.error
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.workspace import make_item,FORMAT,VERSION,MAX_ITEMS
from skillspulse.query_cache import list_releases,catalog
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
def p95(xs):return sorted(xs)[max(0,((95*len(xs)+99)//100)-1)]
with tempfile.TemporaryDirectory() as d:
 release=next(x for x in list_releases(DB) if x['dataset']=='stats-bed');entries=catalog(DB,release['id'])[:MAX_ITEMS];items=[make_item(DB,{'kind':'observation','release':release['id'],'series':[x['id']],'period':x['last']}) for x in entries];assert len(items)==MAX_ITEMS
 path=Path(d)/'test.json';s=create_server(DB,port=0,workspace_path=path);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{s.server_address[1]}'
 def fetch(path):
  start=time.perf_counter()
  with urllib.request.urlopen(base+path,timeout=10) as r:body=r.read();assert r.status==200
  return body,(time.perf_counter()-start)*1000
 try:
  empty=json.loads(fetch('/api/workspace')[0]);headers={'Content-Type':'application/json','X-SkillsPulse-Workspace':empty['csrf']};payload={'action':'import','revision':0,'backup':{'format':FORMAT,'version':VERSION,'items':items}};req=urllib.request.Request(base+'/api/workspace',data=json.dumps(payload).encode(),headers=headers,method='POST');start=time.perf_counter()
  with urllib.request.urlopen(req,timeout=20) as r:result=json.load(r)
  import_ms=(time.perf_counter()-start)*1000;assert len(result['items'])==MAX_ITEMS and all(x['verified'] for x in result['items']);assert result['revision']==1
  body,first=fetch('/api/workspace');assert len(json.loads(body)['items'])==MAX_ITEMS
  warm=[fetch('/api/workspace')[1] for _ in range(8)]
  start=time.perf_counter();failures=0;dur=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
   tasks=[ex.submit(fetch,'/api/workspace' if i%2 else '/api/overview') for i in range(32)]
   for f in tasks:
    try:dur.append(f.result()[1])
    except Exception:failures+=1
  total=(time.perf_counter()-start)*1000
  markdown,export_ms=fetch('/api/workspace/export?format=md&revision=1');assert markdown.count(b'Evidence SHA-256')==MAX_ITEMS
  full=make_item(DB,{'kind':'observation','release':release['id'],'series':[catalog(DB,release['id'])[MAX_ITEMS]['id']],'period':catalog(DB,release['id'])[MAX_ITEMS]['last']});new={'action':'import','revision':1,'backup':{'format':FORMAT,'version':VERSION,'items':[full]}};before=path.read_bytes()
  try:urllib.request.urlopen(urllib.request.Request(base+'/api/workspace',data=json.dumps(new).encode(),headers=headers,method='POST'),timeout=10);raise RuntimeError('capacity incorrectly accepted')
  except urllib.error.HTTPError as e:assert e.code==409
  assert path.read_bytes()==before
  out={'items':MAX_ITEMS,'all_reverified':True,'actual_import_ms':round(import_ms,2),'first_full_read_ms':round(first,2),'warm_read_p50_ms':round(statistics.median(warm),2),'warm_read_p95_ms':round(p95(warm),2),'concurrent':{'requests':32,'workers':8,'failures':failures,'total_ms':round(total,2),'p95_ms':round(p95(dur),2)},'report_export_ms':round(export_ms,2),'report_bytes':len(markdown),'capacity_41_refused_without_write':True,'environment':'Linux cloud isolated test; no SLA; synthetic selection of actual public aggregate data'}
  print(json.dumps(out,indent=2));(ROOT/'artifacts/phase5-benchmark.json').write_text(json.dumps(out,indent=2));assert not failures
 finally:s.shutdown();s.server_close();t.join()
