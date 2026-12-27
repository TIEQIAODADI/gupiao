"""v0.17.1 • Run against the assembled files with an isolated ledger and local fixtures."""
import datetime as dt
import json
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright


def verify(folder, browser_path):
    with tempfile.TemporaryDirectory() as tmp:
        sys.modules['market'] = types.ModuleType('market')
        srv = types.ModuleType('testservice')
        srv.__file__ = str(folder/'server.py')
        with patch.dict(os.environ,TRADINGDESK_PAPER_FILE=str(Path(tmp)/'state.db')):
            exec(compile(Path(srv.__file__).read_text(),srv.__file__,'exec'),vars(srv))
        desk = srv.DESK
        at = dt.datetime.fromisoformat('2026-12-28T10:15:00+08:00')
        sample = srv.DAVIS_COHORT['samples'][0]
        code = sample['code']
        assert all(s['code'] in desk.pool for s in srv.DAVIS_COHORT['samples'])
        q = dict(code=code,name=sample['name'],price=10.,prev=9.,stamp='20261228101455')
        def snapshot(stage, when, quote, status='wait'):
            with patch.object(srv,'now',return_value=when):
                desk.publish(when,status,'test',stage=stage,long_marks={code:quote})
                a,b = desk.get(),desk.get(True)
                assert a['davis']==b['davis'] and '_long_marks' not in a and '_long_marks' not in b
                assert a['daily']['version']=='2026-12-27.14' and not a['daily']['candidate']
                return a
        rest = snapshot('休市',at,q)
        assert not rest['davis']['quotes']
        for bad in [None,{},dict(q,price=0),dict(q,price=float('nan')),dict(q,name='ST样例'),
                    dict(q,stamp='20261228101159'),dict(q,stamp='20261228101501'),
                    dict(q,stamp='20261225101459'),dict(q,code='000000')]:
            assert not snapshot('盘中',at,bad)['davis']['quotes']
        assert not snapshot('盘中',at,q,'pause')['davis']['quotes']
        assert not snapshot('盘中',at.replace(hour=12),q)['davis']['quotes']
        close=at.replace(hour=16)
        assert not snapshot('收盘',close,q)['davis']['quotes']
        assert snapshot('收盘',close,dict(q,stamp='20261228150000'))['davis']['mode']=='close'
        live=snapshot('盘中',at,q)
        assert live['davis']['quotes'][code]['price']==10.
        assert live['daily']['paper']==rest['daily']['paper']
        with patch.object(srv,'now',return_value=at+dt.timedelta(seconds=181)):
            assert not desk.get()['davis']['quotes']
        print('quote validity, full/light, isolation OK')
    html=(folder/'index.html').read_text()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=browser_path)
        page=browser.new_page()
        page.set_default_timeout(3500)
        page.clock.install(time=at)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        mode='rest'
        def serve(route):
            url=route.request.url
            if url=='http://test.local/':
                return route.fulfill(content_type='text/html; charset=utf-8',body=html)
            if not url.startswith('http://test.local/api/snapshot'):
                errors.append(url)
                return route.abort()
            if mode=='down' or (mode=='light' and '?' not in url):
                return route.fulfill(status=503)
            return route.fulfill(json=rest if mode=='rest' else live)
        page.route('**/*',serve)
        page.goto('http://test.local/#davis')
        def see(value):
            page.get_by_text(value,exact=False).first.wait_for(state='visible')
        def tab(key):
            page.locator('[data-id="'+key+'"]').click()
        see('休市 · 历史样本')
        assert page.locator('#longRows article').count()==4
        report=page.locator('#comparison')
        assert '11.57%' in report.locator('#stats').inner_text()
        for w in (320,390,768,1366):
            page.set_viewport_size({'width':w,'height':900})
            for key in ('today','book','study','davis'):
                tab(key)
                assert page.locator('#'+key).is_visible()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        count=0
        for period in ('full','later','common'):
            report.locator('#period').select_option(period)
            for term in report.locator('#months option').evaluate_all('xs=>xs.map(x=>x.value)'):
                report.locator('#months').select_option(term)
                for v in report.locator('#variant option').evaluate_all('xs=>xs.map(x=>x.value)'):
                    report.locator('#variant').select_option(v)
                    assert report.locator('#rows tr').count()==5
                    count+=1
        assert count==19
        report.locator('#period').select_option('later')
        report.locator('#months').select_option('12')
        report.locator('#variant').select_option('6-30000-5')
        assert '7.72%' in report.locator('#stats').inner_text()
        tab('study')
        page.locator('#study #cost').select_option('10')
        see('71.17 元')
        tab('davis')
        mode='light'
        page.locator('#refresh').click()
        see('腾讯盘中 1/4')
        assert '7.72%' in report.locator('#stats').inner_text()
        page.clock.fast_forward(176000)
        assert '腾讯盘中' not in page.locator('#longMode').inner_text()
        mode='down'
        page.locator('#refresh').click()
        see('长线快照暂不可用')
        assert not page.locator('#longRows article').count()
        assert not errors,errors
        browser.close()
        print('4 tabs / 4 widths / 19 scenarios / degraded service OK')


if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve(),sys.argv[2] if len(sys.argv)>2 else None)
