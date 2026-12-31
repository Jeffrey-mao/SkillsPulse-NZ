"""Reproducible loopback performance sample; not a Windows or production SLA."""
from pathlib import Path
import collections,concurrent.futures,json,time,threading,urllib.parse,urllib.request,statistics
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];s=create_server(ROOT/'data/skillspulse.sqlite3',port=0);t=threading.Thread(target=s.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{s.server_address[1]}'
queries=['/api/overview','/api/question?'+urllib.parse.urlencode({'q':'Stats NZ official unemployment rate Waikato Q3 2026'}),'/api/quality','/api/releases']
def get(path):
 start=time.perf_counter();with_response=urllib.request.urlopen(base+path,timeout=10)
 with with_response as r:d=json.load(r);assert r.status==200
 return (time.perf_counter()-start)*1000
try:
 per={}
 for path in queries:
  initial=get(path);timings=[get(path) for _ in range(12)];per[path.split('?')[0]]={'first_sample_ms':round(initial,2),'n':len(timings),'p50_ms':round(statistics.median(timings),2),'p95_ms':round(sorted(timings)[-1],2),'definition':'nearest-rank p95 (12 samples)'}
 started=time.perf_counter()
 with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:times=list(pool.map(get,[queries[i%4] for i in range(32)]))
 concurrent_sample={'requests':32,'workers':8,'total_ms':round((time.perf_counter()-started)*1000,2),'p50_ms':round(statistics.median(times),2),'p95_ms':round(sorted(times)[30],2),'failures':0}
 report={'environment':'isolated Linux cloud, real HTTP/SQLite, no production SLA','sequential_after_first_sample':per,'concurrent':concurrent_sample,'limits':'Local benchmark only; device conditions and statistical workload vary. No external network.'};print(json.dumps(report,indent=2));(ROOT/'artifacts/phase4-benchmark.json').write_text(json.dumps(report,indent=2))
finally:s.shutdown();s.server_close();t.join()
