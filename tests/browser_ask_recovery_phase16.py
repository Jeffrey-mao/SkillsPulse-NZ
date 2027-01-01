"""A clean first-run Ask → exact evidence → brief; stale/failure recovery."""
import hashlib,json,os,shutil,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
checks=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'skillspulse.sqlite3';ref=p/'census-occupation.sqlite3'
 for f in (db,ref):shutil.copy2(ROOT/'data'/f.name,f)
 sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before=(sha(db),sha(ref))
 server=create_server(db,port=0,workspace_path=p/'boards.json',watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'prefs.json')
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking']);page=b.new_page(viewport={'width':1360,'height':920},accept_downloads=True);errors=[];outside=[]
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) and not r.url.startswith('blob:'+origin) else None)
   page.goto(origin);expect(page.locator('#latest')).to_have_text('2,270,691');page.get_by_role('button',name='View evidence: Unemployment rate').focus();page.keyboard.press('Enter')
   expect(page.locator('#ask-value')).to_have_text('5.7%');expect(page.locator('#ask-save')).to_be_enabled();expect(page.locator('#ask-report')).to_be_visible()
   page.screenshot(path=str(ROOT/'artifacts/phase16-ask-verified.png'))
   def cleared():
    expect(page.locator('#ask-value')).to_have_text('—');expect(page.locator('#ask-evidence dt')).to_have_count(0);expect(page.locator('#ask-evidence dd')).to_have_count(0);expect(page.locator('#ask-summary')).to_have_text('');expect(page.locator('#ask-source')).to_be_hidden();expect(page.locator('#ask-report')).to_be_hidden();assert page.locator('#ask-report').get_attribute('href') is None;assert page.locator('#ask-source').get_attribute('href') is None;expect(page.locator('#ask-save')).to_be_hidden();expect(page.locator('#insight-box')).to_be_hidden();expect(page.locator('#insight-message')).to_have_text('')
   page.locator('#question').fill('Waikato unemployment rate');cleared();expect(page.locator('#ask-state')).to_contain_text('Question changed');checks.append('Editing a verified answer clears all actual stale values, source links, report receipt and save controls before submit')
   # Delayed older response cannot reappear after editing.
   pending=[]
   page.route('**/api/question?*',lambda route:pending.append(route))
   page.locator('#ask-submit').click();expect(page.locator('#ask-result')).to_have_attribute('data-state','loading')
   page.wait_for_timeout(100);assert len(pending)==1
   response=pending[0].fetch();page.locator('#question').fill('average hourly earnings manufacturing');pending[0].fulfill(response=response);page.wait_for_timeout(100);cleared()
   page.unroute('**/api/question?*');checks.append('Older in-flight official answer cannot reappear after input edit')
   page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('NZ$41.65 / hour');expect(page.locator('#ask-evidence')).to_contain_text('Stats NZ')
   with page.expect_download() as ev:page.locator('#ask-report').click()
   f=p/'evidence.md';ev.value.save_as(f);doc=f.read_text();assert '41.65' in doc and 'SHA-256' in doc and '2026-Q3' in doc
   checks.append('Actual supported manufacturing hourly mean and evidence report with exact period and hash')
   page.route('**/api/report?*',lambda r:r.fulfill(status=409,content_type='application/json',body='{}'),times=1)
   page.locator('#ask-report').click();expect(page.locator('#report-status')).to_contain_text('changed or expired');cleared();expect(page.locator('#ask-retry')).to_be_visible();page.locator('#ask-retry').focus();page.keyboard.press('Enter');expect(page.locator('#ask-value')).to_have_text('NZ$41.65 / hour');checks.append('Stale report response clears verified data and actions; keyboard retry recovers current evidence')
   page.route('**/api/report?*',lambda r:r.fulfill(status=503,content_type='application/json',body='{}'),times=1)
   page.locator('#ask-report').click();cleared();expect(page.locator('#ask-retry')).to_be_visible();page.locator('#ask-retry').click();expect(page.locator('#ask-value')).to_have_text('NZ$41.65 / hour')
   page.locator('#question').fill('doctor salary');page.locator('#ask-submit').click();expect(page.locator('#ask-result')).to_have_attribute('data-state','unsupported');cleared();expect(page.locator('#ask-guidance')).to_be_visible();expect(page.locator('#ask-guidance')).to_contain_text('published indicator');checks.append('Unsupported salary question has no stale evidence; clear next action and known published examples')
   page.locator('#question').fill('Waikato unemployment rate');page.route('**/api/question?*',lambda r:r.fulfill(status=503,content_type='application/json',body='{}'),times=1);page.locator('#ask-submit').click();expect(page.locator('#ask-state')).to_have_text('Could not load statistical data.');cleared();expect(page.locator('#ask-retry')).to_be_visible()
   page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844});expect(page.locator('#ask-retry')).to_contain_text('重试');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('#ask-retry').click();expect(page.locator('#ask-value')).to_have_text('6.3%');page.locator('#ask-save').focus();page.keyboard.press('Enter');expect(page.locator('#ask-save-status a')).to_be_visible();page.locator('#ask-save-status a').focus();page.keyboard.press('Enter');expect(page.locator('#workspace-items')).to_contain_text('6.3%')
   with page.expect_download() as ev:page.locator('#workspace-print').click()
   f=p/'brief.html';ev.value.save_as(f);body=f.read_text();assert '6.3' in body and '2026-Q3' in body and 'Stats NZ' in body
   page.screenshot(path=str(ROOT/'artifacts/phase16-first-workspace-mobile.png'));checks.append('Chinese mobile error retry, keyboard save and navigation to first printable Workspace evidence brief; source/date verified')
   # The server may complete a previously selected save after a local question edit;
   # the saved original evidence is valid but its success banner must not attach to the new draft.
   page.locator('.section-nav a[href="#ask-title"]').click();page.locator('#question').fill('NZ unemployment rate 2025 Q3');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.3%')
   held=[]
   page.route('**/api/workspace',lambda route:held.append(route) if route.request.method=='POST' else route.continue_())
   page.locator('#ask-save').click();page.wait_for_timeout(100);assert len(held)==1
   response=held[0].fetch();page.locator('#question').fill('NZ unemployment rate');held[0].fulfill(response=response);page.unroute('**/api/workspace')
   expect(page.locator('#workspace-count')).to_contain_text('2 / 40');expect(page.locator('#ask-save-status')).to_have_text('');cleared();checks.append('In-flight explicitly requested save completes only original evidence; stale completion status cannot attach to a new draft')

   assert not errors and not outside,(errors,outside);assert (sha(db),sha(ref))==before
   checks.append('No page errors or outside browser network; both approved DB bytes unchanged, only disposable user workspace')
   b.close()
 finally:server.shutdown();server.server_close();thread.join()
 result={'passed':len(checks),'checks':checks,'errors':errors,'outside_requests':outside}
 (ROOT/'artifacts/phase16-ask-recovery.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
