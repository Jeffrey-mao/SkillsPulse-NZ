"""Actual browser selected WCAG A/AA checks on metadata panel with data loaded."""
import argparse,datetime as dt,json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1];p=argparse.ArgumentParser();p.add_argument('--axe',type=Path,required=True);p.add_argument('--allow-findings',action='store_true');args=p.parse_args();src=args.axe.read_text();results=[]
with tempfile.TemporaryDirectory() as d:
 folder=Path(d);server=create_server(ROOT/'data/skillspulse.sqlite3',port=0,workspace_path=folder/'board.json',freshness_path=folder/'source-check-v1.json',freshness_clock=lambda:dt.date(2027,1,1),freshness_reader=lambda u: (_ for _ in ()).throw(AssertionError('not due')));t=threading.Thread(target=server.serve_forever,daemon=True);t.start();base=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);page=browser.new_page(viewport={'width':1280,'height':900});page.goto(base);expect(page.locator('#freshness-status')).to_contain_text('No metadata check yet');page.locator('#freshness-check').click();expect(page.locator('#freshness-status')).to_contain_text('no publisher network requests');page.get_by_text('Included release dates and coverage').click();page.get_by_text('Reviewed operator update / recovery steps').click();page.evaluate(src)
   for name in ['operations-desktop-en','operations-mobile-zh']:
    if name=='operations-mobile-zh':page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844});expect(page.locator('#freshness-title')).to_have_text('数据新鲜度与安全更新');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    r=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})");results.append({'mode':name,'engine':r['testEngine']['version'],'passes':len(r['passes']),'violations':[{'id':v['id'],'impact':v['impact'],'nodes':[{'target':x['target'],'summary':x['failureSummary']} for x in v['nodes']]} for v in r['violations']],'manual_review':[{'id':v['id'],'targets':[x['target'] for x in v['nodes']]} for v in r['incomplete']]})
   browser.close()
 finally:server.shutdown();server.server_close();t.join()
out={'results':results,'scope':'Actual rendered selected WCAG2/2.1 A/AA automated rules; not manual assistive technology or full conformance.'};print(json.dumps(out,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase7-a11y.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));assert args.allow_findings or not any(r['violations'] for r in results)
