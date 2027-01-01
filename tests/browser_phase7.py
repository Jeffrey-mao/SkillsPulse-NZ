"""Actual desktop entry and browser status/diagnostics journey, no due network at Jan1."""
import datetime as dt,json,os,sys,tempfile,time,subprocess,shutil,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];checks=[];errors=[];outside=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'snapshot.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);dbsha=hashlib.sha256(db.read_bytes()).hexdigest();state=p/'state';env=dict(os.environ,SKILLSPULSE_STATE_DIR=str(state));log=(p/'app.log').open('w');BASE=None;proc=None
 def cmd(op):return [sys.executable,'-m','skillspulse.desktop',op,'--db',str(db),'--no-browser','--port','0']
 def start():
  global proc,BASE
  proc=subprocess.Popen(cmd('start'),env=env,cwd=ROOT,stdout=log,stderr=log)
  for _ in range(80):
   r=subprocess.run(cmd('status'),env=env,cwd=ROOT,capture_output=True,text=True)
   try:
    info=json.loads(r.stdout)
    if info.get('running'):BASE=info['url'];return
   except json.JSONDecodeError:pass
   if proc.poll() is not None:break
   time.sleep(.12)
  raise RuntimeError('desktop startup failed')
 def stop():
  r=subprocess.run(cmd('stop'),env=env,cwd=ROOT,capture_output=True,text=True,timeout=30);assert r.returncode==0,r.stderr;assert proc.wait(timeout=12)==0
 def page_open(context):
  page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith('blob:'+BASE) else None);page.goto(BASE);return page
 try:
  # Regression is intentionally an actual no-due calendar exercise. Do not automatically hit publisher pages when rerun after dates arrive.
  assert dt.datetime.now(dt.timezone.utc).date()<dt.date(2027,1,29),'no-due browser regression must be run before planned release date; due path uses synthetic API fixtures'
  start();old=BASE
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);context=browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True);page=page_open(context);expect(page.locator('#freshness-banner')).to_contain_text('2026-Q3');expect(page.locator('#freshness-banner')).to_contain_text('2026-12-08');expect(page.locator('#freshness-status')).to_contain_text('No metadata check yet');assert not (state/'source-check-v1.json').exists();expect(page.locator('#freshness-calendar')).to_contain_text('2027-01-29');expect(page.locator('#freshness-calendar')).to_contain_text('2027-02-03');expect(page.locator('#freshness-calendar')).to_contain_text('2027-03-11');checks.append('First-time dashboard shows actual included vintage/publication dates and verified planned dates without network or writing status')
   page.locator('#freshness-check').focus();page.keyboard.press('Enter');expect(page.locator('#freshness-status')).to_contain_text('No data was imported or activated');expect(page.locator('#freshness-status')).to_contain_text('no publisher network requests');expect(page.locator('#freshness-calendar')).to_contain_text('Not due at last check');assert (state/'source-check-v1.json').exists();checks.append('Keyboard explicit actual no-due source check, status persisted with no external metadata request')
   page.locator('#workspace-name').fill('Synthetic decision title to exclude');page.locator('#workspace-create').click();expect(page.locator('#workspace-select')).to_contain_text('Synthetic decision title to exclude');page.locator('#question').fill('NZ unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.7%');page.locator('#ask-save').click();expect(page.locator('#workspace-count')).to_contain_text('1 / 40');
   with page.expect_download() as info:page.locator('#freshness-diagnostics').click()
   diagnostic=ROOT/'artifacts/phase7-safe-diagnostics.json';info.value.save_as(diagnostic);raw=diagnostic.read_text();doc=json.loads(raw);assert doc['format']=='skillspulse-safe-diagnostics' and doc['integrity']['observations']==37081 and doc['freshness']['latest_included_period']=='2026-Q3';assert not any(x in raw for x in ['Synthetic decision title to exclude','NZ unemployment rate','csrf',str(p),'127.0.0.1:',BASE.split(':')[-1]+'\\']);assert doc['freshness']['automatically_activated'] is False and len(doc['freshness']['releases'])==7;checks.append('Actual downloaded diagnostic includes official provenance/metrics but excludes saved private board title, original question, token and local paths')
   page.get_by_text('Included release dates and coverage').click();expect(page.locator('#freshness-sources')).to_contain_text('2025-Q4');page.get_by_text('Reviewed operator update / recovery steps').click();expect(page.locator('.freshness-panel')).to_contain_text('Only explicitly activate the exact unchanged receipt');expect(page.locator('.freshness-panel')).to_contain_text('Keep workspace files separately');checks.append('Included historical coverage and explicit non-automatic operator review and rollback guidance visible');page.locator('.freshness-panel').screenshot(path=str(ROOT/'artifacts/phase7-freshness-desktop.png'))
   page.route('**/api/freshness',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"test temporary"}'),times=1);page.locator('#freshness-refresh').click();expect(page.locator('#freshness-status')).to_contain_text('Data status unavailable');expect(page.locator('#freshness-diagnostics')).to_be_disabled();page.locator('#freshness-refresh').click();expect(page.locator('#freshness-status')).to_contain_text('Metadata check complete');checks.append('Temporary status failure does not show stale status, reload restores actual checked state')
   page.locator('#lang').click();expect(page.locator('#freshness-title')).to_have_text('数据新鲜度与安全更新');expect(page.locator('#freshness-status')).to_contain_text('未导入或激活任何数据');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('.freshness-panel').screenshot(path=str(ROOT/'artifacts/phase7-freshness-mobile.png'));checks.append('Chinese 390px responsive status, planned dates and safe diagnostics without horizontal overflow')
   page.close();stop();start();new=BASE;again=page_open(context);expect(again.locator('#freshness-status')).to_contain_text('Metadata check complete');expect(again.locator('#workspace-count')).to_contain_text('1 / 40');assert hashlib.sha256(db.read_bytes()).hexdigest()==dbsha;checks.append('Actual desktop restart on a different port recovers source-check state and existing workspace; database bytes unchanged')
   assert not errors and not outside,(errors,outside);checks.append('Actual Chrome user journey zero page errors and zero unsolicited external requests');browser.close();stop()
 finally:
  if proc is not None and proc.poll() is None:proc.terminate();proc.wait(timeout=10)
  log.close()
report={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'restart_port_changed':old!=new,'database_sha_unchanged':True,'environment':'actual Linux Chrome through desktop entry; no-due UTC calendar, disposable state only; Windows and phone not claimed'};print(json.dumps(report,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase7-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
