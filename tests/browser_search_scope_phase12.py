"""Actual independent browser verification: catalogue search is not an applied analytical filter."""
import json,os,tempfile,threading,time,statistics,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
 p=Path(directory);checks=[];errors=[];outside=[];db=ROOT/'data/skillspulse.sqlite3';snapshot=hashlib.sha256(db.read_bytes()).hexdigest()
 server=create_server(db,port=0,workspace_path=p/'boards.json',watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'prefs.json');thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);page=b.new_page(viewport={'width':1440,'height':960},reduced_motion='reduce')
   page.on('pageerror',lambda error:errors.append(str(error)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) else None)
   page.goto(origin+'/#explore-title');expect(page.locator('#latest')).to_have_text('2,270,691');old=page.locator('#series').input_value();oldCSV=page.locator('#download').get_attribute('href')
   start=time.perf_counter();page.locator('#search').fill('unemployment rate');expect(page.locator('#search-results-status')).to_contain_text('published indicators found');cold=round((time.perf_counter()-start)*1000,2)
   expect(page.locator('#latest')).to_have_text('2,270,691');expect(page.locator('#series')).to_have_value(old);expect(page.locator('#download')).to_have_attribute('href',oldCSV)
   checks.append('Typed global catalogue query does not replace active exact 2,270,691 source series or full CSV')
   page.locator('#search').fill('NOT-AN-OFFICIAL-TOPIC');expect(page.locator('#search-results-status')).to_contain_text('No results');expect(page.locator('#latest')).to_have_text('2,270,691');expect(page.locator('#download')).to_have_attribute('href',oldCSV)
   checks.append('Unsupported catalogue query is explicit yet preserves already selected evidence')
   times=[]
   for q in ('jobs','unemployment rate','制造业','建筑 招聘广告','Waikato','employment rate','hourly earnings','Auckland'):
    start=time.perf_counter();page.locator('#search').fill(q);expect(page.locator('#search-results-status')).to_contain_text('published indicators found');expect(page.locator('#search-results li').first).to_be_visible();times.append(round((time.perf_counter()-start)*1000,2))
   expect(page.locator('#latest')).to_have_text('2,270,691')
   checks.append('Eight warm English/Chinese catalogue queries maintain the active analysis')
   page.locator('#search').fill('unemployment rate');row=page.locator('#search-results li').filter(has_text='New Zealand').filter(has_text='Seasonally adjusted').first;expect(row).to_be_visible();row.locator('button').click();expect(page.locator('#latest')).to_have_text('5.7');expect(page.locator('#scope-filter')).to_have_value('')
   checks.append('Explicit catalogue result opens exact unemployment series and resets only local scope filter')
   page.locator('#search-clear').click();expect(page.locator('#search-results-panel')).to_be_hidden();expect(page.locator('#latest')).to_have_text('5.7')
   page.locator('#release').select_option('stats-bed-7d35955a17e17a6cbf14');page.locator('#group').select_option('Region');page.locator('#metric').select_option('Filled jobs');page.locator('#adjustment').select_option('Actual');page.locator('#scope-filter').fill('Waikato');expect(page.locator('#series')).to_have_value('BDCQ.SED1RCA');expect(page.locator('#latest')).to_have_text('220,519')
   page.locator('#scope-filter').fill('NOT-A-SCOPE');expect(page.locator('#latest')).to_have_text('—');expect(page.locator('#download')).to_have_attribute('aria-disabled','true');expect(page.locator('#filter-info')).to_contain_text('No matching scopes')
   page.locator('#scope-filter').fill('a');expect(page.locator('#series')).to_have_value('');expect(page.locator('#filter-info')).to_contain_text('Choose a matching scope');expect(page.locator('#download')).to_have_attribute('aria-disabled','true')
   page.locator('#series').select_option('BDCQ.SED1RCA');expect(page.locator('#latest')).to_have_text('220,519')
   checks.append('Local filter resolves exact Waikato 220,519; nonexistent and ambiguous scope disable stale evidence until explicit selection')
   page.locator('#search').fill('construction advertisement');expect(page.locator('#search-results li').first).to_be_visible();expect(page.locator('#latest')).to_have_text('220,519');expect(page.locator('#scope-filter')).to_have_value('a')
   page.locator('#scope-filter-clear').click();expect(page.locator('#scope-filter')).to_have_value('');expect(page.locator('#latest')).to_have_text('220,519')
   checks.append('Local and global searches reset independently with no implicit chart change')
   # Reordered network delivery cannot revive results for an earlier query.
   second=b.new_page(viewport={'width':1100,'height':800});second.on('pageerror',lambda error:errors.append(str(error)));second.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) else None);held=[]
   second.route('**/api/catalog?release=stats-lms-*',lambda route:held.append(route))
   second.goto(origin+'/#explore-title');expect(second.locator('#latest')).to_have_text('2,270,691');second.locator('#search').fill('unemployment rate');
   # Wait for the actual intercepted request; fixed sleep was unreliable under concurrent QA.
   deadline=time.monotonic()+5
   while not held and time.monotonic()<deadline:second.wait_for_timeout(50)
   assert held,'expected delayed official catalogue request was not intercepted'
   second.locator('#search').fill('construction advertisement');second.wait_for_timeout(150)
   for r in held:r.continue_()
   expect(second.locator('#search-results-status')).to_contain_text('published indicators found');expect(second.locator('#search-results li').first).to_contain_text('Construction');expect(second.locator('#search-results li').first).not_to_contain_text('Unemployment rate');expect(second.locator('#latest')).to_have_text('2,270,691');second.close()
   checks.append('Actual delayed catalogue response after a newer query cannot replace newer results or active analysis')
   page.locator('#lang').click();expect(page.locator('#scope-filter-help')).to_contain_text('不会更改当前图表');page.locator('#search').fill('制造业');expect(page.locator('#search-results li').first).to_be_visible();expect(page.locator('#latest')).to_have_text('220,519');page.locator('.analyst-workspace').evaluate('(el)=>window.scrollTo(0,window.scrollY+el.getBoundingClientRect().top-70)');page.screenshot(path=str(ROOT/'artifacts/phase12-search-after.png'));page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('#scope-filter').focus();expect(page.locator('#scope-filter')).to_be_focused()
   checks.append('Chinese mobile preserves separate scope and catalogue controls; keyboard focus, no horizontal overflow')
   assert not errors and not outside,(errors,outside);assert hashlib.sha256(db.read_bytes()).hexdigest()==snapshot
   checks.append('No page errors, unsolicited network requests or database byte changes')
   b.close()
 finally:server.shutdown();server.server_close();thread.join()
 result={'passed':len(checks),'checks':checks,'cold_query_ms':cold,'warm_queries_ms':times,'warm_median_ms':statistics.median(times),'warm_max_ms':max(times),'page_errors':errors,'outside_requests':outside}
 (ROOT/'artifacts/phase12-search-browser.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
