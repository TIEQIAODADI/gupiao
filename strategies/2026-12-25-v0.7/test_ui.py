# 2026-12-25 v0.7. Local synthetic UI tests. No actual trading data.
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
r=Path(sys.argv[1])
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=__import__('os').environ.get('CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
 for w in (360,390,1366):
  t=b.new_page(viewport={'width':w,'height':880})
  errors=[]
  t.on("pageerror",lambda e: errors.append(str(e)))
  t.route('**/*',lambda q:q.fulfill(path=r/q.request.url.split('/')[-1].split('?')[0]) if q.request.url.split('/')[-1].split('?')[0] in ['new.html','app.js','style.css'] else q.fulfill(json={'error':'test fixture'}))
  t.goto('http://localhost/new.html')
  assert t.locator('#b7title').inner_text().startswith('数据未核实')
  t.evaluate("""() => {
   const ts=new Date(Date.now()+28800000).toISOString().slice(0,19).replace('T',' ');
   state.data={ts,state:'盘中',sentiment:{date:ts.slice(0,10),state:'验证',zt_count:4,max_lbc:3,premium:-.012,sectors:[
   {sector:'测试方向',count:3,stocks:[{name:'样例甲',one_word:true},{name:'样例乙',one_word:false},{name:'样例丙',one_word:false}]},
   {sector:'<b>test</b>',count:1,stocks:[{name:'样例丁',one_word:false}]}]}};
   document.dispatchEvent(new Event('visibilitychange'))
  }""")
  assert t.locator('#b7lead').inner_text()=='测试方向'
  assert t.locator('#b7list b b').count()==0
  assert t.evaluate('document.documentElement.scrollWidth')<=w
  t.locator('#b7mode button').last.click()
  assert t.locator('#b7list strong').first.inner_text()=='2 家'
  t.locator('#b7list summary').first.click()
  assert '样例甲' not in t.locator('#b7list p').first.inner_text()
  for tab in ['hold','etfgrid','sent','brief']:
   t.locator('[data-tab="'+tab+'"]').click()
   assert t.locator('#view-'+tab).is_visible()
   assert t.locator('main>section:visible').count()==1
  for update in ["{...state.data,ts:'2020-01-01 15:00:00'}","null"]:
   t.evaluate("state.data="+update+";document.dispatchEvent(new Event('visibilitychange'))")
   assert not t.locator('#b7list').inner_text()
  print(w,errors)
  assert not errors
  t.close()
 b.close()
