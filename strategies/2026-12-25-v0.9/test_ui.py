# v0.9 2026-12-25. Synthetic fixtures for local browser testing only.
from playwright.sync_api import sync_playwright
from pathlib import Path
import os,sys,datetime as dt
stamp=dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
day=stamp.date().isoformat()
record={'version':'2026-12-25.9','stage':'收盘','close_day':day,'ts':stamp.strftime('%Y-%m-%d %H:%M:%S'),
'daily':dict(day=day,until='2026-12-28',status='observe',watch=dict(name='测试样例',code='600001',sector='行业',model='low',reason='模拟'),reason='仅模拟跟踪，不构成买入候选。次日开盘重新核对跳空和成本。',paper=dict(since='测试',n=0,wins=0,holding=0,net=0,dd=0,last=[])),
'market':dict(breadth=.1365,top=[],n=5000,total=5200,rise=682,fall=4284,flat=34,limit=25,rate=.37,premium=-.014,avg=-.027,sectors=[dict(name=k,n=40,up=.65,change=.004,lead=.031,strong=i<2) for i,k in enumerate(['水上运输业','货币金融服务','资本市场服务','其他金融业','航空运输业','煤炭开采和洗选业'])]),
'topics':[dict(name=k,n=i+2,free=i+1,height=2,names=['<img src=x>']) for i,k in enumerate(['银行','证券','数据要素','固态电池','稀土永磁'])],
'indices':[dict(name=k,d=-.01) for k in ['沪深300','中证500','创业板']]}
record['daily']['assessment']=dict(label='降低优先级',note='双负')
record['analysis']=dict(stock=dict(day=day,code='600001',net=-1678000,net5=-3550000,positive=1),
  turnover=[dict(name='行业测试',amount=120000000,change=.01,share=.7,n=20)],
  funds=[dict(name='板块测试',net=-7300000,net5=-30000000,ratio=-3)],board_count=8)
def check(page,payload,w):
    page.set_default_timeout(5500)
    page.route('**/*',lambda r:r.fulfill(path=sys.argv[1]) if r.request.url.endswith('/') else r.fulfill(json=payload[0],status=payload[1]))
    page.goto('http://localhost/')
    page.wait_for_function("!document.getElementById('refresh').disabled")
    for key in ['home','list','risk','test']:
        page.locator('nav [data-tab='+key+']').click()
        assert page.locator('#'+key).is_visible() and page.locator('main section:visible').count()==1
        assert page.evaluate('document.documentElement.scrollWidth')<=w
        if key=='home':
            assert '行业测试' in page.locator('#finance9').inner_text()
            page.locator('.links9 button').last.click()
            assert '板块测试' in page.locator('#finance9').inner_text()
            assert '1 / 8' in page.locator('#summary9').inner_text()
            if os.getenv('SHOT'):page.screenshot(path=os.getenv('SHOT')+str(w)+'.png',full_page=True)
            page.locator('.topic summary').first.click()
            assert page.locator('.topic img').count()==0
            page.locator('.links button').last.click()
        if key=='list':
            assert '降低优先级' in page.locator('#verdict').inner_text()
            assert '测试样例' in page.locator('#watch').inner_text()
        if key=='risk':
            page.fill('#price','10');page.locator('#calc button').click();assert '200 股' in page.locator('#cost').inner_text()
            page.fill('#price','45');page.locator('#calc button').click();assert '不足一手' in page.locator('#cost').inner_text()
    payload[0]=dict(record,stage='盘中',close_day=None,daily=dict(record['daily'],status='wait',assessment=None,watch=None,review=dict(code='600001',name='测试样例',label='价格修复',note='仅观察',stamp='09:50',topics=[])))
    page.click('#refresh');page.wait_for_function("!document.getElementById('refresh').disabled")
    assert '价格修复' in page.locator('#verdict').text_content() and '价格修复' in page.locator('#call').text_content()
    for d,st in [(dict(record,ts='2020-01-01 15:00:00'),200),(dict(record,close_day='1999-01-01'),200),({},503)]:
        payload[:]=[d,st]
        page.click('#refresh');page.wait_for_function("!document.getElementById('refresh').disabled")
        assert not page.locator('#topics details').count() and '测试样例' not in page.locator('#watch').inner_text()
        assert not page.locator('#finance9 .data').count() and not page.locator('#verdict').text_content()
        assert '暂停选股' in page.locator('#alert').inner_text()
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
    for w in (360,390,768,1366):
        t=b.new_page(viewport={'width':w,'height':840})
        errors=[]
        t.on('pageerror',lambda e:errors.append(str(e)))
        check(t,[record,200],w)
        assert not errors,errors
        t.close()
        print(w,'OK')
    b.close()
