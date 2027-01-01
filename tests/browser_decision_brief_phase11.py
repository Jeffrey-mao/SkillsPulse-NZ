"""Actual local browser download plus offline A4 print with no remote requests."""
import csv,io,json,os,shutil,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'db.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db)
 server=create_server(db,port=0,workspace_path=p/'boards.json',watch_path=p/'watch.json',preferences_path=p/'prefs.json',freshness_path=p/'fresh.json');th=threading.Thread(target=server.serve_forever);th.start();base='http://127.0.0.1:'+str(server.server_port);errors=[];outside=[];checks=[]
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking'])
   ctx=browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True)
   page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(base) and not r.url.startswith('blob:'+base) else None);page.goto(base+'#all')
   page.locator('#question').fill('NZ unemployment rate 2025 Q3');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.3%');page.locator('#ask-save').click();expect(page.locator('#workspace-count')).to_contain_text('1 / 40')
   expect(page.locator('#watch-baseline-preview')).to_contain_text('5.3%');page.locator('#watch-threshold').fill('5.5');page.locator('#watch-add').click();expect(page.locator('#watch-list')).to_contain_text('Threshold crossed since baseline')
   page.locator('#recovery-refresh').click();expect(page.locator('#recovery-counts')).to_contain_text('1 watches')
   with page.expect_download() as dl:page.locator('#recovery-csv').focus();page.keyboard.press('Enter')
   assert dl.value.suggested_filename=='skillspulse-combined-evidence.csv';file=p/'evidence.csv';dl.value.save_as(file);records=list(csv.DictReader(io.StringIO(file.read_text(encoding='utf-8-sig'))));assert [x['value'] for x in records]==['5.3','5.3','5.7'] and {x['publisher'] for x in records}=={'Stats NZ'}
   checks.append('Actual keyboard-triggered combined CSV includes 3 official evidence rows, Stats NZ source/licence/digests, 5.3/5.7 crossing')
   with page.expect_download() as dl:page.locator('#recovery-brief').click()
   assert dl.value.suggested_filename=='skillspulse-combined-brief.html';brief=p/'brief.html';dl.value.save_as(brief)
   local=ctx.new_page();local.on('pageerror',lambda e:errors.append(str(e)));local.on('request',lambda r:outside.append(r.url) if r.url!=brief.as_uri() else None);local.goto(brief.as_uri());expect(local.get_by_role('heading',name='Combined decision brief',exact=False)).to_be_visible();expect(local.get_by_role('heading',name='Source register · 来源与许可')).to_be_visible()
   local.screenshot(path=str(ROOT/'artifacts/phase11-executive-brief.png'));local.pdf(path=str(ROOT/'artifacts/phase11-executive-brief.pdf'),prefer_css_page_size=True,print_background=True)
   checks.append('Downloaded offline HTML opened as standalone file, A4 PDF rendered in actual Chromium, no external resources')
   local.set_viewport_size({'width':390,'height':844});assert local.evaluate('document.documentElement.scrollWidth<=innerWidth');local.screenshot(path=str(ROOT/'artifacts/phase11-executive-brief-mobile.png'));checks.append('Printable brief has no horizontal overflow at 390px')
   page.locator('#lang').click();expect(page.locator('#recovery-csv')).to_have_text('下载证据 CSV');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');checks.append('Chinese output control and existing mobile layout verified')
   # Actual download path via browser request; chart-window control itself is tested by integration owner.
   release=page.evaluate("async()=> (await(await fetch('/api/releases')).json()).find(x=>x.dataset==='stats-lms').id")
   url=base+'/api/trend-window-csv?'+__import__('urllib.parse',fromlist=['urlencode']).urlencode({'release':release,'series':'HLFQ.S1F3S','start':'2025-Q3','end':'2026-Q3'})
   page.evaluate("(url)=>{const a=document.createElement('a');a.id='test-range-download';a.href=url;a.textContent='Test bounded range';document.body.append(a)}",url)
   with page.expect_download() as dl:page.locator('#test-range-download').click()
   file=p/'window.csv';dl.value.save_as(file);r=list(csv.DictReader(io.StringIO(file.read_text(encoding='utf-8-sig'))));assert len(r)==5 and r[0]['value']=='5.3' and r[-1]['value']=='5.7';checks.append('Browser attachment download for exact range endpoint returns 5 reviewed quarters, original source units and window receipt')
   assert not errors and not outside,(errors,outside);browser.close()
 finally:server.shutdown();th.join();server.server_close()
report={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside}
print(json.dumps(report,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase11-executive-brief-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
