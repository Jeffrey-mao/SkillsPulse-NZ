"""Actual local HTTP stress of maximum multi-board catalog, no user data."""
import concurrent.futures,json,statistics,tempfile,threading,time,urllib.request,urllib.error,secrets
from pathlib import Path
from skillspulse.server import create_server
from skillspulse.workspace import make_item,MAX_ITEMS
from skillspulse.workspace_catalog import MAX_BOARDS,CATALOG_FORMAT,CATALOG_VERSION,new_board
from skillspulse.query_cache import list_releases,catalog
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3'
def p95(xs):return sorted(xs)[max(0,((95*len(xs)+99)//100)-1)]
with tempfile.TemporaryDirectory() as d:
 rels=list_releases(DB);bed=next(r for r in rels if r['dataset']=='stats-bed');lms=next(r for r in rels if r['dataset']=='stats-lms');refs=[(bed,x) for x in catalog(DB,bed['id'])]+[(lms,x) for x in catalog(DB,lms['id'])];refs=refs[:MAX_BOARDS*MAX_ITEMS];assert len(refs)==480
 items=[make_item(DB,{'kind':'observation','release':r['id'],'series':[x['id']],'period':x['last']}) for r,x in refs];path=Path(d)/'temp.json';server=create_server(DB,port=0,workspace_path=path);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_address[1]}'
 def fetch(url):
  start=time.perf_counter()
  with urllib.request.urlopen(base+url,timeout=15) as r:b=r.read();assert r.status==200
  return b,(time.perf_counter()-start)*1000
 def post(payload):
  start=time.perf_counter();req=urllib.request.Request(base+'/api/workspace',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-SkillsPulse-Workspace':token},method='POST')
  with urllib.request.urlopen(req,timeout=30) as r:v=json.load(r)
  return v,(time.perf_counter()-start)*1000
 try:
  s=json.loads(fetch('/api/workspace')[0]);token=s['csrf'];boards=[]
  for i in range(MAX_BOARDS):boards.append(new_board(s['active_name'] if i==0 else f'Public aggregate sample {i}',s['active_id'] if i==0 else secrets.token_hex(16),items[i*MAX_ITEMS:(i+1)*MAX_ITEMS]))
  initial={'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'active_id':boards[0]['id'],'boards':boards};result,import_ms=post({'action':'import_all','revision':s['revision'],'board_id':s['active_id'],'backup':initial});assert len(result['boards'])==MAX_BOARDS and sum(b['count'] for b in result['boards'])==480 and all(i['verified'] for i in result['items'])
  # Actual switch to every board and independently reverify all 480 saved refs via API, preserving selected ID.
  times=[]
  for b in boards[1:]:
   result,ms=post({'action':'switch_board','revision':result['revision'],'board_id':b['id']});assert result['active_id']==b['id'] and len(result['items'])==40 and all(i['verified'] for i in result['items']);times.append(ms)
  raw,all_export=fetch('/api/workspace/export?format=json-all&revision='+str(result['revision'])+'&board='+result['active_id']);assert len(json.loads(raw)['boards'])==12
  first,first_ms=fetch('/api/workspace');assert len(json.loads(first)['items'])==MAX_ITEMS
  start=time.perf_counter();dur=[];fails=0
  with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
   futures=[pool.submit(fetch,'/api/workspace' if i%2 else '/api/overview') for i in range(32)]
   for f in futures:
    try:dur.append(f.result()[1])
    except Exception:fails+=1
  elapsed=(time.perf_counter()-start)*1000
  before=path.read_bytes()
  try:post({'action':'create_board','revision':result['revision'],'name':'Thirteenth invalid'});raise RuntimeError('capacity accepted')
  except urllib.error.HTTPError as e:assert e.code==409
  assert path.read_bytes()==before and not fails
  report={'boards':12,'items':480,'distinct_public_refs':len({i['id'] for i in items}),'all_reverified':True,'full_import_ms':round(import_ms,2),'board_switch_p50_ms':round(statistics.median(times),2),'board_switch_p95_ms':round(p95(times),2),'all_backup_ms':round(all_export,2),'all_backup_bytes':len(raw),'selected_read_ms':round(first_ms,2),'concurrent':{'requests':32,'workers':8,'failures':fails,'total_ms':round(elapsed,2),'p95_ms':round(p95(dur),2)},'13th_board_refused_without_write':True,'limits':'Actual isolated cloud local HTTP, synthetic decisions on official public aggregate data; no organizational load SLA.'};print(json.dumps(report,indent=2));(ROOT/'artifacts/phase6-benchmark.json').write_text(json.dumps(report,indent=2))
 finally:server.shutdown();server.server_close();t.join()
