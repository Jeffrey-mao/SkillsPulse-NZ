"""Actual local metadata/diagnostic read and mixed workload, no real publisher access due Jan1."""
import concurrent.futures,datetime as dt,json,statistics,tempfile,threading,time,urllib.request
from pathlib import Path
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
def p95(xs):return sorted(xs)[max(0,((95*len(xs)+99)//100)-1)]
with tempfile.TemporaryDirectory() as d:
 folder=Path(d);calls=[]
 def reader(url):calls.append(url);raise AssertionError('not due')
 server=create_server(DB,port=0,workspace_path=folder/'board.json',freshness_path=folder/'source-check-v1.json',freshness_clock=lambda:dt.date(2027,1,1),freshness_reader=reader);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_address[1]}'
 def get(path):
  start=time.perf_counter()
  with urllib.request.urlopen(base+path,timeout=10) as r:b=r.read();assert r.status==200
  return b,(time.perf_counter()-start)*1000
 try:
  raw,cold=get('/api/freshness');s=json.loads(raw);headers={'Content-Type':'application/json','X-SkillsPulse-Freshness':s['csrf']};start=time.perf_counter()
  with urllib.request.urlopen(urllib.request.Request(base+'/api/freshness/check',data=b'{"action":"check"}',headers=headers,method='POST'),timeout=10) as r:checked=json.load(r)
  check=(time.perf_counter()-start)*1000;assert checked['check_state']=='checked' and not calls;assert all(x['discovery']=='not_due' for x in checked['last_check']['results'])
  diag,export=get('/api/diagnostics-export');assert 'csrf' not in diag.decode() and json.loads(diag)['integrity']['observations']==37081
  times=[get('/api/freshness')[1] for _ in range(12)];paths=['/api/freshness','/api/overview','/api/diagnostics-export','/api/workspace'];start=time.perf_counter();dur=[];failures=0
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
   for f in [ex.submit(get,paths[i%len(paths)]) for i in range(32)]:
    try:dur.append(f.result()[1])
    except Exception:failures+=1
  elapsed=(time.perf_counter()-start)*1000;assert not failures and not calls
  out={'first_freshness_read_ms':round(cold,2),'explicit_no_due_check_ms':round(check,2),'warm_freshness_p50_ms':round(statistics.median(times),2),'warm_freshness_p95_ms':round(p95(times),2),'actual_diagnostics_export_ms':round(export,2),'diagnostics_bytes':len(diag),'network_calls':len(calls),'concurrent':{'requests':32,'workers':8,'failures':failures,'total_ms':round(elapsed,2),'p95_ms':round(p95(dur),2)},'scope':'Actual isolated local HTTP, bounded UTC calendar fixture; not live production or network SLA.'};print(json.dumps(out,indent=2));(ROOT/'artifacts/phase7-benchmark.json').write_text(json.dumps(out,indent=2))
 finally:server.shutdown();server.server_close();t.join()
