"""2026-12-27 v0.18, Chromium test of a staged page. Synthetic fixtures only."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright
from test_evidence import AT, K, delta, read, snapshot

def check(page_path, chromium):
    html = Path(page_path).read_text()
    at = AT.replace(hour=14,minute=44,second=45)
    d = read(snapshot(at),at)
    samples=[dict(code=str(600001+i),name='测试'+str(i),sector='合成',rank=1,
                  lots=1,roe=14,heat=20,signal_pe=12,vol=18) for i in range(4)]
    fields=dict(period='2026-09-30',notice='2026-10-10',updated='2026-10-10',checked=True,
                revenue=1e8,annual=5e7)
    marks={s['code']:dict(fields,code=s['code'],name=s['name'],
                           mark=dict(day=day,close=10,cap=15,pe=30)) for s,day in
           zip(samples,('2026-12-25','2026-12-28','2026-12-29','2026-12-25'))}
    marks['600004']['name']='不同名称'
    d['davis']=dict(version='0.17.1',model='vol_heat',signal='2026-06-01',entry='2026-06-02',
                    through='2026-09-30',mode='archive',samples=samples,finance=dict(
                    total=4,universe='样例',state='测试',checked='2026-12-28',items=marks))
    role=dict(code=K,name='测试',start='14:25',pivot='14:30',followers=5,peers=11,
              ranks=[1,1,1],share=.22)
    d['daily']['pulse']['groups']=[dict(name='测试组',kind='行业',leader=role,anchor=role,n=12,total=12)]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chromium)
        pg=browser.new_page()
        pg.set_default_timeout(3500)
        errors=[]
        pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.clock.install(time=at-delta(minutes=1))
        pg.clock.pause_at(at)
        def serve(route):
            url=route.request.url
            if url=='http://test.local/':
                return route.fulfill(content_type='text/html; charset=utf-8',body=html)
            if url=='http://test.local/api/financials?q='+K:
                return route.fulfill(json=dict(version='0.17.2',items=[marks[K]]))
            if url.startswith('http://test.local/api/snapshot'):
                return route.fulfill(json=d)
            errors.append(url)
            return route.abort()
        pg.route('**/*',serve)
        pg.goto('http://test.local/')
        pg.get_by_text('可人工复核',exact=True).wait_for()
        text=pg.locator('#today').inner_text()
        for part in ['14:45:00','2/2','只算一份证据','两轮报价','15/15','第 3 段']:
            assert part in text,part
        for w in (320,390,768,1366):
            pg.set_viewport_size(dict(width=w,height=960))
            for tab in ['today','book','study','davis']:
                pg.locator('[data-id="'+tab+'"]').click()
                assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,tab)
        assert '距快照 3 个自然日' in pg.locator('#longRows').inner_text()
        assert pg.locator('#longRows .meter').count()==2
        pg.locator('#finQuery').fill(K)
        pg.locator('#finForm button').click()
        pg.locator('#finResult article').wait_for()
        report=pg.locator('#comparison')
        msg=report.locator('#sensitivity')
        assert '2 组回撤超过 20%' in msg.inner_text() and '30.17%' in msg.inner_text()
        count=0
        for span in ('full','later','common'):
            report.locator('#period').select_option(span)
            for term in report.locator('#months option').evaluate_all('xs=>xs.map(x=>x.value)'):
                report.locator('#months').select_option(term)
                for v in report.locator('#variant option').evaluate_all('xs=>xs.map(x=>x.value)'):
                    report.locator('#variant').select_option(v)
                    assert report.locator('#rows tr').count()==5
                    assert 'NaN' not in msg.inner_text()
                    count+=1
        assert count==19
        pg.locator('[data-id="today"]').click()
        pg.clock.fast_forward(15001)
        assert '可人工复核' not in pg.locator('#today').inner_text()
        pg.locator('#refresh').click()
        pg.get_by_text('本轮核验到期，等待新行情。',exact=True).first.wait_for()
        assert '可人工复核' not in pg.locator('#today').inner_text()
        assert not errors,errors
        browser.close()
        print('4 widths x 4 tabs; paired evidence, expiry, finance, 19 comparisons passed')

if __name__=='__main__':
    check(*sys.argv[1:])
