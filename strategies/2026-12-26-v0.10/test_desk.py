"""2026-12-26 v0.10 · Chromium tests using synthetic v0.9 snapshots only."""
import datetime as dt
import os
from copy import deepcopy
from playwright.sync_api import sync_playwright
from build import render

now = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
day = now.date().isoformat()
tomorrow = (now.date() + dt.timedelta(days=1)).isoformat()
watch = dict(code='600001', name='合成样本', sector='测试行业', model='platform', reason='测试形态')
paper = dict(n=0, wins=0, net=0, holding=0, dd=0, since='测试', last=[], eligible=False)
record = dict(
    version='2026-12-25.9', ts=now.strftime('%Y-%m-%d %H:%M:%S'), stage='收盘', close_day=day,
    daily=dict(day=day, until=tomorrow, status='observe', watch=watch, reason='测试', paper=paper,
               assessment=dict(label='重点复核', note='测试估算')),
    market=dict(n=100, total=100, rise=55, fall=40, flat=5, breadth=.55, top=['测试行业'], sectors=[]),
    analysis=dict(stock=dict(day=day, code=watch['code'], net=100, net5=10, positive=1),
                  turnover=[], funds=[], board_count=8),
    scan=dict(pool=10, checked=9, model='platform'),
    topics=[dict(name='测试题材', n=2, free=2, height=2, names=['<img src=x>'])],
    indices=[dict(code='510300', name='沪深300', d=0)])


def check(browser):
    errors, requests = [], []
    offline = render(True)
    page = browser.new_page()
    page.on('pageerror', lambda ex: errors.append(str(ex)))
    page.on('request', lambda req: requests.append(req.url))
    page.set_content(offline)
    assert page.locator('#test').is_visible()
    assert '389.98' in page.inner_text('#studies') and '−33.76' in page.inner_text('#studies')
    assert '9.1%' in page.inner_text('#gaps')
    page.click('#slip [data-val="10"]')
    assert '348.62' in page.inner_text('#studies')
    page.click('#period [data-val="train"]')
    assert '−161.88' in page.inner_text('#studies')
    page.click('#period [data-val="full"]')
    assert '186.74' in page.inner_text('#studies')
    page.click('.studyRow button')
    assert '80%' in page.inner_text('#info-platform')
    page.click('[data-tab="home"]')
    for value, expected in [(14,'低波'), (15,'暂停'), (44,'暂停'), (45,'回踩')]:
        page.fill('#breadth', str(value))
        assert expected in page.inner_text('#route')
    page.uncheck('#strong')
    assert '等待强势行业' in page.inner_text('#route')
    page.click('[data-tab="risk"]')
    page.fill('#price','10')
    page.click('#calc button')
    assert '200 股' in page.inner_text('#cost') and '超出预算' in page.inner_text('#cost')
    page.fill('#loss','1')
    assert not page.inner_text('#cost')
    page.click('#calc button')
    assert '不足一手' in page.inner_text('#cost')
    for width in (320, 360, 390, 768, 820, 1024, 1366):
        page.set_viewport_size(dict(width=width, height=860))
        for key in ['home', 'list', 'risk', 'test']:
            page.evaluate('key=>document.querySelector("[data-tab="+key+"]").click()', key)
            assert page.evaluate('document.documentElement.scrollWidth') <= width, (width, key)
        print('offline', width, 'OK')
    assert not errors and not requests, (errors, requests)
    page.close()

    page = browser.new_page()
    page.on('pageerror', lambda ex: errors.append(str(ex)))
    page.set_default_timeout(5000)
    data = [deepcopy(record)]
    ui = render()
    page.route('**/*', lambda x: x.fulfill(body=ui,content_type='text/html') if x.request.url.endswith('/')
               else x.fulfill(json=data[0]))
    page.goto('http://localhost/')
    ready = "()=>!document.querySelector('#refresh').disabled"
    page.wait_for_function(ready)
    assert '单日拉动' in page.inner_text('#why')
    page.click('[data-go="list"]')
    assert '前四日合计' in page.inner_text('#verdict') and '−90.00元' in page.inner_text('#verdict')

    def load(payload):
        data[0] = payload
        page.click('#refresh')
        page.wait_for_function(ready)

    z = record['analysis']
    load(dict(record, analysis=dict(z, stock=dict(z['stock'], day='2000-01-01'))))
    assert '资金待核实' in page.inner_text('#verdict') and '重点复核' not in page.text_content('main')
    for edits in [dict(dd=.05),dict(stop='模拟冻结'),dict(last=[dict(net=-1, days=2)]*3)]:
        load(dict(record, daily=dict(record['daily'], paper=dict(paper, **edits))))
        assert '合成样本' not in page.text_content('main')
        assert '暂停' in page.inner_text('#call')
    for edits in [dict(indices=[]), dict(stage='盘中'), dict(version='bad'),
                  dict(scan=dict(pool=10, checked=8)), dict(ts='2000-01-01 16:00:00'),
                  dict(market=dict(record['market'], total=110)),
                  dict(daily=dict(record['daily'], until=day)),
                  dict(daily=dict(record['daily'], watch=dict(watch,model='low')))]:
        load(record)
        assert '合成样本' in page.text_content('#call')
        load(dict(record, **edits))
        assert '合成样本' not in page.text_content('main')
        assert '暂停选股' in page.inner_text('#alert')
    load(dict(record, market=None, stage='休市', close_day=None,
              daily=dict(day='', until='', status='wait', reason='休市', paper=paper)))
    assert '休市' in page.text_content('#call') and not page.locator('#topics details').count()
    assert not errors, errors
    print('snapshot guards OK')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as playwright:
        driver = playwright.chromium.launch(executable_path=os.getenv('CHROME'))
        check(driver)
        driver.close()
