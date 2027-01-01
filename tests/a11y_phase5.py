"""Real Chromium WCAG 2/2.1 automated checks using separately verified free axe-core."""
import argparse,json,os,tempfile,threading
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from skillspulse.server import create_server
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--axe',type=Path,required=True);p.add_argument('--allow-findings',action='store_true');args=p.parse_args();src=args.axe.read_text();results=[]
with tempfile.TemporaryDirectory() as d:
 server=create_server(ROOT/'data/skillspulse.sqlite3',port=0,workspace_path=Path(d)/'private.json');thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_address[1]}'
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('SKILLSPULSE_CHROMIUM'),headless=True,args=['--no-sandbox','--disable-background-networking']);page=browser.new_page(viewport={'width':1280,'height':900});page.goto(base);expect(page.locator('#national-cards article')).to_have_count(4);expect(page.locator('#workspace-count')).to_contain_text('0 / 40');page.locator('#question').fill('NZ unemployment rate');page.locator('#ask-submit').click();expect(page.locator('#ask-value')).to_have_text('5.7%');page.locator('#ask-save').click();expect(page.locator('#workspace-count')).to_contain_text('1 / 40');page.locator('#release').select_option(label='MBIE Jobs Online via Figure.NZ · Industry (2010 Q4–2025 Q4)');expect(page.locator('#compare-options')).to_contain_text('Construction');page.locator('#compare-options label').filter(has_text='Construction').locator('input').check();page.locator('#compare-options label').filter(has_text='Manufacturing').locator('input').check();page.locator('#compare-run').click();expect(page.locator('#compare-warning')).to_contain_text('not counts or rankings');page.locator('#compare-save').click();expect(page.locator('#workspace-count')).to_contain_text('2 / 40');page.evaluate(src)
   for name in ['desktop-en','mobile-zh']:
    if name=='mobile-zh':page.locator('#lang').click();page.set_viewport_size({'width':390,'height':844});expect(page.locator('#workspace-title')).to_have_text('制作决策证据简报')
    r=page.evaluate("async()=>await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})");results.append({'mode':name,'engine':r['testEngine']['version'],'passes':len(r['passes']),'violations':[{'id':v['id'],'impact':v['impact'],'description':v['description'],'nodes':[{'target':x['target'],'summary':x['failureSummary']} for x in v['nodes']]} for v in r['violations']],'incomplete_count':len(r['incomplete']),'manual_review_ids':[v['id'] for v in r['incomplete']]})
   browser.close()
 finally:server.shutdown();server.server_close();thread.join()
out={'results':results,'scope':'Automated selected WCAG 2/2.1 A/AA rules on actual rendered desktop and mobile viewport; not manual assistive technology or full WCAG conformance.'};print(json.dumps(out,ensure_ascii=False,indent=2));(ROOT/'artifacts/phase5-a11y.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));assert args.allow_findings or not any(r['violations'] for r in results)
