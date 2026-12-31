"""Offline smoke tests of the links and language for the optional CSV service."""
import json, csv, sys, os
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parent
address=(sys.argv[1]if len(sys.argv)>1 else (root/'index.html').as_uri()).split('#')[0]
data=root/'example'/'csv'
with (data/'summary.csv').open(encoding='utf-8-sig', newline='') as f:
    table=list(csv.DictReader(f))
answers=json.loads((data/'detail.json').read_text(encoding='utf-8'))
assert [q['payment_id'] for q in table]==[v['id']for v in answers['payments']]
assert [x['status']for x in table]==['shared','shared','ambiguous','single_candidate','no_match']
assert all(len(x['candidates'])==int(t['candidate_count'])and x['candidates']==json.loads(t['first_options'])for t,x in zip(table,answers['payments']))
with sync_playwright() as runner:
    browser=runner.chromium.launch(channel='chrome',headless=True)
    for width,height in ((320,760),(390,844),(768,1024),(1280,1000)):
        for path in ('csv-zh','csv','zh','receipts-zh'):
            p=browser.new_page(viewport={'width':width,'height':height},accept_downloads=True)
            p.set_default_timeout(4800)
            errors=[];req=[]
            p.on('request', lambda request:req.append(request.url))
            p.on('pageerror',lambda err:errors.append(str(err)))
            p.goto(address+'#'+path, wait_until='load')
            panel=p.locator('#batch')
            assert panel.evaluate('n=>n.open')==path.startswith('csv')
            assert p.locator('#direct').evaluate('n=>n.open')==path.startswith('receipts')
            assert p.locator('html').get_attribute('lang')==('zh-CN'if path.endswith('zh')else'en')
            if not path.startswith('csv'):panel.locator('summary').click()
            expect(panel.locator('h2')).to_be_visible()
            expect(panel.locator('summary')).to_contain_text('12 USDC')
            expect(panel.locator('.money')).to_contain_text('N102 + N103')
            expect(panel.locator('#csvInquiry')).to_have_attribute('href','https://github.com/skyxy13/receipt-pair-check/issues/new?template=csv-request.md')
            assert set(urlparse(url).path.rsplit('/',1)[-1]for url in panel.locator('.evidence a').evaluate_all('els=>els.map(el=>el.href)'))=={x.name for x in data.iterdir()if x.is_file()}
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert p.locator('[data-t]').evaluate_all('els=>els.every(x => x.textContent.trim().length && !x.textContent.includes("undefined"))')
            if os.getenv("PAIR_SNAPSHOTS") and path=='csv-zh' and width in (390,1280):
                panel.screenshot(path=str(Path(os.environ['PAIR_SNAPSHOTS'])/f'pair-{width}.png'))
            p.locator('#lang').click()
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            expect(panel.locator('#csvInquiry')).to_contain_text('Ask about'if path.endswith('zh')else '表头')
            assert not errors and len(req)==1,(errors,req)
            p.close()
        print(width,'4 entry points OK')
    browser.close()
