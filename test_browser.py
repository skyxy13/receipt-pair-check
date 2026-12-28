from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import json,sys
root=Path(__file__).resolve().parent
location=(root/'index.html').as_uri() if len(sys.argv)<2 else sys.argv[1]
with sync_playwright() as runner:
 chrome=runner.chromium.launch(channel='chrome',headless=True)
 for width,height in [(1280,940),(390,844),(768,1024),(320,738)]:
    context=chrome.new_context(viewport={'width':width,'height':height},locale='en-US',accept_downloads=True)
    p=context.new_page()
    errors=[];network=[]
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.on('request',lambda r:network.append(r.url))
    p.set_default_timeout(5500)
    p.goto(location,wait_until='load')
    def loc(s):return p.locator('#'+s)
    def click(s):loc(s).click()
    def fit():
        assert p.evaluate('document.documentElement.scrollWidth')<=width
    def export():
        with p.expect_download() as event:
            click('export')
        return json.loads(Path(event.value.path()).read_text('utf8'))
    def check(what,s):
        expect(loc(what)).to_contain_text(s)
    check('result','2 exact matches')
    fit()

    original=export()
    assert original['candidates']==[['A','B'],['C','D']]
    click('reverse')
    assert export()==original
    click('use');check('result','C + D');assert export()['held_for_review']==['A','B']
    click('reset')
    loc('sum').fill('15.00')
    assert loc('export').is_disabled()
    click('run')
    assert export()['candidates']==[['A','C']]
    loc('invoices').fill('A 15\nA 6')
    click('run')
    check('alert','Repeated')
    loc('invoices').fill('A 0.10\nB 0.20\nC 0.300001')
    loc('sum').fill('0.30')
    click('run');check('result','1 exact match')
    loc('refs').fill('A, C');click('run')
    check('alert','reference')
    click('clear');assert loc('export').is_disabled()
    loc('invoices').fill('I-001 10.000001\nI-002,2.000000\nI-003 10.000001')
    loc('sum').fill('12.000001')
    click('run');check('result','2 exact matches')
    click('lang');check('result','2 组')
    click('reset')
    fit()

    click('lang')
    loc('sum').fill('22')
    loc('invoices').fill('I 21\nK 23')
    click('run')
    check('result','0 exact')
    loc('invoices').fill('L 22\nM 4\nN 18')
    click('run')
    assert export()['candidates']==[['L'],['M','N']]
    loc('invoices').fill('\n'.join('row'+str(i)+' 11' for i in range(100)))
    click('run')
    assert len(export()['candidates'])==4950
    loc('invoices').fill('I 22.0000001');click('run')
    assert loc('export').is_disabled()
    loc('invoices').fill('<hr>,22');click('run');assert p.locator('hr').count()==0
    loc('invoices').fill('I 0.0001\nB 0.00020');loc('sum').fill('0.000300');click('run')
    assert export()['candidates']==[['B','I']]
    click('clear');click('reset');click('reverse');click('use')
    check('hold','2 of 4 still open')
    fit()
    print(width,'browser checks passed',len(network),'requests',errors)
    assert not errors and len(network)==1
    context.close()
 chrome.close()
