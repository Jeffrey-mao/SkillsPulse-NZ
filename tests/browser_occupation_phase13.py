"""Real Chromium occupation profile/compare and digest-bound CSV export."""
import csv, os, threading, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
SHA='d502ab394f2e3677adc969f9a71a7684aee5cddab7c0ba23ae23f8243e8388e5'
with tempfile.TemporaryDirectory() as folder:
    temp=Path(folder);errors=[];outside=[]
    server=create_server(ROOT/'data/skillspulse.sqlite3',port=0,workspace_path=temp/'boards.json',watch_path=temp/'watch.json',freshness_path=temp/'fresh.json',preferences_path=temp/'prefs.json')
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    origin=f'http://127.0.0.1:{server.server_address[1]}'
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking'])
            page=browser.new_page(viewport={'width':1360,'height':920},accept_downloads=True)
            page.on('pageerror',lambda exc:errors.append(str(exc)))
            page.on('request',lambda req:outside.append(req.url) if not req.url.startswith(origin) else None)
            page.goto(origin)
            expect(page.locator('#latest')).to_have_text('2,270,691')
            baseline=page.locator('#series').input_value()
            page.locator('.section-nav a[href="#occupation-title"]').focus();page.keyboard.press('Enter')
            expect(page.locator('#occupation-panel')).to_be_visible()
            expect(page.locator('#occupation-status')).to_contain_text('Choose an occupation')
            expect(page.locator('#occupation-coverage')).to_contain_text('358')
            expect(page.locator('#occupation-coverage')).to_contain_text('291')
            page.locator('#occupation-search').fill('软件开发');expect(page.locator('#occupation-code option').filter(has_text='2613')).to_have_count(1)
            page.locator('#occupation-search').fill('software developer')
            expect(page.locator('#occupation-code option').filter(has_text='2613')).to_have_count(1)
            page.locator('#occupation-search').fill('2613')
            expect(page.locator('#occupation-code option')).to_have_count(2)
            page.locator('#occupation-code').select_option('2613')
            page.locator('#occupation-region').select_option('Waikato Region')
            page.locator('#occupation-peer').select_option('Total New Zealand')
            page.locator('#occupation-review').focus();page.keyboard.press('Enter')
            expect(page.locator('#occupation-result-title')).to_contain_text('2613')
            expect(page.locator('#occupation-status')).to_contain_text('Exact Census evidence reviewed')
            expect(page.locator('#occupation-value')).to_have_text('2,286')
            expect(page.locator('#occupation-comparison-rows')).to_contain_text('38,946')
            expect(page.locator('#occupation-value-status')).to_contain_text('2023-03-07')
            expect(page.locator('#occupation-source')).to_contain_text(SHA)
            expect(page.locator('#occupation-limitations') if page.locator('#occupation-limitations').count() else page.locator('.occupation-limitations')).to_contain_text('16.3%')
            expect(page.locator('#series')).to_have_value(baseline)
            for which,wanted in [('profile',1),('compare',2)]:
                with page.expect_download() as event:page.locator('#occupation-export-'+which).click()
                dl=event.value;target=temp/(which+'.csv');dl.save_as(target)
                with target.open(encoding='utf-8-sig',newline='') as handle: rows=list(csv.DictReader(handle))
                assert len(rows)==wanted and all(x['reference_date']=='2023-03-07' and x['source_sha256']==SHA and x['occupation_code']=='2613' for x in rows),rows
                assert [x['value'] for x in rows]==(['2286'] if wanted==1 else ['2286','38946']),rows
            page.locator('#occupation-panel').evaluate('(el)=>window.scrollTo(0,window.scrollY+el.getBoundingClientRect().top-70)');page.screenshot(path=str(ROOT/'artifacts/phase13-occupation-desktop.png'))
            page.locator('#lang').click();expect(page.locator('#occupation-title')).to_have_text('职业就业概况');expect(page.locator('#occupation-value')).to_have_text('2,286')
            page.locator('#lang').click()
            page.locator('#occupation-search').fill('invalid no match')
            expect(page.locator('#occupation-result')).to_be_hidden()
            expect(page.locator('#occupation-review')).to_be_disabled()
            expect(page.locator('#occupation-export-profile')).to_be_disabled()
            # Find a real confidential value from the exact reviewed dataset, not a fabricated fixture.
            import urllib.request,json
            with urllib.request.urlopen(origin+'/api/occupation/catalog') as r: c=json.load(r)
            # Known confidential Waikato occupation discovered from the pinned public raw CSV, verified at run time.
            with (ROOT/'data/reference/figure-nz-census-occupation-region-sex-2023.csv').open(encoding='utf-8-sig',newline='') as raw:
                hidden=next(x for x in csv.DictReader(raw) if x['Region Code']=='Waikato Region' and x['Sex']=='Total' and x['Unit']=='Count' and x['Null Reason']=='confidential' and any(o['code']==x['Occupation Code'] for o in c['occupations']))
            page.locator('#occupation-search').fill(hidden['Occupation Code']);page.locator('#occupation-code').select_option(hidden['Occupation Code'])
            page.locator('#occupation-peer').select_option('')
            page.locator('#occupation-review').click();expect(page.locator('#occupation-value')).to_have_text('Unavailable (not zero)')
            expect(page.locator('#occupation-value-status')).to_contain_text('Confidential / suppressed')
            page.route('**/api/occupation/profile?*',lambda route:route.abort())
            page.locator('#occupation-review').click();expect(page.locator('#occupation-status')).to_contain_text('Could not verify the evidence')
            expect(page.locator('#occupation-result')).to_be_hidden()
            page.unroute('**/api/occupation/profile?*')
            page.locator('#occupation-review').click();expect(page.locator('#occupation-result')).to_be_visible()
            page.set_viewport_size({'width':375,'height':820})
            page.locator('#occupation-panel').screenshot(path=str(ROOT/'artifacts/phase13-occupation-mobile.png'))
            assert page.locator('#occupation-panel').evaluate('el=>el.scrollWidth<=el.clientWidth+2')
            page.locator('.section-nav a[href="#overview"]').click();expect(page.locator('#latest')).to_have_text('2,270,691')
            assert not errors,errors
            assert not outside,outside
            browser.close()
        print('PASS: actual Census profile/compare and CSV, published confidential missing, bilingual, failure retry, mobile, preserved quarterly selection, no external requests or JS errors')
    finally:
        server.shutdown();server.server_close();thread.join()
