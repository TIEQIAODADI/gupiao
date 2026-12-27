"""v0.17 offline smoke checks, no external requests."""
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from dashboard import build

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    path=Path(tmp)/'report.html'
    build(path)
    browser=pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv)>1 else None)
    pg=browser.new_page()
    errors=[]
    pg.on('pageerror',lambda exc:errors.append(str(exc)))
    pg.on('request',lambda r:errors.append(r.url) if not r.url.startswith('file:') else None)
    pg.goto(path.as_uri())
    for width in [320,390,768,1366]:
        pg.set_viewport_size(dict(width=width,height=840))
        assert pg.evaluate('document.documentElement.scrollWidth<=innerWidth')
    count=0
    for period in ['full','later','common']:
        pg.select_option('#period',period)
        for term in pg.locator('#months option').evaluate_all('xs=>xs.map(x=>x.value)'):
            pg.select_option('#months',term)
            for val in pg.locator('#variant option').evaluate_all('xs=>xs.map(x=>x.value)'):
                pg.select_option('#variant',val)
                assert pg.locator('#rows tr').count()==5
                assert 'NaN' not in pg.locator('body').inner_text()
                count+=1
    assert count==19
    pg.select_option('#period','later')
    pg.select_option('#months','12')
    pg.select_option('#variant','6-15000-5')
    for key in ['history','cash','blend','volatility','vol_heat']:
        pg.locator(f'button[data-name="{key}"]').click()
        assert pg.locator('#review').input_value()==key
        assert pg.locator('.bar').count()==8
    assert '12.93%' in pg.locator('#stats').inner_text()
    pg.select_option('#variant','6-30000-5')
    assert '7.72%' in pg.locator('#stats').inner_text()
    assert not errors,errors
    print(count,'scenarios, 4 sizes, 5 role switches OK')
    browser.close()
