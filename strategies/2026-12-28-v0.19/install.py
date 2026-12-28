"""v0.19 / 2026-12-28 · 在私有 v0.18 副本离线组装，不访问配置、网络和部署接口。"""
import sys,ast,csv
from pathlib import Path
home=Path(__file__).parent
def one(x,k,v):
    if x.count(k)!=1:raise ValueError('版本不符 '+k[:40])
    return x.replace(k,v)
def build(src,dest):
    assert src.resolve()!=dest.resolve()
    s=(src/'server.py').read_text()
    s=one(s,"VERSION='2026-12-27.18'","VERSION='2026-12-28.19'")
    s=one(s,'class Desk:',(home/'rules.py').read_text()+'\n'+(home/'live.py').read_text()+'\nclass Desk:')
    s=one(s,'self.store=PaperStore(self,state_path)','self.store=PaperStore(self,state_path)\n        self.rp=RPInbox(self)')
    s=one(s,'},davis=view)','},davis=view,pullback=self.rp.view(data))')
    s=one(s,'        def enrich():',"""            if status!='pause' and (not closed or status in ('observe','empty')):
                try:self.rp.start(dates,qs)
                except Exception:pass
        def enrich():""")
    ast.parse(s)
    h=(src/'index.html').read_text()
    h=one(h,'20261227v18','20261228v19').replace('2026-12-27.18','2026-12-28.19')
    h=one(h,'  if(q)body+=card(','''  if(!stop&&data?.pullback){
    const box=data.pullback;
    const events=box.items.map(x=>'<p style="white-space:pre-line">'+esc(x.text)+'<br><small>'+esc(x.receipt)+' · 触发记录，查看时需重新核对</small></p>').join('');
    body+=card('首回踩消息 · 仅模拟', '<div class="line">'+flag(box.channel)+'<small>'+esc([box.day,box.slot,box.note].filter(Boolean).join(' · '))+'</small></div>'+
      (events||'<p>暂无已记录信号</p>')+'<small>日线 / 分时 / 昨日日线＋今日分时　每类每天最多一条。独立研究，不进入交易计划。详见回测页。</small>');
  }
  if(q)body+=card(''')
    table='<div class="card"><h3>首回踩独立研究 · v0.19</h3><p>120 只固定主板样本 · 单边滑点 5 基点 · 扣费后 · 2026-12-28</p>'
    for row in list(csv.reader((home/'results.csv').open()))[1:]:
        if row[0] not in ('长留出','短留出','短全段') or row[2]!='5':continue
        label={'长留出':'日线长留出','短留出':row[1]+'短留出','短全段':row[1]+'短全段'}[row[0]]
        val=f'收益 {row[10]}% · 回撤 {row[11]}% · 胜率 {row[7]}%' if int(row[6]) else '无平仓，无法评价'
        table+=f'<p><b>{label}</b>　{row[6]} 笔　{val}<br><small>{row[3]} 至 {row[4]}</small></p>'
    table+='<small>新浪未复权日线 / 5 分钟线，固定样本有幸存者偏差。短全段含短留出，不能相加。分时只有约两个月，盈利能力未证实。</small></div>'
    h=one(h,'<section id="study" hidden>','<section id="study" hidden>'+table)
    dest.mkdir(exist_ok=True)
    (dest/'server.py').write_text(s)
    (dest/'index.html').write_text(h)
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
