"""Real local desktop and threshold review browser workflow with disposable files."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1];checks=[];errors=[];outside=[];a11y=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'snapshot.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);db_sha=hashlib.sha256(db.read_bytes()).hexdigest();state=p/'state';env=dict(os.environ,SKILLSPULSE_STATE_DIR=str(state));proc=None;log=(p/'desktop.log').open('w');BASE=None
 cmd=lambda op:[sys.executable,'-m','skillspulse.desktop',op,'--db',str(db),'--no-browser','--port','0']
 def start():
  global proc,BASE
  proc=subprocess.Popen(cmd('start'),env=env,cwd=ROOT,stdout=log,stderr=log)
  for _ in range(100):
   r=subprocess.run(cmd('status'),env=env,cwd=ROOT,capture_output=True,text=True)
   try:
    info=json.loads(r.stdout)
    if info.get('running'):BASE=info['url'];return
   except ValueError:pass
   time.sleep(.1)
  raise RuntimeError('desktop startup failed')
 def stop():
  r=subprocess.run(cmd('stop'),env=env,cwd=ROOT,capture_output=True,text=True,timeout=30);assert r.returncode==0 and proc.wait(timeout=15)==0
 def page_open(ctx):
  page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(BASE) and not r.url.startswith('blob:'+BASE) else None);page.goto(BASE);return page
 def audit(page,mode):
  path=os.environ.get('SKILLSPULSE_AXE')
  if not path:return
  page.evaluate(Path(path).read_text());r=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})");a11y.append({'mode':mode,'passes':len(r['passes']),'violations':[x['id'] for x in r['violations']],'manual_categories':[x['id'] for x in r['incomplete']]});assert not r['violations'],a11y[-1]
 try:
  start();old=BASE
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);ctx=browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True)
   page=page_open(ctx);expect(page.locator('#watch-status')).to_contain_text('No publisher requests');expect(page.locator('#watch-add')).to_be_disabled();assert not (state/'watch-v1.json').exists();checks.append('Actual first use watch read only with no baseline and no state writes')
   page.locator('#question').fill('NZ unemployment rate 2025 Q3');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.3%');page.locator('#ask-save').click();expect(page.locator('#workspace-count')).to_contain_text('1 / 40');expect(page.locator('#watch-item option')).to_contain_text('2025-Q3');board_sha=hashlib.sha256((state/'workspaces-v2.json').read_bytes()).hexdigest()
   page.locator('#watch-threshold').fill('5.5');page.locator('#watch-add').click();expect(page.locator('#watch-list')).to_contain_text('Threshold crossed since baseline');expect(page.locator('#watch-list')).to_contain_text('5.3');expect(page.locator('#watch-list')).to_contain_text('5.7');assert board_sha==hashlib.sha256((state/'workspaces-v2.json').read_bytes()).hexdigest();checks.append('Actual saved 2025-Q3 baseline 5.3 and latest 2026-Q3 5.7 cross explicit 5.5; board bytes untouched')
   with page.expect_download() as info:page.locator('#watch-export').click()
   output=p/'download.md';info.value.save_as(output);text=output.read_text();assert all(x in text for x in ('5.3','5.7','2025-Q3','2026-Q3','crossed','Source SHA-256','Evidence SHA-256')) and 'NZ unemployment rate 2025 Q3' not in text;checks.append('Actual digest-bound brief download includes both observed values, source/evidence hashes, no original question')
   page.locator('#watch-list details').first.locator('summary').click();page.locator('#watch-title').scroll_into_view_if_needed();page.locator('#watch-title').focus();audit(page,'desktop-en');page.locator('section[aria-labelledby=watch-title]').screenshot(path=str(ROOT/'artifacts/phase9-watch-desktop.png'));page.locator('#lang').click();expect(page.locator('#watch-title')).to_have_text('审核阈值关注');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');audit(page,'mobile-zh');page.locator('section[aria-labelledby=watch-title]').screenshot(path=str(ROOT/'artifacts/phase9-watch-mobile.png'));checks.append('Bilingual mobile and desktop watch view with selected automated accessibility checks')
   page.locator('#question').fill('NZ unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.7%');page.locator('#ask-save').click();expect(page.locator('#workspace-count')).to_contain_text('2 / 40');page.locator('#watch-item').select_option(index=1);page.locator('#watch-threshold').fill('5.5');page.locator('#watch-add').click();expect(page.locator('#watch-list')).to_contain_text('没有更新且可比的已审核季度');checks.append('Latest-quarter baseline is not falsely called a crossing')
   board_final=hashlib.sha256((state/'workspaces-v2.json').read_bytes()).hexdigest();watch_final=hashlib.sha256((state/'watch-v1.json').read_bytes()).hexdigest();page.close();stop();start();again=page_open(ctx);expect(again.locator('#watch-list')).to_contain_text('Threshold crossed since baseline');again.locator('#lang').click();expect(again.locator('#watch-list')).to_contain_text('相对基准跨越阈值');expect(again.locator('#watch-list')).to_contain_text('没有更新且可比的已审核季度');assert old!=BASE and board_final==hashlib.sha256((state/'workspaces-v2.json').read_bytes()).hexdigest() and watch_final==hashlib.sha256((state/'watch-v1.json').read_bytes()).hexdigest();checks.append('Actual desktop restart onto different port restores both watch rules and original workspace bytes')
   again.get_by_role('button',name='移除关注').first.click();again.get_by_role('button',name='取消',exact=True).click();expect(again.locator('#watch-summary')).to_contain_text('2 / 24');again.get_by_role('button',name='移除关注').first.click();again.get_by_role('button',name='确认移除').click();expect(again.locator('#watch-summary')).to_contain_text('1 / 24');assert board_final==hashlib.sha256((state/'workspaces-v2.json').read_bytes()).hexdigest();checks.append('Explicit local rule removal and cancel leave board untouched')
   assert not errors and not outside,(errors,outside);assert hashlib.sha256(db.read_bytes()).hexdigest()==db_sha;checks.append('No page errors, unsolicited network, or database byte changes');browser.close();stop()
 finally:
  if proc and proc.poll() is None:proc.terminate();proc.wait(timeout=10)
  log.close()
out={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'accessibility':a11y,'environment':'Actual Linux Chrome via desktop entry, isolated state and official snapshot; no external notifications or native Windows claim'}
print(json.dumps(out,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase9-watch-browser.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
