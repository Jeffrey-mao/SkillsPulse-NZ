"""Actual mixed local trend/watch/overview workload with 24 bounded watches, disposable state."""
import concurrent.futures,json,shutil,tempfile,threading,time,urllib.parse,urllib.request
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.query_cache import list_releases
from skillspulse.workspace import make_item
from skillspulse.watch import WatchCatalog
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'snapshot.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);release=next(x['id'] for x in list_releases(db) if x['dataset']=='stats-lms');item=make_item(db,{'kind':'observation','release':release,'series':['HLFQ.S1F3S'],'period':'2025-Q3'});board={'revision':1,'active_id':'a'*32,'items':[item|{'verified':True}],'migration_required':False};watch=WatchCatalog(db,p/'watch-v1.json',lambda:board)
 for n in range(24):watch.mutate({'action':'create','revision':n,'board_revision':1,'board_id':'a'*32,'item_id':item['id'],'operator':'at_or_above','threshold':n/4})
 server=create_server(db,port=0,workspace_path=p/'boards.json',watch_path=p/'watch-v1.json');thread=threading.Thread(target=server.serve_forever);thread.start();base='http://127.0.0.1:'+str(server.server_port)
 def get(path):
  start=time.perf_counter()
  with urllib.request.urlopen(base+path,timeout=15) as r:content=r.read();assert r.status==200
  return content,(time.perf_counter()-start)*1000
 try:
  query={'release':release,'series':'HLFQ.S2F3QC,HLFQ.S2F3QB','start':'2025-Q4','end':'2026-Q3'}
  pair='/api/compare-change?'+urllib.parse.urlencode(query);body,pair_ms=get(pair);data=json.loads(body);assert data.get('start')=='2025-Q4'
  body,watch_ms=get('/api/watch');assert len(json.loads(body)['watches'])==24
  paths=[pair,'/api/watch','/api/overview','/api/freshness'];times=[];start=time.perf_counter()
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   for f in [pool.submit(get,paths[i%4]) for i in range(32)]:times.append(f.result()[1])
  out={'first_pair_read_ms':round(pair_ms,2),'24_watch_review_ms':round(watch_ms,2),'watch_request_bytes':len(body),'requests':32,'workers':8,'failures':0,'p95_ms':round(sorted(times)[30],2),'total_ms':round((time.perf_counter()-start)*1000,2),'scope':'Actual local HTTP, disposable reviewed snapshot, not production SLA'}
  print(json.dumps(out,indent=2));(ROOT/'artifacts/phase9-benchmark.json').write_text(json.dumps(out,indent=2))
 finally:server.shutdown();server.server_close();thread.join()
