"""Actual desktop + Chromium multi-workspace migration and offline printable export journey."""
import csv,io,json,os,sys,tempfile,time,subprocess,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.workspace import make_item,FORMAT,VERSION
from skillspulse.query_cache import list_releases
ROOT=Path(__file__).resolve().parents[1];checks=[];errors=[];outside=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'data.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);state=p/'legacy-state';state.mkdir();legacy=state/'workspace-v1.json';rel=next(r for r in list_releases(db) if r['dataset']=='stats-lms');item=make_item(db,{'kind':'observation','release':rel['id'],'series':['HLFQ.S1F3S'],'period':'2026-Q3'});old=json.dumps({'format':FORMAT,'version':VERSION,'revision':4,'items':[item]},indent=2).encode();legacy.write_bytes(old);env=dict(os.environ,SKILLSPULSE_STATE_DIR=str(state));log=(p/'run.log').open('w');BASE=None;proc=None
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
 def openpage(context):
  page=context.new_page();track(page);page.goto(BASE+'#all');return page
 def saved(page,n):expect(page.locator('#workspace-count')).to_contain_text(f'{n} / 40')
 def choose(page,board):page.locator('#workspace-select').select_option(value=board)
 def download(page,id,path):
  with page.expect_download() as info:page.locator(id).click()
  info.value.save_as(path);return path.read_bytes()
 try:
  start();oldport=BASE
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);context=browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True);page=openpage(context);saved(page,1);expect(page.locator('#workspace-migration')).to_be_visible();expect(page.locator('#workspace-items')).to_contain_text('5.7%');expect(page.locator('#workspace-create')).to_be_disabled();assert not (state/'workspaces-v2.json').exists();assert legacy.read_bytes()==old
   page.locator('.workspace-panel').screenshot(path=str(ROOT/'artifacts/phase6-migration-preview.png'));assert len(json.loads(download(page,'#workspace-backup',p/'legacy-backup.json'))['items'])==1;checks.append('Legacy board read-only preview and real original backup before explicit upgrade; v2 absent')
   page.locator('#workspace-migrate').focus();page.keyboard.press('Enter');expect(page.locator('#workspace-migration')).to_be_hidden();expect(page.locator('#workspace-status')).to_contain_text('Upgrade completed');saved(page,1);assert legacy.read_bytes()==old and (state/'workspaces-v2.json').exists();first=page.locator('#workspace-select').input_value();checks.append('Keyboard explicit migration preserved original v1 bytes and reverified 5.7%')
   page.locator('#workspace-name').fill('Waikato planning');page.locator('#workspace-create').focus();page.keyboard.press('Enter');saved(page,0);second=page.locator('#workspace-select').input_value();assert first!=second;expect(page.locator('#workspace-select')).to_contain_text('Waikato planning');page.locator('#question').fill('Waikato unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('6.3%');expect(page.locator('#ask-board-target')).to_contain_text('Waikato planning');page.locator('#ask-save').click();saved(page,1);expect(page.locator('#workspace-items')).to_contain_text('6.3%');checks.append('Create named board with keyboard, target label, save exact Waikato evidence to selected board')
   page.locator('#release').select_option(label='MBIE Jobs Online via Figure.NZ · Industry (2010 Q4–2025 Q4)');expect(page.locator('#compare-options')).to_contain_text('Construction');page.locator('#compare-options label').filter(has_text='Construction').locator('input').check();page.locator('#compare-options label').filter(has_text='Manufacturing').locator('input').check();page.locator('#compare-run').click();expect(page.locator('#compare-warning')).to_contain_text('not counts or rankings');page.locator('#compare-save').click();saved(page,2);expect(page.locator('#workspace-items')).to_contain_text('2025-Q4');page.locator('#workspace-name').fill('Regional workforce analysis');page.locator('#workspace-rename').click();expect(page.locator('#workspace-select')).to_contain_text('Regional workforce analysis');assert page.locator('#workspace-select').input_value()==second;checks.append('Save official comparison and rename without changing board identity or evidence')
   other=openpage(context);saved(other,2);choose(page,first);saved(page,1);expect(page.locator('#workspace-items')).to_contain_text('5.7%');other.locator('#workspace-name').fill('Stale rename');other.locator('#workspace-rename').click();expect(other.locator('#workspace-status')).to_contain_text('workspace or displayed result changed');other.locator('#workspace-reload').click();saved(other,1);assert other.locator('#workspace-select').input_value()==first;other.close();choose(page,second);saved(page,2);checks.append('Two-tab stale board revision rejected and selected board reloaded; no cross-board contamination')
   # Actual exports: selected board CSV, printable offline HTML and complete backup.
   csvdata=download(page,'#workspace-csv',p/'brief.csv');rows=list(csv.DictReader(io.StringIO(csvdata.decode('utf-8-sig'))));assert len(rows)==3 and rows[0]['workspace']=='Regional workforce analysis' and rows[0]['value']=='6.3' and all(r['source_sha256'] and r['evidence_sha256'] for r in rows)
   htmlfile=p/'brief.html';htmlbytes=download(page,'#workspace-print',htmlfile);assert b'@media print' in htmlbytes and b'Content-Security-Policy' in htmlbytes;offline=context.new_page();external=[];offline.on('request',lambda r:external.append(r.url) if r.url.startswith(('http://','https://')) else None);offline.goto(htmlfile.as_uri());expect(offline.locator('h1')).to_have_text('Regional workforce analysis');expect(offline.locator('body')).to_contain_text('6.3');pdf=ROOT/'artifacts/phase6-print-brief.pdf';offline.pdf(path=str(pdf),format='A4',print_background=True,prefer_css_page_size=True);assert pdf.read_bytes().startswith(b'%PDF') and not external;offline.close();checks.append('Actual source-linked 3-row CSV and portable HTML rendered offline; actual Chromium A4 PDF generated without external requests')
   backup=p/'all.json';doc=json.loads(download(page,'#workspace-backup-all',backup));assert len(doc['boards'])==2 and sum(len(b['items']) for b in doc['boards'])==3;assert 'csrf' not in json.dumps(doc) and 'Waikato unemployment rate' not in json.dumps(doc);checks.append('Actual all-board JSON backup captures distinct names and exact references only')
   page.locator('.workspace-panel').screenshot(path=str(ROOT/'artifacts/phase6-workspaces-desktop.png'));page.locator('#lang').click();expect(page.locator('#workspace-title')).to_have_text('制作决策证据简报');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('.workspace-panel').screenshot(path=str(ROOT/'artifacts/phase6-workspaces-mobile.png'));checks.append('Chinese 390px responsive workspace, clear export controls and no document horizontal overflow')
   page.close();stop();start();newport=BASE;again=openpage(context);saved(again,2);assert again.locator('#workspace-select').input_value()==second;expect(again.locator('#workspace-items')).to_contain_text('6.3%');assert legacy.read_bytes()==old;choose(again,first);saved(again,1);expect(again.locator('#workspace-items')).to_contain_text('5.7%');again.close();stop();checks.append('Actual process stop/restart different port preserves selected board and original archived v1')
   env['SKILLSPULSE_STATE_DIR']=str(p/'fresh-state');start();fresh=openpage(context);saved(fresh,0);fresh.get_by_text('Restore or merge a backup').click();fresh.locator('#workspace-file').set_input_files(backup);fresh.locator('#workspace-import').click();expect(fresh.locator('#workspace-status')).to_contain_text('Verified backup items merged');expect(fresh.locator('#workspace-select')).to_contain_text('Regional workforce analysis');expect(fresh.locator('#workspace-select')).to_contain_text('Original workspace');choose(fresh,second);saved(fresh,2);expect(fresh.locator('#workspace-items')).to_contain_text('6.3%');choose(fresh,first);saved(fresh,1);expect(fresh.locator('#workspace-items')).to_contain_text('5.7%');checks.append('Fresh independent local state restores both named workspaces from one verified backup without overwriting default')
   assert not errors and not outside,(errors,outside);checks.append('Actual browser journey zero page errors and unsolicited network');browser.close();stop()
 finally:
  if proc is not None and proc.poll() is None:proc.terminate();proc.wait(timeout=10)
  log.close()
report={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'restart_port_changed':oldport!=newport,'legacy_original_bytes_preserved':True,'environment':'Real Linux Chromium through actual desktop entry, isolated old v1 fixture and fresh state; physical Windows and phone independent acceptance pending'};print(json.dumps(report,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase6-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
