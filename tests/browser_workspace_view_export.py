"""Real Chromium current-view handoff regression with official data and synthetic saved state."""
import csv
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect
from skillspulse.server import create_server
from skillspulse.workspace import make_item
from skillspulse.workspace_catalog import new_board, CATALOG_FORMAT, CATALOG_VERSION
from skillspulse.db import list_releases, catalog

ROOT=Path(__file__).resolve().parents[1]
db=ROOT/'data/skillspulse.sqlite3'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
original=sha(db)
rels={r['dataset']:r['id'] for r in list_releases(db)}
lms=next(x for x in catalog(db,rels['stats-lms']) if x['metric']=='Unemployment rate'
         and x['grp']=='National' and x['adjustment']=='Seasonally adjusted')
hist=next(x for x in catalog(db,rels['mbie-historical-industry']) if 'Manufacturing' in x['label'])
def item(dataset,series,period,stamp):
    result=make_item(db,{'kind':'observation','release':rels[dataset],'series':[series['id']],'period':period})
    result['created_at']=stamp
    return result

a=item('stats-lms',lms,'2026-Q3','2026-12-01T00:00:00+00:00')
b=item('mbie-historical-industry',hist,'2025-Q4','2026-12-02T00:00:00+00:00')
stale=item('stats-lms',lms,'2025-Q3','2026-12-03T00:00:00+00:00')
stale['digest']='f'*64
checks=[];errors=[];outside=[]
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    board=new_board('QA source-filter handoff',items=[a,b,stale])
    ws=p/'w.json'
    ws.write_text(json.dumps({'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'revision':1,
                              'active_id':board['id'],'boards':[board],'migration':None}))
    ws_original=sha(ws)
    server=create_server(db,port=0,workspace_path=ws,legacy_workspace_path=p/'legacy.json',
                         watch_path=p/'watch.json',freshness_path=p/'fresh.json',preferences_path=p/'pref.json')
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin=f'http://127.0.0.1:{server.server_port}'
    def download(page,selector,name,expected):
        with page.expect_download() as dl:page.locator(selector).click()
        assert dl.value.suggested_filename==expected
        path=p/name;dl.value.save_as(path)
        with path.open(encoding='utf-8-sig') as source:return list(csv.DictReader(source))
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,
                                       args=['--no-sandbox','--disable-background-networking'])
            page=browser.new_page(viewport={'width':1440,'height':960},accept_downloads=True,reduced_motion='reduce')
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda req:outside.append(req.url) if not req.url.startswith(origin) and not req.url.startswith('blob:'+origin) else None)
            page.goto(origin+'#workspace-title')
            expect(page.locator('.workspace-item')).to_have_count(3)
            expect(page.locator('#workspace-csv')).to_have_text('Download whole workspace CSV ↓')
            expect(page.locator('#workspace-view-export')).to_have_text('Download current view CSV ↓')
            page.locator('#workspace-search').fill('Figure.NZ')
            expect(page.locator('#workspace-view-count')).to_have_text('Showing 1 of 3')
            expect(page.locator('.workspace-item')).to_have_attribute('data-item-id',b['id'])
            focused=download(page,'#workspace-view-export','focused.csv','skillspulse-workspace-view.csv')
            assert [r['item_id'] for r in focused]==[b['id']]
            assert focused[0]['source_sha256'] and focused[0]['evidence_sha256']==b['digest']
            assert focused[0]['export_scope']=='current_view' and focused[0]['exported_item_count']=='1' and focused[0]['workspace_item_count']=='3'
            checks.append('Actual source search displays 1/3; current-view CSV contains only that exact published reference and scope metadata')
            full=download(page,'#workspace-csv','full.csv','skillspulse-workspace.csv')
            assert [r['item_id'] for r in full]==[a['id'],b['id'],stale['id']]
            assert 'export_scope' not in full[0]
            with page.expect_download() as dl:page.locator('#workspace-backup').click()
            backup=p/'whole.json';dl.value.save_as(backup);assert len(json.loads(backup.read_text())['items'])==3
            assert sha(ws)==ws_original
            checks.append('Explicit full CSV and backup still include all original saved items without modifying state')
            page.locator('#workspace-search').fill('')
            page.locator('#workspace-sort').select_option('newest')
            expected_ids=page.locator('.workspace-item').evaluate_all('(es)=>es.map(e=>e.dataset.itemId)')
            assert expected_ids==[stale['id'],b['id'],a['id']]
            newest=download(page,'#workspace-view-export','newest.csv','skillspulse-workspace-view.csv')
            assert [r['item_id'] for r in newest]==expected_ids
            page.locator('#workspace-view-filter').select_option('unresolved')
            expect(page.locator('.workspace-item')).to_have_count(1)
            unresolved=download(page,'#workspace-view-export','unresolved.csv','skillspulse-workspace-view.csv')
            assert unresolved[0]['item_id']==stale['id'] and unresolved[0]['value']=='' and unresolved[0]['evidence_state']=='unverified'
            checks.append('Sorted view follows actual card order; unresolved reference asserts no numeric value')
            page.locator('#workspace-search').fill('no-matching-source')
            expect(page.locator('#workspace-view-export')).to_be_disabled()
            page.locator('#workspace-view-clear').click()
            expect(page.locator('#workspace-view-export')).to_be_enabled()
            checks.append('Empty filtered view cannot export; clear restores button')
            latest=page.request.get(origin+'/api/workspace').json()
            r=page.request.post(origin+'/api/workspace',headers={'X-SkillsPulse-Workspace':latest['csrf']},
                                data={'action':'rename_board','revision':latest['revision'],'board_id':latest['active_id'],'name':'Updated QA board'})
            assert r.ok
            with page.expect_response(lambda r:'/api/workspace/export?' in r.url) as response:
                page.locator('#workspace-view-export').click()
            assert response.value.status==409
            expect(page.locator('#workspace-status')).to_contain_text('Reload')
            expect(page.locator('#workspace-view-export')).to_be_disabled()
            page.locator('#workspace-reload').click()
            expect(page.locator('#workspace-count')).to_contain_text('3 / 40')
            expect(page.locator('#workspace-view-export')).to_be_enabled()
            checks.append('Concurrent board revision refuses stale view export; explicit reload recovers without fallback export')
            page.locator('#lang').click()
            page.set_viewport_size({'width':390,'height':844})
            page.locator('#workspace-search').fill('制造业')
            expect(page.locator('#workspace-view-export')).to_have_text('下载当前视图 CSV ↓')
            expect(page.locator('#workspace-view-count')).to_have_text('显示 1 ／共 3')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('#workspace-view-export').focus()
            with page.expect_download() as dl:page.keyboard.press('Enter')
            mobile=p/'mobile.csv';dl.value.save_as(mobile)
            with mobile.open(encoding='utf-8-sig') as f:assert [r['item_id'] for r in csv.DictReader(f)]==[b['id']]
            (ROOT/'artifacts').mkdir(exist_ok=True)
            page.screenshot(path=str(ROOT/'artifacts/cycle1-current-view-mobile.png'))
            checks.append('Chinese mobile view has no overflow and keyboard export selects exact visible reference')
            assert sha(db)==original and not errors and not outside,(errors,outside)
            checks.append('No browser errors, external requests or approved database mutation')
            browser.close()
    finally:server.shutdown();server.server_close()
print(json.dumps({'passed':len(checks),'checks':checks,'page_errors':errors,'external_requests':outside},ensure_ascii=False,indent=2))
