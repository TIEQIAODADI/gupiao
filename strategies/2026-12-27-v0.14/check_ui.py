"""Local-only browser smoke test. No access to the service or outside quotes."""
import argparse
from unittest.mock import patch
import datetime as dt
from playwright.sync_api import sync_playwright
import release
from test_release import E, AT, K, live

def check(chromium):
    desk=E.Desk({K:''})
    desk.publish(AT,'wait','等待下一次复核',stage='休市')
    sample=desk.last
    html=release.page()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        pg=b.new_page()
        errors=[]
        pg.on('pageerror',lambda exc:errors.append(str(exc)))
        pg.clock.install(time=AT)
        status='normal'
        def route(req):
            path=req.request.url
            assert path.startswith('http://local.test/')
            if path.endswith('/'):return req.fulfill(content_type='text/html; charset=utf-8',body=html)
            if status=='down' or (status=='light' and '?' not in path):return req.fulfill(status=503)
            return req.fulfill(json=sample)
        pg.route('**/*',route)
        pg.goto('http://local.test/')
        pg.wait_for_selector('.hero')
        def click(text):pg.get_by_role('button',name=text).click()
        def verify(text):
            pg.get_by_text(text,exact=False).first.wait_for(state='visible',timeout=2200)
        def width():
            assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
        for w in (320,390,768,1366):
            pg.set_viewport_size(dict(width=w,height=850))
            verify('休市 · 暂无计划')
            width()
            click('模拟风控')
            verify('暂无模拟持仓')
            width()
            click('回测对照')
            pg.select_option('#period','extension')
            pg.select_option('#cost','5')
            verify('146.96 元')
            pg.select_option('#cost','10')
            verify('71.17 元')
            pg.select_option('#period','full')
            verify('已触发保护')
            width()
            click('今日判断')
        d,seed=live()
        seed['watch']['name']='<img src=x onerror=alert(1)>'
        desk.seed=seed
        with patch.object(E,'now',return_value=AT):
            desk.publish(AT,'wait','',AT.date().isoformat(),stage='盘中',
                     analysis=dict(lens=d['lens'],pulse=d['pulse'],live=d['review']))
        sample=desk.last
        click('刷新数据')
        verify('可人工复核')
        assert pg.locator('img').count()==0
        pg.set_viewport_size(dict(width=320,height=700))
        width()
        status='light'
        click('刷新数据')
        verify('精简快照')
        status='down'
        click('刷新数据')
        verify('服务暂不可用')
        assert K not in pg.locator('#today').inner_text()
        status='normal'
        sample['ts']=(AT-dt.timedelta(minutes=4)).strftime('%Y-%m-%d %H:%M:%S')
        click('刷新数据')
        verify('快照过期或时钟异常')
        sample['version']='old'
        click('刷新数据')
        verify('版本不一致')
        assert not errors,errors
        print('4 widths, 3 tabs, costs, expiry, escaping, light mode, outage and version checks OK')
        b.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--chromium')
    check(parser.parse_args().chromium)
