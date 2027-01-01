"""Real author -> selected report/CSV/backup -> independent colleague local profile."""
import csv,io,json,os,hashlib,shutil,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
QUERIES=[('NZ unemployment rate 2025 Q3','5.3%'),('NZ unemployment rate','5.7%'),('average hourly earnings manufacturing','NZ$41.65 / hour'),('Waikato annual advertisement index change','5%'),('IT job advertisement index','47.26')]
SERIES=['HLFQ.S1F3S','HLFQ.S1F3S','QEMQ.SAAC9A','report-c4873d0f0b12dc8a','figure-1fd3b8147cf99cf6']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checks=[];errors=[];outside=[];servers=[]
with tempfile.TemporaryDirectory() as d:
 p=Path(d)
 def server(name):
  folder=p/name;folder.mkdir();db=folder/'skillspulse.sqlite3';ref=folder/'census-occupation.sqlite3'
  for f in (db,ref):shutil.copy2(ROOT/'data'/f.name,f)
  s=create_server(db,port=0,workspace_path=folder/'workspaces-v2.json',preferences_path=folder/'prefs.json',watch_path=folder/'watch.json')
  t=threading.Thread(target=s.serve_forever,daemon=True);t.start();servers.append((s,t,db,ref,sha(db),sha(ref)));return f'http://127.0.0.1:{s.server_port}'
 author=server('author');colleague=server('colleague')
 try:
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ['SKILLSPULSE_CHROMIUM'],headless=True,args=['--no-sandbox','--disable-background-networking'])
   def tracked(ctx,origin):
    page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not (r.url.startswith(origin) or r.url.startswith('blob:'+origin)) else None);return page
   ctx=b.new_context(viewport={'width':1360,'height':920},accept_downloads=True)
   page=tracked(ctx,author);page.goto(author+'/#all');expect(page.locator('#workspace-count')).to_contain_text('0 / 40');expect(page.locator('#workspace-print')).to_be_disabled()
   page.locator('#workspace-name').fill('QA workforce handoff');page.locator('#workspace-rename').click();expect(page.locator('#workspace-select')).to_contain_text('QA workforce handoff')
   for i,(q,value) in enumerate(QUERIES,1):
    page.locator('#question').fill(q);page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text(value);page.locator('#ask-save').focus();page.keyboard.press('Enter');expect(page.locator('#workspace-count')).to_contain_text(f'{i} / 40')
   page.locator('#release').select_option('stats-bed-7d35955a17e17a6cbf14');expect(page.locator('#group option').filter(has_text='Territorial authority')).to_have_count(1)
   page.locator('#group').select_option('Territorial authority');page.locator('#metric').select_option('Filled jobs (workplace location based)');page.locator('#adjustment').select_option('Actual')
   page.locator('#compare-options input[value="BDCQ.SEE3999A"]').check();page.locator('#compare-options input[value="BDCQ.SEE3063A"]').check();page.locator('#compare-period-preset').select_option('2011-Q2');page.locator('#compare-run').click()
   expect(page.locator('#compare-coverage')).to_contain_text('Numeric values: 1/2');expect(page.locator('#compare-rows tr').filter(has_text='Area Outside')).to_contain_text('Suppressed');expect(page.locator('#compare-rows tr').filter(has_text='Ashburton')).to_contain_text('12,605')
   page.locator('#compare-save').focus();page.keyboard.press('Enter');expect(page.locator('#workspace-count')).to_contain_text('6 / 40')
   checks.append('Author saves five independent real published measures and one partial 2011-Q2 comparison via actual keyboard/browser, with six saved items')
   def download(page,id,target):
    with page.expect_download() as e:page.locator(id).click()
    e.value.save_as(target);return target.read_bytes()
   csvfile=p/'selected.csv';htmlfile=p/'brief.html';backup=p/'selected.json'
   csvdata=download(page,'#workspace-csv',csvfile);download(page,'#workspace-print',htmlfile);back=download(page,'#workspace-backup',backup)
   rows=list(csv.DictReader(io.StringIO(csvdata.decode('utf-8-sig'))));assert len(rows)==7;assert [r['series_id'] for r in rows[:5]]==SERIES
   by={r['series_id']:r for r in rows[5:]};assert by['BDCQ.SEE3999A']['value']=='' and 'Suppressed' in by['BDCQ.SEE3999A']['source_status'];assert by['BDCQ.SEE3063A']['value']=='12605.0';assert all(r['coverage']=='partial' for r in rows[5:]);assert all(r['source_sha256'] and r['evidence_sha256'] and r['saved_at'] for r in rows);assert 'Table 1' in rows[3]['source_locator']
   assert len(json.loads(back)['items'])==6 and all(q not in back.decode() for q,_ in QUERIES)
   checks.append('Actual CSV has every original series ID, saved period, source locator, digest, value and null/status; selected backup contains exact references but no raw questions')
   shutil.copy2(csvfile,ROOT/'artifacts/phase17-handoff-example.csv');shutil.copy2(htmlfile,ROOT/'artifacts/phase17-handoff-example.html')
   export_receipt={f.name:{'bytes':f.stat().st_size,'sha256':sha(f)} for f in (csvfile,htmlfile,backup)}
   offline=b.new_context(viewport={'width':1100,'height':1000},offline=True);reader=offline.new_page();net=[];reader.on('request',lambda r:net.append(r.url) if r.url.startswith(('http:','https:')) else None);reader.goto(htmlfile.as_uri())
   expect(reader.locator('h1')).to_have_text('QA workforce handoff');expect(reader.locator('.disclaimer')).to_contain_text('6 numeric');expect(reader.locator('.disclaimer')).to_contain_text('1 missing');expect(reader.locator('.disclaimer')).to_contain_text('0 unverified')
   expect(reader.get_by_role('heading',name='Evidence overview')).to_be_visible();expect(reader.locator('table').first.locator('tbody tr')).to_have_count(7);expect(reader.locator('main')).to_contain_text('Source register');expect(reader.locator('main')).to_contain_text('BDCQ.SEE3999A');expect(reader.locator('.disclaimer')).to_contain_text('No cross-metric arithmetic');assert not net
   expect(reader.locator('table').first).to_contain_text('2025-Q3');expect(reader.locator('table').first).to_contain_text('2026-Q3');expect(reader.locator('table').first).to_contain_text('2011-Q2');expect(reader.locator('table').first).to_contain_text('12,605');expect(reader.locator('table').first).to_contain_text('NZ$41.65');expect(reader.locator('table').first).to_contain_text('+5%');expect(reader.locator('table').first).to_contain_text('Stats NZ · 2026-11-04');expect(reader.locator('table').first).to_contain_text('Unavailable (not zero)')
   reader.screenshot(path=str(ROOT/'artifacts/phase17-brief-reader.png'),full_page=True);reader.pdf(path=str(ROOT/'artifacts/phase17-workspace-brief.pdf'),prefer_css_page_size=True,print_background=True)
   reader.set_viewport_size({'width':390,'height':844});assert reader.evaluate('document.documentElement.scrollWidth<=innerWidth');reader.screenshot(path=str(ROOT/'artifacts/phase17-brief-reader-mobile.png'));offline.close()
   checks.append('Independent reader opens actual downloaded HTML offline with clear separate periods/units, exact missing cell, source register; printable A4 and 390px without overflow')
   # Independent application state: only the verified selected backup is provided.
   cctx=b.new_context(viewport={'width':390,'height':844},accept_downloads=True);cp=tracked(cctx,colleague);cp.goto(colleague+'/#workspace-title');expect(cp.locator('#workspace-count')).to_contain_text('0 / 40')
   cp.get_by_text('Restore or merge a backup').click();cp.locator('#workspace-file').set_input_files(backup);cp.locator('#workspace-import').focus();cp.keyboard.press('Enter');expect(cp.locator('#workspace-count')).to_contain_text('6 / 40');expect(cp.locator('#workspace-status')).to_contain_text('Verified backup items merged')
   csv2=download(cp,'#workspace-csv',p/'colleague.csv');restored=list(csv.DictReader(io.StringIO(csv2.decode('utf-8-sig'))))
   keys=['item_id','series_id','quarter','scope','value','unit','adjustment','source_status','source_sha256','source_locator','evidence_sha256','coverage','selected_count','numeric_count']
   assert [[r[k] for k in keys] for r in rows]==[[r[k] for k in keys] for r in restored]
   cp.locator('#lang').click();assert cp.evaluate('document.documentElement.scrollWidth<=innerWidth');cp.screenshot(path=str(ROOT/'artifacts/phase17-colleague-mobile.png'),full_page=True)
   checks.append('Colleague with fresh state uses actual browser file input and keyboard verified backup merge; all seven source-bound rows, order and evidence digests identical despite different local workspace name')
   for s,t,db,ref,before,refsha in servers:assert sha(db)==before and sha(ref)==refsha
   assert not errors and not outside,(errors,outside);b.close()
 finally:
  for s,t,db,ref,a,b in servers:s.shutdown();s.server_close();t.join()
out={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'actual_export_receipts':export_receipt}
(ROOT/'artifacts/phase17-handoff-browser.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
