"""Real user journey through Windows-equivalent local desktop entry, with isolated state."""
import json,os,sys,tempfile,time,subprocess,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];checks=[];errors=[];outside=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'data.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);env=dict(os.environ,SKILLSPULSE_STATE_DIR=str(p/'state'));log=(p/'run.log').open('w');BASE=None;proc=None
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
 def track(page):
  page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith('blob:'+BASE) else None)
 try:
  start();old=BASE
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);context=browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True);page=context.new_page();track(page);page.goto(BASE+'#all');expect(page.locator('#workspace-count')).to_contain_text('0 / 40');page.keyboard.press('Tab');expect(page.get_by_text('Skip to main content')).to_be_focused();page.keyboard.press('Enter');expect(page.locator('#main-content')).to_be_focused();checks.append('Keyboard skip to main content, empty board and no write on entry')
   page.locator('#question').fill('NZ unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.7%');page.locator('#ask-save').focus();page.keyboard.press('Enter');expect(page.locator('#ask-save-status')).to_contain_text('Evidence saved');expect(page.locator('#workspace-count')).to_contain_text('1 / 40');expect(page.locator('#workspace-items')).to_contain_text('5.7%');expect(page.locator('#workspace-items')).to_contain_text('2026-Q3');checks.append('Keyboard save exact published answer, source/date preserved')
   page.locator('#question').fill('MBIE NZ unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-result')).to_have_attribute('data-state','unsupported');expect(page.locator('#ask-save')).to_be_hidden();checks.append('Unsupported query cannot save stale preceding answer')
   page.locator('#release').select_option(label='MBIE Jobs Online via Figure.NZ · Industry (2010 Q4–2025 Q4)');expect(page.locator('#compare-options')).to_contain_text('Construction');page.locator('#compare-options label').filter(has_text='Construction').locator('input').check();page.locator('#compare-options label').filter(has_text='Manufacturing').locator('input').check();page.locator('#compare-run').click();expect(page.locator('#compare-warning')).to_contain_text('not counts or rankings of absolute demand');page.locator('#compare-save').click();expect(page.locator('#workspace-count')).to_contain_text('2 / 40');expect(page.locator('#workspace-items')).to_contain_text('201.23');expect(page.locator('#workspace-items')).to_contain_text('2025-Q4');checks.append('Save like-for-like comparison with actual common period pinned');page.locator('#compare-period').fill('2099-Q1');page.locator('#compare-run').click();expect(page.locator('#compare-result')).to_be_visible();expect(page.locator('#compare-save')).to_be_disabled();expect(page.locator('#compare-rows')).to_contain_text('Not published');checks.append('Unpublished requested future comparison shows missing and cannot be saved')
   page.locator('#workspace-title').scroll_into_view_if_needed();page.locator('#workspace-panel' if page.locator('#workspace-panel').count() else '.workspace-panel').screenshot(path=str(ROOT/'artifacts/phase5-workspace-desktop.png'))
   with page.expect_download() as info:page.locator('#workspace-report').click()
   report=Path(info.value.path()).read_text();assert '5.7' in report and '201.23' in report and 'Source file SHA-256' in report and 'Evidence SHA-256' in report and 'Relative indices compare changes' in report
   with page.expect_download() as info:page.locator('#workspace-backup').click()
   backup=Path(p/'backup.json');info.value.save_as(backup);doc=json.loads(backup.read_text());assert len(doc['items'])==2 and 'csrf' not in json.dumps(doc) and 'question' not in json.dumps(doc);checks.append('Real browser evidence Markdown and minimal JSON backup downloads')
   second=context.new_page();track(second);second.goto(BASE+'#all');expect(second.locator('#workspace-count')).to_contain_text('2 / 40');page.locator('[data-board-remove]').first.click();expect(page.get_by_role('button',name='Confirm removal')).to_be_focused();page.get_by_role('button',name='Cancel').click();expect(page.locator('#workspace-count')).to_contain_text('2 / 40');page.locator('[data-board-remove]').first.click();page.get_by_role('button',name='Confirm removal').click();expect(page.locator('#workspace-count')).to_contain_text('1 / 40');second.locator('[data-board-remove]').first.click();second.get_by_role('button',name='Confirm removal').click();expect(second.locator('#workspace-status')).to_contain_text('workspace or displayed result changed');second.locator('#workspace-reload').click();expect(second.locator('#workspace-count')).to_contain_text('1 / 40');second.close();checks.append('Removal confirmation/cancel and two-window conflict recovery')
   page.get_by_text('Restore or merge a backup').click();page.locator('#workspace-file').set_input_files(backup);page.locator('#workspace-import').click();expect(page.locator('#workspace-count')).to_contain_text('2 / 40');expect(page.locator('#workspace-status')).to_contain_text('Verified backup items merged');checks.append('Explicit backup merge restores removed item without replacing others')
   page.route('**/api/workspace',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"test"}'),times=1);page.locator('#workspace-reload').click();expect(page.locator('#workspace-status')).to_contain_text('unavailable');expect(page.locator('#workspace-backup')).to_be_disabled();page.locator('#workspace-reload').click();expect(page.locator('#workspace-count')).to_contain_text('2 / 40');checks.append('Temporary workspace service error clears stale state and reload recovers')
   page.locator('#lang').click();expect(page.locator('#workspace-title')).to_have_text('制作决策证据简报');expect(page.locator('#workspace-items')).to_contain_text('原始来源已核验');expect(page.locator('#workspace-items')).to_contain_text('5.7%');page.set_viewport_size({'width':390,'height':844});page.locator('#workspace-title').scroll_into_view_if_needed();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('.workspace-panel').screenshot(path=str(ROOT/'artifacts/phase5-workspace-mobile.png'));checks.append('Chinese language, narrow viewport, no horizontal document overflow')
   page.close();stop();start();new=BASE;again=context.new_page();track(again);again.goto(BASE+'#all');expect(again.locator('#workspace-count')).to_contain_text('2 / 40');expect(again.locator('#workspace-items')).to_contain_text('5.7%');expect(again.locator('#workspace-items')).to_contain_text('201.23');checks.append('Actual desktop process stopped and restarted; local workspace recovered at new port')
   assert not errors and not outside,(errors,outside);checks.append('No script exceptions or unsolicited network requests');browser.close();stop()
 finally:
  if proc is not None and proc.poll() is None:proc.terminate();proc.wait(timeout=10)
  log.close()
report={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'port_changed':old!=new,'environment':'Actual Linux Chromium through desktop entry, independent temporary state and DB; no physical phone or final Windows package test'};print(json.dumps(report,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase5-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
