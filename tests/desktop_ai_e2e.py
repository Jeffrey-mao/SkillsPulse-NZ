"""Actual local desktop + model lifecycle, with pinned model/runtime supplied explicitly."""
import argparse,os,sys,json,subprocess,tempfile,shutil,time,urllib.request,urllib.parse,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];p=argparse.ArgumentParser();p.add_argument('--runtime',type=Path,required=True);p.add_argument('--weights',type=Path,required=True);a=p.parse_args();cases=[]
with tempfile.TemporaryDirectory() as d:
 state=Path(d)/'state';db=Path(d)/'data.sqlite3';shutil.copy(ROOT/'data/skillspulse.sqlite3',db);env=os.environ|{'SKILLSPULSE_STATE_DIR':str(state)}
 def cmd(op,*args):return [sys.executable,'-m','skillspulse.desktop',op,'--db',str(db),'--no-browser',*args]
 def status():return json.loads(subprocess.check_output(cmd('status'),cwd=ROOT,env=env,text=True))
 started=time.monotonic();proc=subprocess.Popen(cmd('start','--port','0','--ai','--runtime',str(a.runtime.resolve()),'--weights',str(a.weights.resolve())),cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 try:
  for _ in range(100):
   if proc.poll() is not None:raise RuntimeError(proc.communicate())
   s=status()
   if s.get('running'):break
   time.sleep(.2)
  else:raise RuntimeError('model desktop failed to start')
  assert s['model'],s;startup=round(time.monotonic()-started,3);base=s['url']
  for q,val in [('Stats NZ official unemployment rate Waikato Q3 2026',6.3),('IT job advertisement index unadjusted',47.26),('NZ unemployment rate',5.7)]:
   start=time.monotonic();req=urllib.request.Request(base+'/api/insight',data=json.dumps({'question':q}).encode(),headers={'Content-Type':'application/json'},method='POST');r=json.load(urllib.request.urlopen(req,timeout=45));elapsed=round(time.monotonic()-start,3);assert r['mode']=='local_model' and r['answer']['observation']['value']==val;params={'q':q,'digest':r['answer']['evidence_digest'],'focus':r['focus'],'proof':r['report_proof']};report=urllib.request.urlopen(base+'/api/report?'+urllib.parse.urlencode(params)).read().decode();assert 'Mode: local_model' in report and r['answer']['source']['sha256'] in report;cases.append({'query':q,'value':val,'focus':r['focus'],'latency_seconds':elapsed,'signed_report_verified':True})
  req=urllib.request.Request(base+'/api/insight',data=b'{"question":"MBIE NZ unemployment rate"}',headers={'Content-Type':'application/json'},method='POST');r=json.load(urllib.request.urlopen(req));assert r['mode']=='deterministic' and r['focus'] is None and r['report_proof'] is None
  stop=subprocess.run(cmd('stop'),cwd=ROOT,env=env,capture_output=True,text=True,timeout=45);assert stop.returncode==0,stop.stdout+stop.stderr;assert proc.wait(timeout=15)==0;assert status()['state']=='stopped'
 finally:
  if proc.poll() is None:proc.terminate();proc.wait(timeout=15)
  proc.communicate()
report={'passed':len(cases)+2,'startup_seconds':startup,'cases':cases,'unsupported_before_inference':True,'clean_stop_released_desktop_lease_after_model_exit':True,'environment':'Linux real desktop command + pinned Qwen CPU model'};print(json.dumps(report,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase4-desktop-real-ai.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
