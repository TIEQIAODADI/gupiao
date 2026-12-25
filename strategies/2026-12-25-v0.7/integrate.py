# 2026-12-25 v0.7. Apply to a local copy only.
from pathlib import Path
import hashlib,sys
here=Path(__file__).parent
def get(f):return (here/f).read_text()
def build(doc):
 assert hashlib.sha256(doc.encode()).hexdigest()=='192b6c582ce9fe0b4d8830db1936f6f9dfb49cfc1e70d8257b3d981522f1ae3c', 'Review changed template before integrating'
 def change(a,b):
  nonlocal doc
  assert doc.count(a)==1,a
  doc=doc.replace(a,b)
 change('TradingDesk · 中期波段 / 可上车 / 可转债','TradingDesk · 题材复盘与波段研究')
 change('</head>','<style>\n'+get('panel.css')+'</style>\n</head>')
 change('<body>','<body data-brief>')
 change('<nav class="tabs">','<nav class="tabs" aria-label="工作区">\n      <button class="on" data-tab="brief">题材复盘</button>')
 change('data-tab="hold" class="on"','data-tab="hold"')
 change('id="view-hold">','id="view-hold" hidden>')
 change('<main class="wrap">','<main class="wrap">\n'+get('panel.html'))
 change('>优先</button>','>旧信号</button>')
 change('📌 今日操作（自动选股·去弱留强）','旧版模拟信号 · 未经本次验证')
 change('系统自动从「可上车 + 高波动中段 + 涨停强票」里选最强、剔除极高风险，直接给买卖点。你只负责下单。','以下为旧规则观察记录，不参与抗跌低波研究，交易由本人决定。')
 change('</body>','<script>\n'+get('panel.js')+'</script>\n</body>')
 assert doc.count('?v=20261224e')==2
 return doc.replace('?v=20261224e','?v=20261225s7')
if __name__=='__main__':
 p,q=map(Path,sys.argv[1:])
 assert p.resolve()!=q.resolve()
 q.write_text(build(p.read_text()))
