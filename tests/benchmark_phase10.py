"""Actual local catalogue discovery + evidence recovery mixed load, isolated snapshot."""
import concurrent.futures,json,shutil,tempfile,threading,time,urllib.parse,urllib.request
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.query_cache import list_releases
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'snapshot.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);server=create_server(db,port=0,workspace_path=p/'boards.json',watch_path=p/'watch.json',preferences_path=p/'preferences.json');thread=threading.Thread(target=server.serve_forever);thread.start();base='http://127.0.0.1:'+str(server.server_port)
 def get(path):
  start=time.perf_counter()
  with urllib.request.urlopen(base+path,timeout=15) as r:content=r.read();assert r.status==200
  return content,(time.perf_counter()-start)*1000
 try:
  releases=list_releases(db);paths=['/api/catalog?'+urllib.parse.urlencode({'release':r['id']}) for r in releases];start=time.perf_counter()
  with concurrent.futures.ThreadPoolExecutor(max_workers=7) as ex:results=list(ex.map(get,paths))
  all_ms=(time.perf_counter()-start)*1000;series=sum(len(json.loads(b)) for b,_ in results);assert series==576
  prefs,pref_ms=get('/api/preferences');recovery,rec_ms=get('/api/recovery');assert json.loads(recovery)['empty_target'];assert json.loads(prefs)['persisted'] is False
  mixed=[paths[0],paths[-1],'/api/overview','/api/preferences','/api/recovery','/api/watch'];times=[];start=time.perf_counter()
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   for f in [pool.submit(get,mixed[i%6]) for i in range(32)]:times.append(f.result()[1])
  result={'all_7_catalogues_ms':round(all_ms,2),'series':series,'preferences_read_ms':round(pref_ms,2),'recovery_status_ms':round(rec_ms,2),'requests':32,'workers':8,'failures':0,'p95_ms':round(sorted(times)[30],2),'total_ms':round((time.perf_counter()-start)*1000,2),'scope':'actual isolated local HTTP, not enterprise SLA'}
  print(json.dumps(result,indent=2));(ROOT/'artifacts/phase10-benchmark.json').write_text(json.dumps(result,indent=2))
 finally:server.shutdown();server.server_close();thread.join()
