"""Clean public-data demo: actual reviewed occupation and downloaded two-row CSV.

No personal state, no external requests, no source inference. Output location may be
specified using SKILLSPULSE_DEMO_OUTPUT; it is not the user's workspaces.
"""
import csv,hashlib,json,os,shutil,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.desktop import VERSION
from skillspulse.server import create_server
from skillspulse.census_occupation import SOURCE_SHA,LOGICAL_SHA
ROOT=Path(__file__).resolve().parents[1]
out=Path(os.environ.get('SKILLSPULSE_DEMO_OUTPUT',str(ROOT/'artifacts')));out.mkdir(exist_ok=True,parents=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
with tempfile.TemporaryDirectory() as td:
 p=Path(td);db=p/'skillspulse.sqlite3';ref=p/'census-occupation.sqlite3'
 for target in (db,ref):shutil.copy2(ROOT/'data'/target.name,target)
 before=(sha(db),sha(ref));errors=[];outside=[]
 server=create_server(db,port=0,workspace_path=p/'boards.json',freshness_path=p/'fresh.json',watch_path=p/'watch.json',preferences_path=p/'prefs.json')
 t=threading.Thread(target=server.serve_forever,daemon=True);t.start();origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking'])
   page=b.new_page(viewport={'width':1360,'height':920},accept_downloads=True,reduced_motion='reduce')
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) and not r.url.startswith('blob:'+origin) else None)
   page.goto(origin);expect(page.locator('#latest')).to_have_text('2,270,691')
   expect(page.locator('#occupation-example-waikato-auckland')).to_be_visible()
   page.locator('#occupation-example-waikato-auckland').focus();page.keyboard.press('Enter')
   expect(page.locator('#occupation-value')).to_have_text('2,286')
   expect(page.locator('#occupation-comparison-rows')).to_contain_text('17,826')
   expect(page.locator('#occupation-result-title')).to_contain_text('2613')
   expect(page.locator('#occupation-value-status')).to_contain_text('2023-03-07')
   expect(page.locator('#occupation-source')).to_contain_text('Stats NZ via Figure.NZ')
   expect(page.locator('#occupation-source a').first).to_have_attribute('href','https://figure.nz/table/93JjK3JipxibN5z0')
   expect(page.locator('#occupation-context-rows')).to_be_hidden()
   expect(page.locator('#occupation-context-warnings')).to_be_hidden()
   expect(page.locator('#occupation-context-rows article')).to_have_count(0)
   checks.append('One keyboard action from a clean profile reaches the exact reviewed Waikato/Auckland 2613 Census comparison; no stale context.')
   page.set_viewport_size({'width':1360,'height':1900})
   page.evaluate('window.scrollTo(0,0)');page.mouse.click(70,78)
   page.screenshot(path=str(out/'occupation-2613-waikato-auckland.png'),full_page=True,animations='disabled')
   with page.expect_download() as ev:page.locator('#occupation-export-compare').click()
   csvpath=out/'occupation-2613-waikato-auckland.csv';ev.value.save_as(str(csvpath))
   with csvpath.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.DictReader(f))
   assert [(r['region_code'],r['value']) for r in rows]==[('Waikato Region','2286'),('Auckland Region','17826')],rows
   assert all(r['occupation_code']=='2613' and r['reference_date']=='2023-03-07' and r['occupation']=='Software and applications programmers' and r['unit']=='Count of employed census usually resident people aged 15+' and r['geographic_basis']=='Region of usual residence' and r['sex']=='Total sex' and r['status']=='published' and r['source_sha256']==SOURCE_SHA and r['snapshot_logical_sha256']==LOGICAL_SHA and r['licence']=='https://creativecommons.org/licenses/by/4.0/' for r in rows)
   assert len({r['display_sha256'] for r in rows})==1
   checks.append('Real downloaded two-row CSV agrees with screen and independent Figure.NZ chart; retains exact date, source units, geography, total sex, licence, source/logical/display SHA.')
   page.locator('#occupation-context-open').focus();page.keyboard.press('Enter');expect(page.locator('#occupation-context-rows [data-region="Waikato Region"] article')).to_have_count(4);expect(page.locator('#occupation-context-rows [data-region="Auckland Region"] article')).to_have_count(4)
   assert (sha(db),sha(ref))==before and not (p/'boards.json').exists() and not (p/'watch.json').exists()
   assert not errors and not outside,(errors,outside)
   checks.append('Second keyboard action reviews independently defined later aggregates; no personal workspace/watches created, DB hashes unchanged or outside browser requests.')
   b.close()
 finally:server.shutdown();server.server_close();t.join()
receipt={'version':VERSION,'passed':len(checks),'checks':checks,'figurenZ_independent_chart':'https://figure.nz/chart/rlmskaBmJeRbeoTw','comparison_display_sha256':rows[0]['display_sha256'],'source_sha256':SOURCE_SHA,'logical_sha256':LOGICAL_SHA,'quarterly_db_sha256':before[0],'census_db_sha256':before[1],'files':{f.name:{'bytes':f.stat().st_size,'sha256':sha(f)} for f in (csvpath,out/'occupation-2613-waikato-auckland.png')},'page_errors':errors,'external_requests':outside}
(out/'phase15-demo-receipt.json').write_text(json.dumps(receipt,indent=2))
print(json.dumps(receipt,indent=2))
