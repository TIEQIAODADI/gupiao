"""2026-12-27 v0.13 · browser checks. Real frozen timing aggregates, synthetic live snapshots."""
from copy import deepcopy
from datetime import timedelta
import os
from playwright.sync_api import sync_playwright

import release
from test_monitor import ns, T, DAY, day_at, sample, setup_lens, A, B

SIZES=[320,360,390,768,820,910,1024,1366]


def widths(t):
    for w in SIZES:
        t.set_viewport_size(dict(width=w,height=940))
        for k in ('home','core','list','risk','test','monitor'):
            t.evaluate('k=>document.querySelector("[data-tab="+k+"]").click()',k)
            assert t.is_visible('#'+k)
            assert t.evaluate('document.documentElement.scrollWidth')<=w,(k,w)
        if os.getenv('CYCLE_SHOT') and t.is_visible('#cycleCard') and w in (390,1366):
            t.screenshot(path=os.environ['CYCLE_SHOT']+str(w)+'.png')


def offline(b):
    errors,requests=[],[]
    t=b.new_page()
    t.set_default_timeout(5000)
    t.on('pageerror',lambda e:errors.append(str(e)))
    t.on('request',lambda q:requests.append(q.url))
    t.set_content(release.page(True))
    assert t.is_visible('#monitor') and not t.is_visible('#cycleCard')
    assert '32 组' in t.inner_text('#timingSample') and '129.30' in t.inner_text('#returns13')
    assert '−10.02' in t.inner_text('#timingSummary')
    t.click('#timeModel [data-mode=platform]')
    assert '+10.86' in t.inner_text('#returns13')
    t.click('#timeSlip [data-mode="10"]')
    assert '−10.24' in t.inner_text('#returns13')
    for i,x in enumerate([25,42,-2,26,40,2]):
        t.locator('#phaseFields input').nth(i).fill(str(x))
    assert '退潮' in t.inner_text('#phaseResult')
    t.locator('#phaseFields input').first.fill('110')
    assert '退潮' not in t.inner_text('#phaseResult')
    widths(t)
    assert not requests and not errors,(requests,errors)
    t.close()
    print('offline, paired slip, market simulator and 8 widths OK')


def live_snapshot():
    desk=ns.Desk(sample.POOL)
    series=sample.sequence(desk.pulse)
    quotes=sample.tape(T,3)
    market=ns.context(desk.pool,quotes)
    market.update(ns.heat(desk.pool,quotes,[]))
    lens=ns.market_lens(desk,DAY[:2],quotes,market,{},T,False)
    series['guards']=[dict(code=A,name='合成甲',group='合成行业',anchor=B,complete=True,
        label='失效预警',flags=['分钟资金转出','中军失守开盘价和均价'])]
    series['groups'][0]['leader']=None
    desk.publish(T,'wait','测试',DAY[1],market,indices=[dict(name='沪深300',code='510300',d=0)],
                 stage='盘中',analysis=dict(pulse=series,lens=lens))
    return desk.last


def online(b):
    errors=[]
    t=b.new_page()
    t.set_default_timeout(5000)
    t.on('pageerror',lambda e:errors.append(str(e)))
    html=release.page()
    current=[setup_lens().last,200]
    t.clock.set_fixed_time(day_at(2))
    t.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html') if r.request.url.endswith('/')
            else r.fulfill(json=current[0],status=current[1]))
    ready='()=>!document.querySelector("#refresh").disabled'
    t.goto('http://localhost/')
    t.wait_for_function(ready)
    def refresh(obj,status=200):
        current[:]=[obj,status]
        t.click('#refresh')
        t.wait_for_function(ready)
    assert '主升' in t.inner_text('#jump13'),t.inner_text('#alert')
    t.click('#jump13 button')
    assert '主线候选' in t.inner_text('#mainlines') and '三板及以上' in t.inner_text('#mainlines')
    assert len(t.locator('#trace13>div').all())==3
    widths(t)
    for invalid in ['funds','date','pressure']:
        bad=deepcopy(setup_lens().last)
        lens=bad['analysis']['lens']
        if invalid=='funds':lens['topics'][0]['flow']['net5']=10
        if invalid=='date':lens['trace'][1]['day']=DAY[0]
        if invalid=='pressure':lens['phase']='退潮'
        refresh(bad)
        assert not t.text_content('#trace13') and '主线候选' not in t.text_content('#mainlines')
    t.clock.set_fixed_time(T)
    live=live_snapshot()
    refresh(live)
    assert '失效预警' in t.text_content('#leaderChecks') and '失效预警' in t.text_content('#jump13')
    t.clock.set_fixed_time(T+timedelta(seconds=181))
    t.evaluate('expirePulse();showMonitor(latest)')
    assert '合成甲' not in t.text_content('#leaderChecks') and '合成甲' not in t.text_content('#coreGuard')
    t.clock.set_fixed_time(T)
    refresh(live)
    assert '失效预警' in t.text_content('#coreGuard')
    refresh({},503)
    assert not t.text_content('#coreGuard') and '合成甲' not in t.text_content('#jump13')
    assert not t.is_visible('#jump13') and '503' in t.inner_text('#alert')
    assert not errors,errors
    t.close()
    print('live risk alerts, TTL, missing evidence, HTTP 503 and 8 widths OK')


if __name__=='__main__':
    with sync_playwright() as runner:
        browser=runner.chromium.launch(executable_path=os.getenv('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
        offline(browser)
        online(browser)
        browser.close()
