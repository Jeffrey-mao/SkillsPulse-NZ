"""Real browser verification of restoring an exact old saved observation into Explore."""
import csv,hashlib,json,os,sqlite3,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
from skillspulse.workspace import make_item
from skillspulse.workspace_catalog import new_board,CATALOG_FORMAT,CATALOG_VERSION
from skillspulse.db import list_releases,catalog,trend

ROOT=Path(__file__).resolve().parents[1]; db=ROOT/'data/skillspulse.sqlite3'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest(); original=sha(db)
rels={r['dataset']:r['id'] for r in list_releases(db)}
lms=next(x for x in catalog(db,rels['stats-lms']) if x['metric']=='Unemployment rate' and x['grp']=='National' and x['adjustment']=='Seasonally adjusted')
with sqlite3.connect(db) as c:
    missing_id,missing_period=c.execute('select series_id,period from observations where release_id=? and value is null limit 1',(rels['stats-bed'],)).fetchone()
def item(dataset,sid,period):return make_item(db,{'kind':'observation','release':rels[dataset],'series':[sid],'period':period})
a=item('stats-lms',lms['id'],'2020-Q3')
missing=item('stats-bed',missing_id,missing_period)
bad=item('stats-lms',lms['id'],'2025-Q3');bad['digest']='f'*64
obs=trend(db,rels['stats-lms'],lms['id'])['observations']
assert next(x['value'] for x in obs if x['period']=='2020-Q3')==5.2 and obs[-1]['value']==5.7
assert '2020-Q3' not in [x['period'] for x in obs[-12:]]
checks=[];errors=[];outside=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d);board=new_board('QA revisit original data',items=[a,missing,bad]);empty_board=new_board('QA empty')
 doc={'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'revision':1,'active_id':board['id'],'boards':[board,empty_board],'migration':None}
 path=p/'w.json';path.write_text(json.dumps(doc));original_ws=path.read_bytes()
 server=create_server(db,port=0,workspace_path=path,legacy_workspace_path=p/'legacy.json',
                      watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'pref.json')
 threading.Thread(target=server.serve_forever,daemon=True).start();origin=f'http://127.0.0.1:{server.server_port}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking'])
   page=browser.new_page(viewport={'width':1440,'height':960},reduced_motion='reduce',accept_downloads=True)
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(origin) and not r.url.startswith('blob:'+origin) else None)
   pending=[]
   page.route('**/api/catalog?*',lambda r:pending.append(r),times=1)
   page.goto(origin+'#workspace-title');expect(page.locator('.workspace-item')).to_have_count(3)
   expect(page.locator('#release option[value="'+rels['stats-lms']+'"]')).to_have_count(1)
   button=lambda i:page.locator('.workspace-item[data-item-id="'+i['id']+'"] [data-workspace-open]')
   expect(button(a)).to_be_disabled();assert len(pending)==1
   pending[0].continue_()
   expect(button(a)).to_be_enabled();expect(button(bad)).to_be_disabled()
   checks.append('Delayed initial Explore catalogue keeps reopen disabled until the initial load completes; unresolved remains disabled')
   button(a).focus();page.keyboard.press('Enter')
   expect(page.locator('html')).to_have_attribute('data-active-view','analysis')
   expect(page.locator('#release')).to_have_value(rels['stats-lms'])
   expect(page.locator('#series')).to_have_value(lms['id'])
   expect(page.locator('#analyst-range')).to_have_value('custom')
   expect(page.locator('#analyst-point')).to_have_value('2020-Q3')
   expect(page.locator('#analyst-end')).to_have_value('2020-Q3')
   expect(page.locator('#analyst-point-value')).to_have_text('5.2%')
   expect(page.locator('#analyst-point-context')).to_contain_text('2020-Q3')
   expect(page.locator('#latest')).to_have_text('5.7')
   expect(page.locator('#analyst-observation')).to_be_focused()
   assert path.read_bytes()==original_ws
   checks.append('Keyboard reopens verified 2020-Q3 5.2% outside default range, exact original release and series; 2026-Q3 latest 5.7 remains independently labelled; focus reaches observation')
   page.locator('.section-nav a[href="#workspace-title"]').click()
   button(missing).click()
   expect(page.locator('html')).to_have_attribute('data-active-view','analysis')
   expect(page.locator('#analyst-point')).to_have_value(missing_period)
   expect(page.locator('#analyst-point-value')).to_have_text('Unavailable')
   assert path.read_bytes()==original_ws
   checks.append('Verified missing saved cell opens its exact original quarter as unavailable, never zero/latest')
   page.locator('.section-nav a[href="#workspace-title"]').click()
   # Corrupt just the synthetic saved digest after initial display; ref and revision remain unchanged.
   changed=json.loads(path.read_text());changed['boards'][0]['items'][0]['digest']='e'*64
   path.write_text(json.dumps(changed))
   button(a).click()
   expect(page.locator('#workspace-status')).to_contain_text('changed')
   expect(page.locator('html')).to_have_attribute('data-active-view','workspace')
   expect(button(a)).to_be_disabled()
   assert path.read_text()==json.dumps(changed)
   checks.append('Fresh workspace read detects stale digest even when revision is unchanged; no navigation or number substitution')
   path.write_bytes(original_ws);page.locator('#workspace-reload').click();expect(button(a)).to_be_enabled()
   latest=page.request.get(origin+'/api/workspace').json()
   response=page.request.post(origin+'/api/workspace',headers={'X-SkillsPulse-Workspace':latest['csrf']},
                              data={'action':'rename_board','revision':latest['revision'],'board_id':latest['active_id'],'name':'QA changed revision'})
   assert response.ok
   button(a).click();expect(page.locator('#workspace-status')).to_contain_text('changed')
   expect(page.locator('html')).to_have_attribute('data-active-view','workspace')
   expect(page.locator('.workspace-item')).to_have_count(0)
   page.locator('#workspace-reload').click();expect(button(a)).to_be_enabled()
   current_ws=path.read_bytes()
   checks.append('Concurrent board revision is detected before replacing temporary Explore selection; reload restores references')
   def alter(route):
    r=route.fetch();data=r.json()
    if data['series']['id']==lms['id']:
     for o in data['observations']:
      if o['period']=='2020-Q3':o['value']=99.9
    route.fulfill(response=r,json=data)
   page.route('**/api/trend?*',alter)
   button(a).click();expect(page.locator('#workspace-status')).to_contain_text('could not be reopened')
   expect(page.locator('html')).to_have_attribute('data-active-view','workspace')
   page.unroute('**/api/trend?*')
   assert path.read_bytes()==current_ws
   checks.append('Altered trend response with identical series identity but differing saved value is rejected; no stale or wrong observation opened')
   page.evaluate("""id=>{document.querySelector('[data-item-id="'+id+'"] [data-workspace-open]').click();document.querySelector('.section-nav a[href="#overview"]').click()}""",a['id'])
   expect(page.locator('html')).to_have_attribute('data-active-view','overview')
   page.wait_for_timeout(500);expect(page.locator('html')).to_have_attribute('data-active-view','overview')
   page.locator('.section-nav a[href="#workspace-title"]').click();expect(button(a)).to_be_enabled()
   checks.append('Navigating away during a reopen prevents delayed automatic navigation or stale loading state')
   page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844})
   expect(button(a)).to_have_text('在数据探索中打开已保存季度')
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   button(a).focus();page.keyboard.press('Enter')
   expect(page.locator('html')).to_have_attribute('data-active-view','analysis')
   expect(page.locator('#analyst-point')).to_have_value('2020-Q3')
   expect(page.locator('#analyst-point-value')).to_have_text('5.2%')
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   (ROOT/'artifacts').mkdir(exist_ok=True);page.screenshot(path=str(ROOT/'artifacts/reopen-saved-quarter-mobile.png'))
   assert not errors and not outside and sha(db)==original and path.read_bytes()==current_ws,(errors,outside)
   checks.append('Chinese 390px keyboard and exact saved point; no overflow, browser errors, outside requests or mutation of source/saved state')
   page.locator('.section-nav a[href="#workspace-title"]').click()
   page.locator('#workspace-search').fill('2020-Q3')
   expect(page.locator('.workspace-item')).to_have_count(1)
   with page.expect_download() as downloaded:page.locator('#workspace-view-export').click()
   csv_path=p/'view.csv';downloaded.value.save_as(csv_path)
   with csv_path.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
   assert len(rows)==1 and rows[0]['item_id']==a['id'] and rows[0]['value']=='5.2' and rows[0]['evidence_sha256']==a['digest']
   assert rows[0]['export_scope']=='current_view' and rows[0]['exported_item_count']=='1' and rows[0]['workspace_item_count']=='3'
   assert path.read_bytes()==current_ws
   checks.append('After reopening exact historical evidence and returning, filtered CSV exports the same saved 5.2 value and digest only; workspace bytes unchanged')
   page.locator('#workspace-view-clear').click()
   page.locator('#workspace-select').select_option(empty_board['id'])
   expect(page.locator('#workspace-select')).to_have_value(empty_board['id'])
   expect(page.locator('.workspace-empty')).to_have_count(1)
   expect(page.locator('[data-workspace-open]')).to_have_count(0)
   page.locator('#workspace-select').select_option(board['id'])
   expect(button(a)).to_be_enabled()
   assert len(json.loads(path.read_text())['boards'][0]['items'])==3 and sha(db)==original and not errors and not outside
   checks.append('Empty workspace shows a clear empty state with no impossible reopen action; explicitly switching back preserves original references')
   browser.close()
 finally:server.shutdown();server.server_close()
print(json.dumps({'passed':len(checks),'checks':checks,'page_errors':errors,'external_requests':outside},ensure_ascii=False,indent=2))
