"""Real separate console via actual desktop/maintenance commands; all data disposable."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,time
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.leases import fingerprint
ROOT=Path(__file__).resolve().parents[1];checks=[];errors=[];outside=[];a11y=[]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def audit_page(page,mode):
 axe=os.environ.get('SKILLSPULSE_AXE')
 if not axe:return
 page.evaluate(Path(axe).read_text())
 result=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})")
 a11y.append({'mode':mode,'engine':result['testEngine']['version'],'passes':len(result['passes']),'violations':[{'id':v['id'],'targets':[n['target'] for n in v['nodes']]} for v in result['violations']],'manual_categories':[x['id'] for x in result['incomplete']]})
 assert not result['violations'],a11y[-1]

with tempfile.TemporaryDirectory() as temp:
 p=Path(temp);db=p/'target.sqlite3';shutil.copy2(ROOT/'data/skillspulse.sqlite3',db);original=sha(db);state=p/'state';env=dict(os.environ,SKILLSPULSE_STATE_DIR=str(state));log=(p/'run.log').open('w')
 desk=lambda op:[sys.executable,'-m','skillspulse.desktop',op,'--db',str(db),'--no-browser','--port','0']
 dp=subprocess.Popen(desk('start'),env=env,cwd=ROOT,stdout=log,stderr=log);mp=None
 try:
  for _ in range(90):
   r=subprocess.run(desk('status'),env=env,cwd=ROOT,capture_output=True,text=True)
   try:
    if json.loads(r.stdout).get('running'):break
   except ValueError:pass
   time.sleep(.1)
  else:raise RuntimeError('desktop did not start')
  mp=subprocess.Popen([sys.executable,'-m','skillspulse.maintenance','--db',str(db),'--raw',str(ROOT/'data/raw'),'--no-browser'],env=env,cwd=ROOT,stdout=log,stderr=log)
  record=state/('maintenance-session-'+fingerprint(db))/'state.json'
  for _ in range(100):
   if record.exists():break
   if mp.poll() is not None:raise RuntimeError('console startup failed')
   time.sleep(.1)
  info=json.loads(record.read_text());base=info['url']
  duplicate=subprocess.run([sys.executable,'-m','skillspulse.maintenance','--db',str(db),'--raw',str(ROOT/'data/raw'),'--no-browser'],env=env,cwd=ROOT,capture_output=True,text=True,timeout=6);assert duplicate.returncode==1 and json.loads(record.read_text())==info;checks.append('Duplicate maintenance launch fails safely without replacing the existing authenticated session')
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);ctx=browser.new_context(viewport={'width':1280,'height':900},accept_downloads=True)
   page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:outside.append(r.url) if not r.url.startswith(base) and not r.url.startswith('blob:'+base) else None)
   page.goto(base+'#'+info['token']);expect(page.locator('#target-status')).to_contain_text('busy');expect(page.locator('#stage')).to_be_disabled();assert '#' not in page.url;assert sha(db)==original;checks.append('Separate maintenance launch clears secret fragment and detects genuinely running target; stage disabled')
   r=subprocess.run(desk('stop'),env=env,cwd=ROOT,capture_output=True,text=True,timeout=30);assert r.returncode==0;assert dp.wait(timeout=15)==0
   page.locator('#refresh').click();expect(page.locator('#target-status')).to_contain_text('available');expect(page.locator('#stage')).to_be_enabled();expect(page.locator('#calendar')).to_contain_text('2027-01-29');checks.append('Authenticated actual main desktop stop, refreshed console allows staging, planned source dates shown')
   page.locator('#stage').click();expect(page.locator('#stage-result')).to_contain_text('Candidate staged',timeout=30000);assert sha(db)==original;checks.append('Actual CLI-backed GUI candidate stage leaves target exact SHA unchanged')
   page.locator('#review').click();expect(page.locator('#review-summary')).to_contain_text('No logical data change',timeout=30000);expect(page.locator('#before')).to_have_text(original);expect(page.locator('#sources tr')).to_have_count(7);expect(page.locator('#apply')).to_be_disabled()
   with page.expect_download() as dl:page.locator('#download').click()
   receipt_path=p/'review-download.json';dl.value.save_as(receipt_path);receipt=json.loads(receipt_path.read_text());assert receipt['review']['current_sha256']==original and receipt['review_sha256']==page.locator('#receipt').inner_text();checks.append('Actual review receipt download verifies exact SHA, seven sources, no automatic activation')
   page.locator('#ack').check();page.locator('#confirm').fill('WRONG');expect(page.locator('#apply')).to_be_disabled();page.locator('#confirm').fill('ACTIVATE');expect(page.locator('#apply')).to_be_enabled();page.locator('#cancel').click();expect(page.locator('#review-panel')).to_be_hidden();assert sha(db)==original;checks.append('Wrong typed confirmation blocked; actual cancel invalidates approval without modifying target')
   page.locator('#review').click();expect(page.locator('#review-summary')).to_contain_text('No logical data change',timeout=30000);page.locator('#review-panel').screenshot(path=str(ROOT/'artifacts/phase8-maintenance-desktop.png'));audit_page(page,'desktop-en');page.locator('#ack').check();page.locator('#confirm').fill('ACTIVATE');page.locator('#apply').click();expect(page.locator('#message')).to_contain_text('Completed.',timeout=30000);expect(page.locator('#backup option')).to_have_count(2);candidate_sha=sha(db);assert candidate_sha==receipt['review']['candidate_sha256'];checks.append('Actual explicit activation produces verified active snapshot and preserved previous data')
   page.locator('#review-rollback').click();expect(page.locator('#review-purpose')).to_have_text('ROLLBACK',timeout=30000);expect(page.locator('#after')).to_have_text(original);page.locator('#lang').click();expect(page.locator('h1')).to_have_text('数据安全维护');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');page.locator('#review-panel').screenshot(path=str(ROOT/'artifacts/phase8-maintenance-mobile.png'));audit_page(page,'mobile-zh')
   page.locator('#ack').check();page.locator('#confirm').fill('ROLLBACK');page.locator('#apply').click();expect(page.locator('#message')).to_contain_text('操作完成',timeout=30000);assert sha(db)==original;checks.append('Actual Chinese mobile review/explicit rollback restores exact prior SHA and preserves displaced snapshot')
   page.locator('#quit').click();expect(page.locator('#message')).to_contain_text('安全停止');assert mp.wait(timeout=10)==0;assert not record.exists();assert not errors and not outside,(errors,outside);checks.append('Actual authenticated maintenance quit releases session, no browser errors or unsolicited network')
   browser.close()
  paths=list(p.glob('.maintenance-*-backup-*.sqlite3'));assert len(paths)==2 and {sha(x) for x in paths}=={original,candidate_sha};checks.append('Both real backup files retain original and displaced bytes; isolated data only')
 finally:
  for proc in (mp,dp):
   if proc is not None and proc.poll() is None:proc.terminate();proc.wait(timeout=10)
  log.close()
result={'passed':len(checks),'checks':checks,'page_errors':errors,'outside_requests':outside,'accessibility':a11y,'original_sha256':original,'activated_sha256':candidate_sha,'restored_sha256':original,'environment':'Actual local Linux Chrome via independent maintenance and desktop entry; isolated target; final native Windows test pending'}
print(json.dumps(result,indent=2,ensure_ascii=False));(ROOT/'artifacts/phase8-maintenance-browser.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
