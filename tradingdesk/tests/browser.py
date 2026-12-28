"""2026-12-28 v0.19. Test both layouts with offline synthetic UI fixtures."""
import os
import tempfile
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

app=Path(__file__).resolve().parents[1]/'app'
sys.path.insert(0,str(app))
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pl:
    os.environ['TRADINGDESK_PAPER_FILE']=str(Path(tmp)/'test.db')
    import server as s
    s.CONFIG_PATH=Path(tmp)/'absent.json'
    html=(app/'static/index.html').read_text(encoding='utf8')
    browser=pl.chromium.launch(executable_path=os.environ.get('CHROMIUM_BIN'))
    for width in [390,1280]:
        page=browser.new_page(viewport={'width':width,'height':840},timezone_id='Asia/Shanghai')
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        def respond(route):
            if route.request.url=='http://localhost/':
                return route.fulfill(body=html,content_type='text/html')
            if route.request.url.startswith('http://localhost/api/snapshot'):
                s.DESK.publish(s.now(),'wait','离线测试',s.now().date().isoformat(),stage='盘前')
                return route.fulfill(json=s.DESK.get(True))
            return route.abort()
        page.route('**/*',respond)
        page.goto('http://localhost/')
        page.get_by_text('首回踩消息',exact=False).first.wait_for(timeout=4000)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.locator('button[data-id="study"]').click(timeout=2000)
        assert page.get_by_text('首回踩独立研究',exact=False).is_visible()
        assert not errors,errors
        print(width,'OK')
        page.close()
    browser.close()
