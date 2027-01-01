"""Phase21 browser regression, approved official records and controlled stale transport."""
import os,threading,tempfile,shutil,json,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];checks=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'skillspulse.sqlite3';census=p/'census-occupation.sqlite3'
 for f in (db,census):shutil.copy2(ROOT/'data'/f.name,f)
 sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before=[sha(db),sha(census)]
 server=create_server(db,port=0,workspace_path=p/'boards.json',watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'prefs.json')
 t=threading.Thread(target=server.serve_forever,daemon=True);t.start();origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking']);page=b.new_page(viewport={'width':1320,'height':900},accept_downloads=True);errors=[];outside=[]
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) and not r.url.startswith('blob:'+origin) else None)
   page.goto(origin+'#all');expect(page.locator('#latest')).to_have_text('2,270,691')
   page.locator('#release').select_option('stats-bed-7d35955a17e17a6cbf14');expect(page.locator('#group option').filter(has_text='Territorial authority')).to_have_count(1)
   page.locator('#group').select_option('Territorial authority');page.locator('#metric').select_option('Filled jobs (workplace location based)');page.locator('#adjustment').select_option('Actual')
   for x in ('BDCQ.SEE3999A','BDCQ.SEE3063A'):page.locator('#compare-options input[value="'+x+'"]').check()
   page.locator('#compare-period').fill('2026-Q3');page.locator('#compare-run').click();expect(page.locator('#compare-period-label')).to_contain_text('2026-Q3')
   row=page.locator('#compare-rows tr').filter(has_text='Ashburton');expect(row).to_contain_text('16,421');expect(page.locator('#compare-coverage')).to_contain_text('do not compare');expect(row.locator('svg.compare-bar')).to_have_count(0);expect(page.locator("#compare-coverage")).to_contain_text("No comparison bars");expect(page.locator("#compare-save")).to_be_disabled()
   page.locator('#compare-result').screenshot(path=str(ROOT/'artifacts/phase21-after-not-common.png'));checks.append('Requested non-common 2026Q3 shows source evidence but no comparative bar or Save for Ashburton 16421 against missing Area Outside')
   page.locator('#compare-period').fill('2011-Q2');page.locator('#compare-run').click();expect(page.locator('#compare-period-label')).to_contain_text('2011-Q2');expect(page.locator('#compare-save')).to_be_enabled();expect(page.locator('#compare-export')).to_be_visible();expect(page.locator('#compare-coverage')).to_contain_text('Numeric values: 1/2');expect(page.locator('#compare-rows tr').filter(has_text='Area Outside')).to_contain_text('Suppressed (F)');expect(page.locator('#compare-rows svg')).to_have_count(0);checks.append('Common published quarter with a real suppressed observation remains exportable/saveable, but no misleading one-value comparison bars')
   page.route('**/api/compare-csv?*',lambda r:r.fulfill(status=409,content_type='application/json',body='{}'),times=1);page.locator('#compare-export').click();expect(page.locator('#compare-export-status')).to_contain_text('changed');expect(page.locator('#compare-result')).to_be_hidden();expect(page.locator('#compare-save')).to_be_disabled();expect(page.locator('#compare-export')).to_be_hidden();expect(page.locator('#compare-rows tr')).to_have_count(0);expect(page.locator('#compare-source')).to_have_text('');assert page.locator('#compare-export').get_attribute('href') is None
   page.locator('#compare-export-status').screenshot(path=str(ROOT/'artifacts/phase21-after-stale.png'));checks.append('Controlled stale export 409 clears old rows, source, href and Save; retry status remains visible');page.locator('#compare-run').click();expect(page.locator('#compare-result')).to_be_visible();expect(page.locator('#compare-save')).to_be_enabled()
   page.locator('#compare-change-details summary').click();expect(page.locator('#compare-change-start')).to_be_enabled();page.locator('#compare-change-start').select_option('2011-Q2');page.locator('#compare-change-end').select_option('2011-Q3');page.locator('#compare-change-run').click();expect(page.locator('#compare-change-period-label')).to_contain_text('2011-Q2 → 2011-Q3')
   page.route('**/api/compare-change-csv?*',lambda r:r.fulfill(status=503,content_type='application/json',body='{}'),times=1);page.locator('#compare-change-download').click();expect(page.locator('#compare-change-export-status')).to_contain_text('source unavailable');expect(page.locator('#compare-change-result')).to_be_hidden();expect(page.locator('#compare-change-download')).to_be_hidden();expect(page.locator('#compare-change-source')).to_have_text('');expect(page.locator('#compare-change-rows tr')).to_have_count(0);assert page.locator('#compare-change-download').get_attribute('href') is None;checks.append('Controlled source unavailable 503 clears old endpoint result, source and download; recovery explicit')
   page.locator('#group').select_option('Industry');page.locator('#metric').select_option('Total earnings');page.locator('#adjustment').select_option('Actual')
   for x in ('BDCQ.SEA2CA','BDCQ.SEA2EA'):page.locator('#compare-options input[value="'+x+'"]').check()
   page.locator('#compare-period').fill('2026-Q3');page.locator('#compare-run').click();expect(page.locator('#compare-period-label')).to_contain_text('2026-Q3');expect(page.locator('#compare-rows tr').filter(has_text='Manufacturing')).to_contain_text('4,915.272882')
   expect(page.locator('#compare-period-label')).to_contain_text('Actual');expect(page.locator('#compare-source')).to_contain_text('2026-12-08');expect(page.locator('#compare-rows tr').filter(has_text='Manufacturing')).to_contain_text('BDCQ.SEA2CA');expect(page.locator('#compare-rows svg')).to_have_count(2)
   with page.expect_download() as ev:page.locator('#compare-export').click()
   import csv
   f=p/'single.csv';ev.value.save_as(f);records=list(csv.DictReader(f.open(encoding='utf-8-sig')));m=next(r for r in records if r['series']=='BDCQ.SEA2CA');assert (m['value'],m['period'],m['adjustment'],m['published'],m['export_verification'])==('4915.272882','2026-Q3','Actual','2026-12-08','matched_display'),m
   page.locator('#compare-result').screenshot(path=str(ROOT/'artifacts/phase21-after-precision.png'));checks.append('Actual Manufacturing 4915.272882 NZD million keeps exact numeric precision, source publication date, adjustment and traceable series ID')
   page.route('**/api/compare?*',lambda r:r.fulfill(status=503,content_type='application/json',body='{}'),times=1);page.locator('#compare-run').click();expect(page.locator('#compare-message')).to_contain_text('Could not load');page.locator('#lang').click();expect(page.locator('#compare-message')).to_contain_text('无法读取');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   checks.append('Controlled 503 distinguished from incompatible selection, bilingual state preserved through mobile switch')
   page.locator('#compare-run').focus();page.keyboard.press('Enter');expect(page.locator('#compare-result')).to_be_visible();expect(page.locator('#compare-rows')).to_contain_text('4,915.272882');page.locator('#compare-result').screenshot(path=str(ROOT/'artifacts/phase21-after-mobile.png'))
   page.locator('#lang').click();page.set_viewport_size({'width':1320,'height':900})
   # Reject mismatched but successful HTTP payloads without exposing incorrect figures.
   def wrong_row(route):
    original=route.fetch();data=original.json();data['rows'].reverse();route.fulfill(response=original,json=data)
   page.route('**/api/compare?*',wrong_row,times=1);page.locator('#compare-run').click();expect(page.locator('#compare-message')).to_contain_text('did not match');expect(page.locator('#compare-result')).to_be_hidden();expect(page.locator('#compare-rows tr')).to_have_count(0)
   checks.append('Synthetic successful response with wrong ordered selection rejected; actual mobile keyboard retry restores same source')
   page.locator('#compare-run').click();expect(page.locator('#compare-result')).to_be_visible()
   page.locator('#compare-change-start').select_option('2025-Q3');page.locator('#compare-change-end').select_option('2026-Q3');page.locator('#compare-change-run').click();expect(page.locator('#compare-change-rows tr').filter(has_text='Manufacturing')).to_contain_text('+191.205195');expect(page.locator('#compare-change-source')).to_contain_text('2026-12-08')
   with page.expect_download() as ev:page.locator('#compare-change-download').click()
   import csv
   f=p/'changes.csv';ev.value.save_as(f);rows=list(csv.DictReader(f.open(encoding='utf-8-sig')));m=next(r for r in rows if r['series']=='BDCQ.SEA2CA');assert (m['start_period'],m['end_period'],m['start_value'],m['end_value'],m['delta'],m['delta_unit'],m['export_verification'])==('2025-Q3','2026-Q3','4724.067687','4915.272882','191.205195','NZD million','matched_display'),m
   checks.append('Actual two-quarter earnings endpoints and difference exact in UI and matching real CSV, publication date visible')
   # A save completes exactly the requested historical evidence; do not attach its completion to a newer displayed result.
   page.locator('#compare-period').fill('2025-Q3');page.locator('#compare-run').click();expect(page.locator('#compare-period-label')).to_contain_text('2025-Q3');expect(page.locator('#compare-save')).to_be_enabled()
   pending=[];page.route('**/api/workspace',lambda r:pending.append(r) if r.request.method=='POST' else r.continue_());page.locator('#compare-save').click();page.wait_for_timeout(150);assert len(pending)==1;held=pending.pop();saved=held.fetch();assert saved.ok
   page.locator('#compare-period').fill('2026-Q3');page.locator('#compare-run').click();expect(page.locator('#compare-period-label')).to_contain_text('2026-Q3');expect(page.locator('#compare-save-status')).to_have_text('')
   held.fulfill(response=saved);page.unroute('**/api/workspace');expect(page.locator('#workspace-count')).to_contain_text('1 / 40');expect(page.locator('#workspace-items')).to_contain_text('2025-Q3');expect(page.locator('#compare-period-label')).to_contain_text('2026-Q3');expect(page.locator('#compare-save-status')).to_have_text('');expect(page.locator('#compare-save')).to_be_enabled()
   page.locator('#compare-result').screenshot(path=str(ROOT/'artifacts/phase21-after-save-completion.png'));checks.append('Actual controlled old save commits original 2025-Q3 evidence only; delayed completion does not mislabel newer 2026-Q3 result')
   assert not errors and not outside and [sha(db),sha(census)]==before,(errors,outside);b.close()
 finally:server.shutdown();server.server_close();t.join()
res={'passed':len(checks),'checks':checks,'fixture':'controlled stale/503 transport; actual approved official data comparison','errors':errors,'outside_requests':outside};(ROOT/'artifacts/phase21-compare-browser.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
