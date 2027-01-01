"""Opt-in actual pinned local model browser timing; no external services."""
import hashlib,json,os,shutil,tempfile,threading,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.insights import LocalModel
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
model=LocalModel.from_env()
if model is None:raise SystemExit('Real authenticated local model required')
calls=[];results=[];errors=[];outside=[]
class Measured:
 name=model.name
 def choose(self,facts):
  started=time.monotonic();choice=model.choose(facts);calls.append({'focus':choice,'seconds':round(time.monotonic()-started,3),'facts':[x['id'] for x in facts]});return choice
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'snapshot.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);shutil.copy2(ROOT/'data/census-occupation.sqlite3',p/'census-occupation.sqlite3')
 original=hashlib.sha256(db.read_bytes()).hexdigest();os.environ['SKILLSPULSE_STATE_DIR']=str(p/'state');server=create_server(db,port=0,model=Measured(),workspace_path=p/'boards.json');worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start();origin=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking']);page=browser.new_page(viewport={'width':1360,'height':920},accept_downloads=True);page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) and not r.url.startswith('blob:'+origin) else None);page.goto(origin+'#ask-title')
   for n,(q,value,period,raw) in enumerate([('NZ unemployment rate','5.7%','2026-Q3','5.7'),('怀卡托2026年第三季度失业率','6.3%','2026-Q3','6.3'),('NZ total earnings','48,197.56','2026-Q3','48197.559261')]):
    page.locator('#question').fill(q)
    page.evaluate("""()=>{if(window.qaObserver)window.qaObserver.disconnect();window.qaMarks={start:performance.now(),exact:null,focus:null,pending:false};const track=()=>{const a=document.querySelector('#ask-result'),m=document.querySelector('#insight-box');if(a.dataset.state==='ok'&&window.qaMarks.exact===null)window.qaMarks.exact=performance.now();if(m.dataset.state==='pending'&&!m.hidden)window.qaMarks.pending=true;if(m.dataset.state==='local_model'&&!m.hidden&&window.qaMarks.focus===null)window.qaMarks.focus=performance.now()};window.qaObserver=new MutationObserver(track);window.qaObserver.observe(document.querySelector('#ask-result'),{attributes:true,childList:true,subtree:true,characterData:true});}""")
    page.locator('#ask-ai').click();expect(page.locator('#ask-value')).to_have_text(value,timeout=15000);expect(page.locator('#ask-report')).to_be_visible();expect(page.locator('#insight-box')).to_have_attribute('data-state','local_model',timeout=45000);expect(page.locator('#ask-summary')).to_contain_text(period);expect(page.locator('#ask-evidence')).to_contain_text(raw)
    marks=page.evaluate('window.qaMarks');assert marks['pending'] and marks['exact'] is not None and marks['focus'] is not None and marks['exact']<marks['focus'],marks
    with page.expect_download() as dl:page.locator('#ask-report').click()
    file=p/f'qa-report-{n}.md';dl.value.save_as(file);report=file.read_text();assert 'Mode: local_model' in report and 'Evidence snapshot SHA-256:' in report and 'Artifact SHA-256:' in report and raw in report and period in report and q not in report
    results.append({'query':q,'value':raw,'period':period,'exact_visible_seconds':round((marks['exact']-marks['start'])/1000,3),'focus_visible_seconds':round((marks['focus']-marks['start'])/1000,3),'actual_model_seconds':calls[-1]['seconds'],'focus':calls[-1]['focus'],'real_report_verified':True})
    if n==1:
     page.locator('#lang').click();expect(page.locator('#insight-mode')).to_have_text('本地 AI 选择的已核验证据');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('.ask-panel').screenshot(path=str(ROOT/'artifacts/phase20-real-model-zh.png'));page.locator('#lang').click();page.set_viewport_size({'width':1360,'height':920})
   prior=len(calls)
   for q,state in [('doctor salary','unsupported'),('NZ unemployment rate 2027 Q1','unavailable'),('Area Outside Territorial Authority filled jobs','missing')]:
    page.locator('#question').fill(q);page.locator('#ask-ai').click();expect(page.locator('#ask-result')).to_have_attribute('data-state',state);expect(page.locator('#insight-box')).to_have_attribute('data-state','not_applicable');assert len(calls)==prior
   assert not errors and not outside and hashlib.sha256(db.read_bytes()).hexdigest()==original,(errors,outside);browser.close()
 finally:server.shutdown();worker.join();server.server_close()
receipt={'passed':len(results)+3,'actual_real_model_calls':len(calls),'results':results,'unsupported_missing_no_inference':True,'page_errors':errors,'outside_requests':outside,'note':'Actual Qwen via authenticated local llama.cpp; timing on this cloud CPU/browser only, not user hardware.'};print(json.dumps(receipt,indent=2,ensure_ascii=False));(ROOT/'artifacts/phase20-real-model-ask.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False))
