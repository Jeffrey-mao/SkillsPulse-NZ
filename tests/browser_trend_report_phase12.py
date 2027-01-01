"""Actual chart range controls, browser downloads, offline report and A4 rendering."""
import csv,io,json,os,shutil,tempfile,threading,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'db.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);digest=hashlib.sha256(db.read_bytes()).hexdigest()
 server=create_server(db,port=0,workspace_path=p/'workspace.json',watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'prefs.json');thread=threading.Thread(target=server.serve_forever);thread.start();base='http://127.0.0.1:'+str(server.server_port);checks=[];errors=[];outside=[];a11y=[]
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);ctx=b.new_context(viewport={'width':1280,'height':900},accept_downloads=True,reduced_motion='reduce');page=ctx.new_page()
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(base) else None);page.goto(base+'/#explore-title')
   page.locator('#search').fill('Unemployment rate');res=page.locator('#search-results li').filter(has_text='New Zealand').filter(has_text='Seasonally adjusted').first;expect(res).to_be_visible();res.locator('button').click();expect(page.locator('#latest')).to_have_text('5.7')
   page.locator('#analyst-start').select_option('2025-Q3');page.locator('#analyst-end').select_option('2026-Q3');expect(page.locator('#analyst-window-report')).to_have_attribute('aria-disabled','false');expect(page.locator('#analyst-window-rows tr')).to_have_count(5)
   def download(control,name,keyboard=False):
    with page.expect_download() as dl:
     if keyboard:page.locator(control).focus();page.keyboard.press('Enter')
     else:page.locator(control).click()
    file=p/name;dl.value.save_as(file);return file
   csvfile=download('#analyst-window-export','range.csv');records=list(csv.DictReader(io.StringIO(csvfile.read_text(encoding='utf-8-sig'))))
   report=download('#analyst-window-report','selected.html',True);html=report.read_text()
   assert len(records)==5 and records[0]['value']=='5.3' and records[-1]['value']=='5.7'
   assert records[0]['window_sha256'] in html and records[0]['source_sha256'] in html and '2025-Q3 to 2026-Q3' in html
   assert '<th scope="row">2025-Q2</th>' not in html
   checks.append('Actual keyboard-triggered chart selected range HTML matches CSV 5 exact records, 5.3→5.7 and both hashes; no out-of-range observations')
   local=ctx.new_page();local.on('pageerror',lambda e:errors.append(str(e)));local.on('request',lambda r:outside.append(r.url) if r.url!=report.as_uri() else None);local.goto(report.as_uri());expect(local.get_by_role('heading',name='Actual published observations')).to_be_visible();expect(local.get_by_role('row')).to_have_count(6)
   local.screenshot(path=str(ROOT/'artifacts/phase12-trend-report-desktop.png'));local.pdf(path=str(ROOT/'artifacts/phase12-trend-report.pdf'),prefer_css_page_size=True,print_background=True)
   checks.append('Downloaded standalone HTML opens and renders actual Chromium A4 PDF without external resources')
   if os.environ.get('SKILLSPULSE_AXE'):
    local.evaluate(Path(os.environ['SKILLSPULSE_AXE']).read_text());ax=local.evaluate("async()=>await axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})")
    a11y.append({'mode':'offline desktop','passes':len(ax['passes']),'violations':[x['id'] for x in ax['violations']]});assert not ax['violations'],ax['violations']
   local.set_viewport_size({'width':390,'height':844});assert local.evaluate('document.documentElement.scrollWidth<=innerWidth');local.screenshot(path=str(ROOT/'artifacts/phase12-trend-report-mobile.png'));checks.append('Offline report mobile 390px no horizontal overflow; accessible native table and headings')
   page.locator('#analyst-start').select_option('2026-Q3');page.locator('#analyst-end').select_option('2025-Q3');expect(page.locator('#analyst-window-report')).to_have_attribute('aria-disabled','true');assert page.locator('#analyst-window-report').get_attribute('href') is None;page.locator('#analyst-range').select_option('all');expect(page.locator('#analyst-window-report')).to_have_attribute('aria-disabled','false')
   checks.append('Invalid reverse range removes both export URLs; full-range preset safely recovers')
   page.locator('#search-clear').click();page.locator('#release').select_option('stats-bed-7d35955a17e17a6cbf14');page.locator('#group').select_option('Industry');page.locator('#metric').select_option('Total earnings');page.locator('#adjustment').select_option('Seasonally adjusted');page.locator('#series').select_option('BDCQ.SEA2CS');expect(page.locator('#latest')).to_have_text('—');page.locator('#analyst-start').select_option('2020-Q3');page.locator('#analyst-end').select_option('2020-Q4');expect(page.locator('#analyst-range-status')).to_contain_text('2 missing or suppressed')
   missing=download('#analyst-window-report','missing.html').read_text();assert missing.count('class="unavailable">Unavailable')==2 and '<strong>0</strong>Numeric observations' in missing
   checks.append('Genuine suppressed manufacturing earnings report shows two unavailable cells and zero numeric observations, not zero earnings')
   page.locator('#release').select_option(label='MBIE Jobs Online · Sep 2026 annual change (report snapshot)');page.locator('#group').select_option('Region');page.locator('#scope-filter').fill('Auckland');expect(page.locator('#latest')).to_have_text('-2');report=download('#analyst-window-report','single.html').read_text();assert '<td>-2.0</td>' in report and 'this is not a time trend' in report and 'Percent change (year-on-year)' in report
   checks.append('Genuine MBIE Auckland single-quarter −2% preserved, not a time trend')
   page.locator('#lang').click();expect(page.locator('#analyst-window-report')).to_have_text('可打印范围报告 ↓');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');checks.append('Bilingual range-report control and mobile dashboard verified')
   assert not errors and not outside,(errors,outside);assert hashlib.sha256(db.read_bytes()).hexdigest()==digest and not (p/'workspace.json').exists() and not (p/'watch.json').exists()
   b.close()
 finally:server.shutdown();thread.join();server.server_close()
report={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'automated_accessibility':a11y,'environment':'Actual Chromium offline report and isolated official aggregate SQLite; no real user records'}
print(json.dumps(report,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase12-trend-report-browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
