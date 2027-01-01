"""Actual Chromium analyst journey; independent temporary state and real approved source data."""
import os, tempfile, threading, json, csv, hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 root=Path(d); checks=[]; errors=[]; outside=[]; db=ROOT/'data/skillspulse.sqlite3'; original=hashlib.sha256(db.read_bytes()).hexdigest()
 server=create_server(db,port=0,workspace_path=root/'boards.json',watch_path=root/'watch.json',freshness_path=root/'fresh.json',preferences_path=root/'prefs.json');t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
 origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);ctx=b.new_context(viewport={'width':1440,'height':960},accept_downloads=True,reduced_motion='reduce');page=ctx.new_page()
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) else None)
   page.goto(origin+'#all');expect(page.locator('#latest')).to_have_text('2,270,691');expect(page.locator('#analyst-range-status')).to_contain_text('2023-Q4 – 2026-Q3');expect(page.locator('#analyst-window-rows tr')).to_have_count(12)
   geometry=page.evaluate("({left:document.querySelector('.explore-panel').getBoundingClientRect().toJSON(),right:document.querySelector('.chart-panel').getBoundingClientRect().toJSON()})")
   assert geometry['left']['y']==geometry['right']['y'] and geometry['left']['right']<geometry['right']['left'];expect(page.locator('#analyst-source-title')).to_contain_text('Business employment data: September 2026 quarter')
   expect(page.locator('#analyst-point-value')).to_contain_text('2,270,691');expect(page.locator('#analyst-point-context')).to_contain_text('F (final)')
   checks.append('True split analyst layout, default 12 source records, latest filled jobs exact 2,270,691, source and final-status explanation directly visible')
   page.locator('#search').fill('Unemployment rate');res=page.locator('#search-results li').filter(has_text='New Zealand').filter(has_text='Seasonally adjusted').first;expect(res).to_be_visible();res.locator('button').click();expect(page.locator('#latest')).to_have_text('5.7');expect(page.locator('#analyst-source-title')).to_contain_text('Labour market statistics');expect(page.locator('#analyst-point-value')).to_have_text('5.7%')
   page.locator('#analyst-start').select_option('2025-Q1');page.locator('#analyst-end').select_option('2026-Q3');expect(page.locator('#analyst-range-status')).to_contain_text('2025-Q1 – 2026-Q3');expect(page.locator('#analyst-window-rows tr')).to_have_count(7);expect(page.locator('#analyst-range')).to_have_value('custom')
   page.locator('#analyst-point').select_option('2025-Q3');expect(page.locator('#analyst-point-value')).to_have_text('5.3%');expect(page.locator('#analyst-point-context')).to_contain_text('2025-Q3')
   expect(page.locator('#chart .analyst-point.selected')).to_have_attribute('data-period','2025-Q3')
   checks.append('Cross-publication unemployment, exact custom range, selected historical 5.3% unchanged versus latest 5.7%; chart point and keyboard control agree')
   page.locator('#analyst-zero').focus();page.keyboard.press('Space');expect(page.locator('#analyst-zero')).to_be_checked();expect(page.locator('#chart text.axis').first).to_have_text('0');expect(page.locator('#analyst-point-value')).to_have_text('5.3%');page.locator('#analyst-zero').uncheck()
   checks.append('Accessible zero-inclusive y-axis changes scale only, never the official observation')
   page.locator('#analyst-table-button').focus();page.keyboard.press('Enter');expect(page.locator('#analyst-table-view')).to_be_visible();expect(page.locator('#analyst-chart-view')).to_be_hidden();expect(page.locator('#analyst-window-rows tr').filter(has_text='2025-Q3')).to_contain_text('5.3%')
   page.locator('#analyst-chart-button').focus();page.keyboard.press('Enter');expect(page.locator('#analyst-chart-view')).to_be_visible();expect(page.locator('#analyst-point-value')).to_have_text('5.3%')
   checks.append('Keyboard chart/table toggle preserves exact period and selection')
   with page.expect_download() as info:page.locator('#analyst-window-export').click()
   target=root/'range.csv';info.value.save_as(target);rows=list(csv.DictReader(target.open(encoding='utf-8-sig')));assert len(rows)==7 and any('5.3' in row.values() and '2025-Q3' in row.values() for row in rows);assert '97abb87d829a463fc' in target.read_text()
   checks.append('Actual selected-window CSV contains exactly seven official rows, historic value, and exact source hash')
   page.locator('#analyst-start').select_option('2026-Q3');page.locator('#analyst-end').select_option('2025-Q1');expect(page.locator('#analyst-range-status')).to_contain_text('Start quarter must not');expect(page.locator('#analyst-window-export')).to_have_attribute('aria-disabled','true');expect(page.locator('#analyst-window-rows tr')).to_have_count(0);expect(page.locator('#analyst-observation')).to_be_hidden()
   page.locator('#analyst-range').select_option('all');expect(page.locator('#analyst-window-export')).to_have_attribute('aria-disabled','false');assert page.locator('#analyst-window-rows tr').count()>7
   checks.append('Reversed period clears stale point and CSV; full source preset recovers')
   page.locator('#search').fill('建筑 招聘广告');res=page.locator('#search-results li').filter(has_text='MBIE Jobs Online via Figure.NZ · Industry').filter(has_text='Construction').first;expect(res).to_be_visible();res.locator('button').click();expect(page.locator('#latest')).to_have_text('201.23');expect(page.locator('#analyst-source-caveat')).to_contain_text('not vacancy counts');expect(page.locator('#analyst-range-status')).to_contain_text('2025-Q4');expect(page.locator('#analyst-point-value')).to_contain_text('201.23');assert '2026' not in page.locator('#analyst-range-status').inner_text()
   checks.append('Historical construction index only through 2025 Q4, visible index definition and non-vacancy caveat')
   page.locator('#compare-options label').filter(has_text='Construction').locator('input').check();page.locator('#compare-options label').filter(has_text='Manufacturing').locator('input').check();page.locator('#compare-run').click();expect(page.locator('#compare-rows tr').filter(has_text='Manufacturing')).to_contain_text('197.59');expect(page.locator('#compare-rows tr').filter(has_text='Construction')).to_contain_text('201.23')
   checks.append('Actual compatible same-published-quarter construction/manufacturing benchmark')
   page.locator('#search-clear').click();page.locator('#release').select_option('stats-bed-7d35955a17e17a6cbf14');page.locator('#group').select_option('Industry');page.locator('#metric').select_option('Total earnings');page.locator('#adjustment').select_option('Seasonally adjusted');page.locator('#series').select_option('BDCQ.SEA2CS');expect(page.locator('#latest')).to_have_text('—');expect(page.locator('#chart')).to_contain_text('No numeric observations');expect(page.locator('#analyst-range-status')).to_contain_text('12 missing or suppressed');expect(page.locator('#analyst-point-value')).to_have_text('Unavailable');expect(page.locator('#analyst-window-rows tr')).to_have_count(12)
   checks.append('Actual source-suppressed manufacturing earnings remains unavailable, no zero or trend')
   page.locator('#release').select_option(label='MBIE Jobs Online · Sep 2026 annual change (report snapshot)');page.locator('#group').select_option('Region');page.locator('#scope-filter').fill('Auckland');expect(page.locator('#latest')).to_have_text('-2');expect(page.locator('#analyst-point-value')).to_have_text('-2%');expect(page.locator('#analyst-range-note')).to_contain_text('not a time trend');expect(page.locator('#chart .analyst-line')).to_have_count(0);expect(page.locator('#chart .analyst-bar')).to_have_count(1);expect(page.locator('#analyst-window-rows tr')).to_have_count(1)
   checks.append('Actual single-period MBIE -2% snapshot has one bar, no time trend or cross-period extrapolation')
   page.locator('#search-clear').click()
   page.locator('#release').select_option('stats-lms-97abb87d829a463fc3cc');page.locator('#group').select_option('National');page.locator('#metric').select_option('Unemployment rate');page.locator('#adjustment').select_option('Seasonally adjusted');expect(page.locator('#latest')).to_have_text('5.7');page.locator('#lang').click();expect(page.locator('#analyst-source-title')).to_contain_text('Labour market statistics');expect(page.locator('#analyst-range-status')).to_contain_text('显示范围')
   page.locator('.analyst-workspace').evaluate('(el)=>window.scrollTo(0,window.scrollY+el.getBoundingClientRect().top-70)');page.screenshot(path=str(ROOT/'artifacts/phase11-analyst-desktop.png'));page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth');page.locator('#analyst-point').focus();page.keyboard.press('ArrowDown');page.keyboard.press('Enter');expect(page.locator('#analyst-point-context')).to_contain_text('2026-Q2');page.locator('.chart-panel').screenshot(path=str(ROOT/'artifacts/phase11-analyst-mobile.png'))
   checks.append('Chinese mobile 390px: no horizontal overflow, keyboard period inspection, original publication preserved')
   if os.environ.get('SKILLSPULSE_AXE'):
    page.evaluate(Path(os.environ['SKILLSPULSE_AXE']).read_text());ax=page.evaluate("async()=>await axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})")
    assert not ax['violations'],[(x['id'],[n['target'] for n in x['nodes']]) for x in ax['violations']];checks.append('Actual mobile axe selected WCAG 2.x A/AA automated rules: 0 detected violations')
   assert not errors and not outside,(errors,outside); assert hashlib.sha256(db.read_bytes()).hexdigest()==original;checks.append('No page error/external browser network requests; approved DB SHA unchanged')
   b.close()
 finally:server.shutdown();server.server_close();t.join()
 result={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside};(ROOT/'artifacts/phase11-analyst-browser.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(json.dumps(result,ensure_ascii=False,indent=2))
