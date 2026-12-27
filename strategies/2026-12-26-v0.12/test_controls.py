"""2026-12-26 · v0.12 · browser checks with synthetic snapshots, no market access."""
from copy import deepcopy
import os
from playwright.sync_api import sync_playwright

import release
import sys
from test_risk import A, D, POOL, held, ns, row, stamp, run_close

# Reuse the previous release's synthetic time series with the new embedded engine.
sys.path.insert(0,str(release.BASE))
import test_pulse as pulse_samples
sys.path.pop(0)

WIDTHS=(320,360,390,768,820,1024,1366)


def layouts(tab):
    for w in WIDTHS:
        tab.set_viewport_size(dict(width=w,height=880))
        for key in ('home','core','list','test','risk'):
            tab.evaluate('k=>document.querySelector("[data-tab="+k+"]").click()',key)
            assert tab.locator('#'+key).is_visible(),key
            assert tab.evaluate('document.documentElement.scrollWidth')<=w,(key,w)
        if os.getenv('BOOK_SHOT') and w in (390,1366) and tab.is_visible('#holdings'):
            tab.screenshot(path=os.environ['BOOK_SHOT']+str(w)+'.png')


def offline(browser):
    errors,requests=[],[]
    page=browser.new_page()
    page.clock.set_fixed_time(stamp(D[0]))
    page.set_default_timeout(4000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('request',lambda r:requests.append(r.url))
    page.set_content(release.page(True))
    assert page.is_visible('#risk') and not page.is_visible('#holdings')
    assert D[5] in page.inner_text('#deadline')
    page.fill('#entryDate','2027-06-07')
    assert '06/10' in page.inner_text('#sessionRow') and '2027-06-14' in page.inner_text('#deadline')
    for day in ('2027-06-09','2027-06-12','2027-12-30',''):
        page.fill('#entryDate',day)
        assert not page.inner_text('#sessionRow')
    page.click('#nextSession')
    assert D[5] in page.inner_text('#deadline')
    page.fill('#price','10')
    page.click('#calc button')
    assert '200 股' in page.inner_text('#cost')
    layouts(page)
    assert not requests and not errors,(requests,errors)
    page.close()
    print('Offline calendar, dates, calculator, layout, no requests OK')


def snapshot(blocked=False,bad=False):
    desk=ns.Desk(POOL)
    desk.paper=held(4)
    at=stamp(D[5],9)
    if blocked:
        desk.paper.advance(D[5],D[4],{A:row(op=9,lo=9,hi=9,price=9)})
        at=stamp(D[6],9)
    if bad:
        desk.store.fault='合成故障，暂停模拟。'
    desk.publish(at,'wait','等候',stage='盘前')
    return desk.last


def online(browser):
    errors=[]
    page=browser.new_page()
    page.set_default_timeout(5000)
    page.clock.set_fixed_time(stamp(D[5],9))
    page.on('pageerror',lambda e:errors.append(str(e)))
    html=release.page()
    data=[snapshot(),200]
    page.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html') if r.request.url.endswith('/')
               else r.fulfill(json=data[0],status=data[1]))
    ready='()=>!document.querySelector("#refresh").disabled'
    page.goto('http://localhost/')
    page.wait_for_function(ready)

    def refresh(obj,status=200):
        data[:]=[obj,status]
        page.click('#refresh')
        page.wait_for_function(ready)

    assert '今日到期' in page.inner_text('#riskNotice'),page.text_content('#alert')
    page.click('#riskNotice button')
    assert page.is_visible('#risk') and D[5] in page.inner_text('#positionList')
    assert '9.60' in page.inner_text('#positionList') and '10.50' in page.inner_text('#positionList')
    layouts(page)
    for key,value in [('qty',50),('due',D[6]),('remaining',2),('stop',9.5)]:
        bad=snapshot()
        bad['daily']['paper']['positions'][0][key]=value
        refresh(bad)
        assert not page.is_visible('#riskNotice') and not page.is_visible('#holdings')
        assert '字段异常' in page.inner_text('#alert')
        assert not page.text_content('#positionList')
        refresh(snapshot())
    refresh(snapshot(bad=True))
    assert '存档不可用' in page.inner_text('#since') and '合成故障' in page.inner_text('#paper')
    assert '0.00' not in page.inner_text('#paper')
    v11=snapshot()
    v11['daily']['version']=v11['version']='2026-12-26.11'
    refresh(v11)
    assert not page.is_visible('#holdings') and '旧版' in page.inner_text('#ledgerNote')
    page.clock.set_fixed_time(stamp(D[6],9))
    refresh(snapshot(True))
    assert '逾期未退出' in page.inner_text('#riskNotice')
    assert '疑似跌停' in page.inner_text('#positionList') and '受阻' in page.inner_text('#alert')
    refresh({},503)
    assert not page.is_visible('#holdings') and '503' in page.inner_text('#alert')
    assert not page.text_content('#positionList') and not page.text_content('#riskNotice')
    page.clock.set_fixed_time(stamp(D[0]))
    desk=ns.Desk(POOL)
    eod=run_close(desk,0,True)
    eod['daily']['assessment']=dict(label='重点复核',note='合成')
    eod['analysis']['stock']=dict(day=D[0],code=A,net=100,net5=80,positive=3)
    refresh(eod)
    assert '重点复核' not in page.text_content('#verdict')
    assert '单日拉动' in page.text_content('#verdict')
    good=deepcopy(eod)
    good['analysis']['stock']['net5']=120
    refresh(good)
    assert '重点复核' in page.text_content('#verdict')
    page.clock.set_fixed_time(stamp(D[0],17))
    page.evaluate('expire()')
    assert not page.text_content('#verdict') and not page.is_visible('#holdings')
    moment=pulse_samples.T
    page.clock.set_fixed_time(moment)
    live=ns.Desk(pulse_samples.POOL)
    series=pulse_samples.sequence(live.pulse)
    quotes=pulse_samples.tape(moment,3)
    market=ns.context(live.pool,quotes)
    market.update(ns.heat(live.pool,quotes,[]))
    live.publish(moment,'wait','合成盘中',D[1],market,indices=[dict(code='510300',name='沪深300',d=0)],
                 stage='盘中',analysis=dict(pulse=series))
    refresh(live.last)
    page.click('[data-tab=core]')
    assert '龙头候选 1 组' in page.inner_text('#coreTitle'),page.text_content('#alert')
    assert '中军候选 1 组' in page.inner_text('#coreTitle')
    assert '估算持续流入' in page.inner_text('#flowRecords')
    live.paper.dd=.05
    live.publish(moment,'wait','合成盘中',D[1],market,indices=[dict(code='510300',name='沪深300',d=0)],
                 stage='盘中',analysis=dict(pulse=series))
    refresh(live.last)
    assert '估算持续流入' not in page.text_content('#flowRecords')
    assert '回撤' in page.text_content('#alert')
    assert not errors,errors
    page.close()
    print('Online alerts, risk pause, invalid snapshot, cross-day flow, expiry and 7 widths OK')


if __name__=='__main__':
    with sync_playwright() as runner:
        browser=runner.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
        offline(browser)
        online(browser)
        browser.close()
