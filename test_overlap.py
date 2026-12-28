"""Offline browser tests for the two-payment review. Synthetic inputs only."""
import itertools,json,math,random,sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

root=Path(__file__).resolve().parent
url=(sys.argv[1] if len(sys.argv)>1 else (root/'index.html').as_uri()).split('#')[0]
def controls():
    rng=random.Random(418)
    cases=[]
    for _ in range(200):
        n=rng.randrange(1,11)
        rows=[(str(i),rng.randint(1,10))for i in range(n)]
        a,b=rng.choices(range(1,21),k=2)
        def matched(v):
            return [[k for k,_ in c] for length in [1,2]
                    for c in itertools.combinations(rows,length)if sum(x for _,x in c)==v]
        left,right=matched(a),matched(b)
        expected=sum(set(x).isdisjoint(y) for x in left for y in right)
        cases.append([rows,a,b,expected])
    return cases

with sync_playwright() as pw:
    chrome=pw.chromium.launch(channel='chrome',headless=True)
    for width,height in [(1280,960),(768,1024),(390,844),(320,740)]:
        context=chrome.new_context(viewport={'width':width,'height':height},accept_downloads=True)
        p=context.new_page()
        errors=[];network=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('request',lambda r:network.append(r.url))
        p.set_default_timeout(4000)
        p.goto(url+'#overlap')
        def el(k):return p.locator('#'+k)
        def click(k):el(k).click()
        def fit():
            assert p.evaluate('document.documentElement.scrollWidth')<=width
            assert p.evaluate("document.getElementById('pairs').scrollWidth <= document.getElementById('pairs').clientWidth + 1")
        def result():
            with p.expect_download() as dl:click('export')
            return json.loads(Path(dl.value.path()).read_text(encoding='utf8'))
        expect(el('result')).to_contain_text('No way to match both')
        conflict=result()
        assert conflict['payments'][0]['candidates']==[['A','B'],['C','D']]
        assert conflict['payments'][1]['candidates']==[['A','D']]
        assert conflict['compatible_count']==0 and conflict['held_for_review']==list('ABCD')
        assert conflict['blocked_count']==2
        assert p.locator('#pairs .reuse').count()==4
        fit()
        click('reverse'); assert result()==conflict
        click('addE')
        ok=result()
        assert ok['compatible_count']==1 and ok['compatible_preview']==[[['C','D'],['B','E']]]
        assert ok['held_for_review']==list('ABCDE')
        fit()
        click('lang');expect(el('result')).to_contain_text('1 种')
        assert result()==ok
        click('reset');expect(el('result')).to_contain_text('无法同时')
        click('clear');assert el('export').is_disabled()
        el('sum').fill('0.30');el('second').fill('0.30')
        el('invoices').fill('A 0.30\nB 0.10\nC 0.20')
        click('run');assert result()['compatible_count']==2
        el('second').fill('0.300001');click('run')
        assert result()['compatible_count']==0 and result()['blocked_count']==0
        expect(el('result')).to_contain_text('未找到')
        el('second').fill('0.3000001');click('run');assert el('export').is_disabled()
        el('sum').fill('2');el('second').fill('2')
        el('invoices').fill('\n'.join('row'+str(i)+' 1'for i in range(100)))
        click('run')
        big=result()
        assert big['compatible_count']==math.comb(100,2)*math.comb(98,2)
        assert big['preview_truncated'] and len(big['compatible_preview'])==12
        clicked='I'*48
        el('invoices').fill(clicked+' 2\n<b> 2\nLL 2');click('run')
        assert result()['compatible_count']==6 and p.locator('#pairs b b').count()==0
        fit()
        click('mode');click('reset');assert result()['payment']=='12.00'
        click('mode');click('reset')
        assert result()==conflict
        if width==1280:
            tests=controls()
            values=p.evaluate("""xs=>xs.map(([rows,a,b])=>{
                let m=new Map(rows.map(([id,n])=>[id,BigInt(n)]))
                return compareTwo(candidates(m,BigInt(a)),candidates(m,BigInt(b))).count
            })""",tests)
            assert values==[test[-1] for test in tests]
            print(len(tests),'independent brute force controls passed')
        assert not errors and len(network)==1,(errors,network)
        print(width,'viewport, exports, decimal math, limits, overlap, privacy and language passed')
        context.close()
    chrome.close()
