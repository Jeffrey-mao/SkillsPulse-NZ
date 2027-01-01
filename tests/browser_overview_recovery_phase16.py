"""Actual clean first-run Overview loading, error, and explicit retry."""
import json,os,shutil,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);db=p/'skillspulse.sqlite3';shutil.copy2(ROOT/'data'/db.name,db);shutil.copy2(ROOT/'data/census-occupation.sqlite3',p/'census-occupation.sqlite3')
 server=create_server(db,port=0,workspace_path=p/'boards.json',preferences_path=p/'prefs.json')
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 origin=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking'])
   page=b.new_page(viewport={'width':1360,'height':920});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));held=[]
   page.route('**/api/overview',lambda r:held.append(r));page.goto(origin);page.wait_for_timeout(100);assert len(held)==1
   expect(page.locator('#national-error')).to_contain_text('Loading');expect(page.locator('#national-cards article')).to_have_count(0);expect(page.locator('#national-retry')).to_be_hidden()
   held[0].fulfill(status=503,content_type='application/json',body='{}');expect(page.locator('#national-error')).to_contain_text('unavailable');expect(page.locator('#national-retry')).to_be_visible();expect(page.locator('#national-cards article')).to_have_count(0)
   page.screenshot(path=str(ROOT/'artifacts/phase16-overview-error.png'));page.unroute('**/api/overview')
   page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844});expect(page.locator('#national-retry')).to_contain_text('重试');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   page.locator('#national-retry').focus();page.keyboard.press('Enter');expect(page.locator('#national-cards article')).to_have_count(4);expect(page.locator('#national-cards')).to_contain_text('5.7%');expect(page.locator('#national-cards')).to_contain_text('2,270,691');expect(page.locator('#national-retry')).to_be_hidden();expect(page.locator('#national-error')).to_have_text('')
   assert not errors,errors;page.screenshot(path=str(ROOT/'artifacts/phase16-overview-recovered.png'));b.close()
 finally:server.shutdown();server.server_close();thread.join()
out={'passed':3,'checks':['Startup loading shows no placeholder figures','Actual 503 displays explicit retry and zero cards','Chinese 390px keyboard retry restores four exact official indicators without page errors']}
(ROOT/'artifacts/phase16-overview-recovery.json').write_text(json.dumps(out,indent=2));print(out)
