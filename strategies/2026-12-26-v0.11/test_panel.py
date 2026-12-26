"""2026-12-26 v0.11 · synthetic snapshot to browser, no network market data."""
from copy import deepcopy
from datetime import timedelta
import os

from playwright.sync_api import sync_playwright
from assemble import page
from test_pulse import A, POOL, T, sequence, p, EmptyThemes

SIZES = [320,360,390,768,820,1024,1366]


def fixture():
    data=sequence(p.PulseDesk(POOL,themes=EmptyThemes()))
    live=dict(label='延续观察', note='合成复核', code=A, name='合成观察', prior='2026-12-25')
    paper=dict(stop='', n=0, holding=0, net=0, dd=0, wins=0, since='合成', last=[], eligible=False)
    return dict(ts=f'{T:%Y-%m-%d %H:%M:%S}', stage='盘中', version='2026-12-26.11',
                daily=dict(status='wait', day=f'{T:%Y-%m-%d}', until='2026-12-29', paper=paper, review=live),
                market=dict(n=40,total=40,rise=10,fall=30,flat=0,breadth=.25,top=['组甲'],sectors=[]),
                indices=[dict(name='沪深300',code='510300',d=0)],topics=[],analysis=dict(pulse=data))


def widths(tab):
    for w in SIZES:
        tab.set_viewport_size(dict(width=w,height=900))
        for k in ('test','list','risk','home','core'):
            tab.evaluate('key=>document.querySelector("[data-tab="+key+"]").click()', k)
            assert tab.evaluate('document.documentElement.scrollWidth')<=w,(k,w)
        if os.getenv('PULSE_SHOT') and w in (390,1366):
            tab.screenshot(path=os.environ['PULSE_SHOT']+str(w)+'.png')


def check(browser):
    errors,requests=[],[]
    tab=browser.new_page()
    tab.set_default_timeout(5000)
    tab.on('pageerror',lambda e:errors.append(str(e)))
    tab.on('request',lambda r:requests.append(r.url))
    tab.set_content(page(True))
    assert tab.locator('#core').is_visible()
    assert not tab.locator('#refresh').is_visible()
    widths(tab)
    for i,x in enumerate(['10','15','20','18']):
        tab.locator('#flowInput input').nth(i).fill(x)
    tab.click('#flowInput button')
    assert '末段出现净流出' in tab.inner_text('#flowResult')
    tab.locator('#flowInput input').last.fill('22')
    assert not tab.inner_text('#flowResult')
    tab.click('#flowInput button')
    assert '仍需逐分钟' in tab.inner_text('#flowResult')
    assert not requests and not errors,(requests,errors)
    print('offline and flow calculator OK')
    tab.close()

    tab=browser.new_page()
    tab.clock.set_fixed_time(T)
    tab.on('pageerror',lambda e:errors.append(str(e)))
    tab.set_default_timeout(5000)
    data=[fixture()]
    html=page()
    tab.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html') if r.request.url.endswith('/')
              else r.fulfill(json=data[0]))
    tab.goto('http://localhost/')
    ready="()=>!document.querySelector('#refresh').disabled"
    tab.wait_for_function(ready)
    tab.click('#homeCore button')
    assert '龙头候选 1 组' in tab.inner_text('#coreTitle'),tab.inner_text('#coreTitle')
    assert '中军候选 1 组' in tab.inner_text('#coreTitle')
    assert '估算持续流入' in tab.inner_text('#flowRecords')
    assert '估算持续流入' in tab.text_content('#watchCore')
    widths(tab)

    def update(obj):
        data[0]=obj
        tab.click('#refresh')
        tab.wait_for_function(ready)

    missing=fixture()
    for f in missing['analysis']['pulse']['flows']:
        f.update(state='missing',note='缺失')
    update(missing)
    assert '分钟资金待核对' in tab.inner_text('#coreTitle')
    assert '估算持续流入 0' not in tab.inner_text('#coreTitle')
    old=fixture()
    out=deepcopy(old)
    f=out['analysis']['pulse']['flows'][0]
    f.update(state='out',tail=-1,note='合成尾盘转弱',name='<img src=x>')
    update(out)
    assert '近期转出' in tab.text_content('#call')
    assert '近期转出' in tab.text_content('#watchCore')
    assert not tab.locator('#core img').count()
    for kind in ['reversed','invalid','pause','old','version','mismatch','stale','risk']:
        x=deepcopy(old)
        core=x['analysis']['pulse']
        if kind=='reversed':
            core['flows'][0]['bins'][-1]=-1
        elif kind=='invalid':
            core['groups'][0]['n']=1
        elif kind=='pause':
            x['daily'].update(status='pause',reason='暂停',review=None)
        elif kind=='old':
            x['version']='2026-12-25.9'
        elif kind=='version':
            x['version']='fake'
        elif kind=='mismatch':
            core['flows'][0]['end']='14:50'
        elif kind=='stale':
            core['asof']=(T-timedelta(seconds=181)).isoformat()
        else:
            x['daily']['paper']['stop']='触发保护'
        update(x)
        assert not tab.locator('#coreGroups article').count(),kind
        assert not tab.locator('.flowRow').count(),kind
        assert '合成尾盘转弱' not in tab.text_content('main'),kind
    update(old)
    tab.clock.set_fixed_time(T+timedelta(seconds=181))
    tab.evaluate('expirePulse()')
    assert not tab.locator('.flowRow').count()
    assert '估算持续流入' not in tab.text_content('#watchCore')
    close=T.replace(hour=15,minute=40)
    tab.clock.set_fixed_time(close)
    recap=deepcopy(old)
    recap.update(ts=f'{close:%Y-%m-%d %H:%M:%S}',stage='收盘',close_day=f'{T:%Y-%m-%d}')
    recap['daily'].update(status='empty',review=None)
    recap['analysis']['pulse']=sequence(p.PulseDesk(POOL,themes=EmptyThemes()),T.replace(hour=14,minute=55))
    recap['analysis']['pulse']['mode']='recap'
    update(recap)
    assert '尾盘记录' in tab.inner_text('#coreMessage')
    assert tab.locator('#coreGroups article').count()==1
    assert not errors,errors
    print('live, expiry, suppression, recap and 7 widths OK')
    tab.close()


if __name__=='__main__':
    with sync_playwright() as runtime:
        browser=runtime.chromium.launch(executable_path=os.getenv('CHROME'))
        check(browser)
        browser.close()
