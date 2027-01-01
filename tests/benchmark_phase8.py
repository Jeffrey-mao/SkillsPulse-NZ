"""Actual isolated local mixed comparison/export benchmark, no external network."""
import concurrent.futures,json,shutil,tempfile,threading,time,urllib.parse,urllib.request
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.query_cache import list_releases
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'snapshot.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db)
 release=next(x['id'] for x in list_releases(db) if x['dataset']=='stats-lms')
 q={'release':release,'series':'HLFQ.S2F3QC,HLFQ.S2F3QB','period':'2025-Q4'}
 server=create_server(db,port=0,workspace_path=p/'board.json');worker=threading.Thread(target=server.serve_forever);worker.start();base='http://127.0.0.1:'+str(server.server_port)
 def get(path):
  start=time.perf_counter()
  with urllib.request.urlopen(base+path,timeout=15) as r:content=r.read();assert r.status==200
  return content,(time.perf_counter()-start)*1000
 try:
  comp='/api/compare?'+urllib.parse.urlencode(q);body,cold=get(comp);data=json.loads(body);assert data['period']=='2025-Q4' and data['coverage']['numeric_count']==2
  export='/api/compare-csv?'+urllib.parse.urlencode(q|{'digest':data['evidence_digest']});csv,elapsed=get(export);assert b'matched_display' in csv
  paths=[comp,export,'/api/overview','/api/freshness'];start=time.perf_counter();times=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   for f in [pool.submit(get,paths[i%4]) for i in range(32)]:times.append(f.result()[1])
  out={'first_comparison_ms':round(cold,2),'digest_bound_csv_ms':round(elapsed,2),'csv_bytes':len(csv),'requests':32,'workers':8,'failures':0,'p95_ms':round(sorted(times)[30],2),'total_ms':round((time.perf_counter()-start)*1000,2),'scope':'actual isolated local HTTP, not production SLA or real customer load'}
  print(json.dumps(out,indent=2));(ROOT/'artifacts/phase8-benchmark.json').write_text(json.dumps(out,indent=2))
 finally:server.shutdown();server.server_close();worker.join()
