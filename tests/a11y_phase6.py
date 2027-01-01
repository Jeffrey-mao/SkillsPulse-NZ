"""Actual Chromium axe-core scan of migration and named board workflow, separate free tooling."""
import argparse,json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
from skillspulse.workspace import make_item,FORMAT,VERSION
from skillspulse.query_cache import list_releases
ROOT=Path(__file__).resolve().parents[1];DB=ROOT/'data/skillspulse.sqlite3';p=argparse.ArgumentParser();p.add_argument('--axe',type=Path,required=True);p.add_argument('--allow-findings',action='store_true');args=p.parse_args();src=args.axe.read_text();results=[]
with tempfile.TemporaryDirectory() as d:
 folder=Path(d);legacy=folder/'workspace-v1.json';rel=next(r for r in list_releases(DB) if r['dataset']=='stats-lms');item=make_item(DB,{'kind':'observation','release':rel['id'],'series':['HLFQ.S1F3S'],'period':'2026-Q3'});legacy.write_text(json.dumps({'format':FORMAT,'version':VERSION,'revision':4,'items':[item]}));server=create_server(DB,port=0,workspace_path=folder/'workspaces-v2.json',legacy_workspace_path=legacy);t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);page=browser.new_page(viewport={'width':1280,'height':900});page.goto(base);expect(page.locator('#workspace-migration')).to_be_visible();expect(page.locator('#workspace-count')).to_contain_text('1 / 40');page.evaluate(src)
   def scan(name):
    r=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})");results.append({'mode':name,'engine':r['testEngine']['version'],'passes':len(r['passes']),'violations':[{'id':v['id'],'impact':v['impact'],'nodes':[{'target':x['target'],'summary':x['failureSummary']} for x in v['nodes']]} for v in r['violations']],'manual_review':[{'id':v['id'],'targets':[x['target'] for x in v['nodes']]} for v in r['incomplete']]})
   scan('legacy-preview-desktop-en');page.locator('#workspace-migrate').click();expect(page.locator('#workspace-migration')).to_be_hidden();page.locator('#workspace-name').fill('Regional planning');page.locator('#workspace-create').click();expect(page.locator('#workspace-count')).to_contain_text('0 / 40');page.locator('#question').fill('Waikato unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('6.3%');page.locator('#ask-save').click();expect(page.locator('#workspace-count')).to_contain_text('1 / 40');page.locator('#workspace-name').fill('Rename example');scan('named-board-desktop-en');page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844});expect(page.locator('#workspace-title')).to_have_text('制作决策证据简报');scan('named-board-mobile-zh');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');browser.close()
 finally:server.shutdown();server.server_close();t.join()
out={'results':results,'scope':'Actual rendered automated selected WCAG2/2.1 A/AA rules; not complete manual assistive technology audit or accessibility conformance.'};print(json.dumps(out,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase6-a11y.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));assert args.allow_findings or not any(r['violations'] for r in results)
