"""Real Chromium: exact-first Ask, optional model transport and stale-response recovery.
Controlled local model only for latency/invalid/busy behaviors; no inference claim."""
import hashlib,json,os,shutil,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];checks=[];calls=[];a11y=[]
class ControlledFocus:
 name='qa-controlled-focus-not-real-model'
 invalid=False
 def choose(self,facts):
  calls.append([f['id'] for f in facts])
  if self.invalid:raise ValueError('controlled failure')
  return 'latest'
model=ControlledFocus()
with tempfile.TemporaryDirectory() as d:
 p=Path(d); db=p/'skillspulse.sqlite3'; census=p/'census-occupation.sqlite3'
 for f in (db,census):shutil.copy2(ROOT/'data'/f.name,f)
 sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before=[sha(db),sha(census)]
 server=create_server(db,port=0,model=model,workspace_path=p/'boards.json',watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'prefs.json')
 th=threading.Thread(target=server.serve_forever,daemon=True);th.start();origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking']);page=b.new_page(viewport={'width':1320,'height':900},accept_downloads=True);outside=[];errors=[];post=[]
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) and not r.url.startswith('blob:'+origin) else post.append(r.url) if r.method=='POST' and r.url.endswith('/api/insight') else None)
   page.goto(origin+'#ask-title');expect(page.locator('#model-status')).to_contain_text('configured');expect(page.locator('#model-status')).to_contain_text('never the original question')
   def query(q,button='#ask-ai'):page.locator('#question').fill(q);page.locator(button).click()
   def exact(value='5.7%'):expect(page.locator('#ask-value')).to_have_text(value);expect(page.locator('#ask-report')).to_be_visible();expect(page.locator('#ask-save')).to_be_enabled();expect(page.locator('#ask-result')).to_have_attribute('data-state','ok')
   def waitheld():page.wait_for_timeout(100);assert len(held)==1,len(held);return held.pop()
   def download(name):
    with page.expect_download() as ev:page.locator('#ask-report').click()
    f=p/name;ev.value.save_as(f);return f.read_text()
   def audit(mode):
    axe=os.environ.get('SKILLSPULSE_AXE')
    if not axe:return
    page.evaluate(Path(axe).read_text());r=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})");a11y.append({'mode':mode,'passes':len(r['passes']),'violations':[x['id'] for x in r['violations']]});assert not r['violations'],a11y[-1]
   held=[];page.route('**/api/insight',lambda route:held.append(route));query('NZ unemployment rate');exact();expect(page.locator('#insight-box')).to_have_attribute('data-state','pending');expect(page.locator('#insight-message')).to_contain_text('available')
   page.locator('#ask-source-details').evaluate('(el)=>el.open=true');expect(page.locator('#ask-evidence')).to_contain_text('Source value (original precision)');expect(page.locator('#ask-evidence')).to_contain_text('Source publication date')
   page.locator('#ask-ai').evaluate('(el)=>el.click()');page.wait_for_timeout(100);assert len(held)==1 and len(post)==1
   report=download('before-focus.md');assert '5.7' in report and 'SHA-256' in report and '## Evidence focus' not in report;assert 'focus=' not in page.locator('#ask-report').get_attribute('href')
   audit('desktop-en-pending');page.locator('#ask-source-details').evaluate('(el)=>el.open=false');page.locator('.ask-panel').evaluate('(el)=>el.scrollIntoView({block:"start"})');page.screenshot(path=str(ROOT/'artifacts/phase20-ai-exact-pending.png'));checks.append('Exact 5.7%, original precision, publication date, save and actual deterministic report available while optional model pending; duplicate click does not infer twice')
   r=waitheld();r.fulfill(response=r.fetch());expect(page.locator('#insight-mode')).to_contain_text('Local AI selected');exact();assert len(calls)==1
   report=download('with-focus.md');assert '5.7' in report and 'SHA-256' in report and '## Evidence focus' in report and 'local_model' in report
   checks.append('Controlled validated selection with identical evidence receipt enriches exact result and actual signed focus download')
   # Controlled optional transport tampering: the UI may only render numbers from exact GET, never arbitrary returned narrative.
   query('NZ unemployment rate');exact();r=waitheld();response=r.fetch();body=response.json();body['facts'][0]['message_en']='Synthetic false narrative: unemployment is 99.9%';body['facts'][0]['message_zh']='合成错误叙述99.9%';r.fulfill(response=response,json=body);expect(page.locator('#insight-mode')).to_contain_text('Local AI selected');expect(page.locator('#insight-message')).to_contain_text('5.7');expect(page.locator('#insight-message')).not_to_contain_text('99.9');checks.append('Synthetic optional-response prose tampering cannot change the UI focus rendered from the original exact source value')
   query('NZ unemployment rate');exact();r=waitheld();response=r.fetch();body=response.json();body['facts'][0]['value']=99.9;r.fulfill(response=response,json=body);expect(page.locator('#insight-box')).to_have_attribute('data-state','failed');exact();expect(page.locator('#insight-message')).to_contain_text('reverified');checks.append('Controlled focus numeric metadata mismatch rejected even with matching answer digest and proof shape, exact result reverified')
   query('NZ unemployment rate');exact();r=waitheld();r.fulfill(status=503,content_type='application/json',body='{}');expect(page.locator('#insight-box')).to_have_attribute('data-state','failed');exact();expect(page.locator('#insight-message')).to_contain_text('reverified');assert 'focus=' not in page.locator('#ask-report').get_attribute('href')
   report=download('after-failure.md');assert '5.7' in report and '## Evidence focus' not in report
   checks.append('Controlled optional HTTP503 re-verifies exact result, preserves actions and downloads deterministic report, not generic failed data')
   page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844});expect(page.locator('#insight-message')).to_contain_text('重新核验');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');audit('mobile-zh-fallback');page.locator('#ask-result').evaluate('(el)=>el.scrollIntoView({block:"start"})');page.screenshot(path=str(ROOT/'artifacts/phase20-ai-error-mobile.png'));page.locator('#lang').click();page.set_viewport_size({'width':1320,'height':900})
   query('NZ unemployment rate');exact();r=waitheld();response=r.fetch();body=response.json();body['answer']['evidence_digest']='0'*64;r.fulfill(response=response,json=body);expect(page.locator('#ask-result')).to_have_attribute('data-state','stale');expect(page.locator('#ask-value')).to_have_text('—');expect(page.locator('#ask-report')).to_be_hidden();expect(page.locator('#ask-save')).to_be_hidden()
   checks.append('Same source but mismatched digest clears result, model focus, save and export')
   query('NZ unemployment rate');exact();r=waitheld();page.route('**/api/question?*',lambda x:x.fulfill(status=503,content_type='application/json',body='{}'),times=1);r.fulfill(status=503,content_type='application/json',body='{}');expect(page.locator('#ask-result')).to_have_attribute('data-state','stale');expect(page.locator('#ask-report')).to_be_hidden();expect(page.locator('#ask-value')).to_have_text('—')
   checks.append('Optional transport failure with unverified exact refresh clears older evidence')
   query('NZ unemployment rate');exact();r=waitheld();body=r.fetch();page.locator('#question').fill('Waikato unemployment rate');page.locator('#ask-submit').click();exact('6.3%');r.fulfill(response=body);page.wait_for_timeout(120);exact('6.3%');expect(page.locator('#insight-box')).to_be_hidden()
   checks.append('Late optional focus from previous question does not attach to newer 6.3% answer')
   count=len(post);query('doctor salary');expect(page.locator('#ask-result')).to_have_attribute('data-state','unsupported');expect(page.locator('#insight-message')).to_contain_text('No model output');assert len(post)==count
   query('NZ unemployment rate 2027 Q1');expect(page.locator('#ask-result')).to_have_attribute('data-state','unavailable');expect(page.locator('#ask-value')).to_have_text('—');expect(page.locator('#insight-message')).to_contain_text('No model output');assert len(post)==count
   query('Area Outside Territorial Authority filled jobs');expect(page.locator('#ask-result')).to_have_attribute('data-state','missing');expect(page.locator('#ask-value')).to_have_text('—');expect(page.locator('#insight-message')).to_contain_text('No model output');expect(page.locator('#ask-message')).to_contain_text('suppressed or missing');assert len(post)==count;expect(page.locator('#ask-evidence')).to_contain_text('Suppressed (F)')
   checks.append('Unsupported salary, future quarter and actual suppressed 2012-Q3 source value never send inference or invent latest/zero replacement')
   page.unroute('**/api/insight');model.invalid=True;query('NZ unemployment rate');exact();expect(page.locator('#insight-box')).to_have_attribute('data-state','deterministic');expect(page.locator('#insight-note')).to_contain_text('exact statistics are preserved')
   checks.append('Controlled unavailable local model returns explicitly deterministic validated focus, preserving source')
   model.invalid=False;query('NZ total earnings','#ask-submit');expect(page.locator('#ask-result')).to_have_attribute('data-state','ok');page.locator('#ask-source-details').evaluate('(el)=>el.open=true');expect(page.locator('#ask-evidence')).to_contain_text('48197.559261');expect(page.locator('#ask-summary')).to_contain_text('Source publication date');expect(page.locator('#ask-evidence')).to_contain_text('NZD million')
   checks.append('Exact published raw quarterly aggregate precision 48197.559261 NZD million distinct from rounded headline and publication date')
   expect(page.locator('#ask-compare')).to_contain_text('four actual quarters ending 2026-Q3');expect(page.locator('#ask-compare')).to_contain_text('2025-Q3');expect(page.locator('#ask-compare')).to_contain_text('186,601.61123');report=download('four-quarter.md');assert 'Original source cell: 48197.559261' in report and 'four quarters ending 2025-Q3: 180346.52996 NZD million' in report;checks.append('Actual derived aggregate comparison names both four-quarter endpoints and original NZD-million units; actual report matches exact source cell')
   assert not errors and not outside and [sha(db),sha(census)]==before,(errors,outside)
   b.close()
 finally:server.shutdown();server.server_close();th.join()
result={'passed':len(checks),'checks':checks,'fixture':'controlled model and synthetic latency/failure; actual official lookup and report download','errors':errors,'outside_requests':outside,'accessibility':a11y};(ROOT/'artifacts/phase20-ai-browser.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
