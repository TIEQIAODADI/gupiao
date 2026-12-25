# Build v0.9 against the 2026-12-25 v0.8 sources without copying private deployment files into Git.
from pathlib import Path
import ast,sys,hashlib
root=Path(__file__).resolve().parent
def replace(a,b,c):
    if a.count(b)!=1:raise ValueError('unexpected anchor '+b[:28])
    return a.replace(b,c)
def compose(base):
    e=(base/'engine.py').read_text()
    if hashlib.sha256(e.encode()).hexdigest()!='71d776b5edae2b934f7387f9b1d674c9f46f20fd19b40cf6cce8484b8c49ff1d':raise ValueError('base changed')
    for a,b in [
      ('2026-12-25.8','2026-12-25.9'),('v0.8','v0.9'),
      ("stocks.append((str(item.get('stock_name',''))[:12],item.get('up_limit_type')=='一',int(item.get('up_limit_keep_times') or 1)))","stocks.append((str(item.get('stock_name',''))[:12],item.get('up_limit_type')=='一',int(item.get('up_limit_keep_times') or 1),k))"),
      ("names=[s[0] for s in stocks[:8]]","names=[s[0] for s in stocks[:8]],members=[s[3] for s in stocks]"),
      ('amount=amt*10000,d=','volume=vol,amount=amt*10000,d='),
      ('class Desk:',(root/'analysis_layer.py').read_text()+'\nclass Desk:'),
      ("if not cal or cal[-1][0]!=day or len(set(x[0] for x in cal))!=60:", "if not cal or cal[-1][0]!=day or [x[0] for x in cal]!=sorted(set(x[0] for x in cal)) or len(cal)!=60:"),
      ('self.topic={};','self.seed=None;self.flows={};self.topic={};'),
      ("stage='',scan=None):","stage='',scan=None,analysis=None):"),
      ("watch=pick,paper=self.paper.public(),version=VERSION","watch=pick,paper=self.paper.public(),version=VERSION,review=(analysis or {}).get('live'),assessment=(analysis or {}).get('assessment')"),
      ('market=ctx,topics=theme or [],indices=indices or [],scan=scan)',"market=ctx,topics=[{k:v for k,v in g.items() if k!='members'} for g in (theme or [])],indices=indices or [],scan=scan,analysis=analysis)"),
      ('data=dict(data,market=None,topics=[],indices=[],scan=None,','data=dict(data,market=None,analysis=None,topics=[],indices=[],scan=None,'),
      ("daily=dict(data['daily'],status='pause',","daily=dict(data['daily'],review=None,assessment=None,status='pause',"),
      ("        def push(status,msg,pick=None,scan=None):\n            self.publish(at,status,msg,day,ctx,topics,ix,pick,stage,scan)", """        try:layer=review_layer(self,day,dates,ctx,qs,topics,at,closed)
        except Exception:layer={'turnover':[],'funds':[],'stock':None,'board_count':len(SECTOR_CODES)}
        def push(status,msg,pick=None,scan=None):
            result=copy.deepcopy(layer)
            if closed and status in ('observe','empty'):
                handoff(self,result,day,dates,qs,topics,pick)
            self.publish(at,status,msg,day,ctx,topics,ix,pick,stage,scan,result)"""),
      ("            push('wait','收盘前只观察市场，15:35 后核对完整日线。');return 130","""            live=layer.get('live') or {}
            push('wait',live.get('note','收盘前只观察市场，15:35 后核对完整日线。'));return 90""")
    ]:e=replace(e,a,b)
    ast.parse(e)
    html=(base/'index.html').read_text()
    js=(base/'ui.js').read_text()
    html=html.replace('20261225v8','20261225v9').replace('v0.8','v0.9')
    html=replace(html,'<div id="flow"></div>','<div id="flow"></div>\n'+(root/'funds.html').read_text())
    html=replace(html,'<div id="watch"></div>','<div id="watch"></div><div id="verdict" aria-live="polite"></div>')
    html=replace(html,'<h2>开盘复核</h2>','<h2>自动复核时间表</h2>')
    html=html.replace('09:25','09:45').replace('核对公告、风险警示与跳空。异常即放弃。','开始核对跳空、日内均价与相对强度。公告须人工核查。').replace('14:30','14:50').replace('题材需至少两只非一字涨停、板块过半上涨且跑赢沪深300。只用于人工观察。','检查昨日涨停样本表现和新增涨停。只用于复核，不等于板块全体。').replace('看强度能否维持。只有一只高位股支撑时不追。','14:45 起复核昨日观察股，不抢跑当日收盘信号。')
    html=replace(html,'</style>',(root/'funds.css').read_text()+'\n</style>')
    js=js.replace('2026-12-25.8','2026-12-25.9').replace('v0.8','v0.9')
    js=replace(js,'function draw(data,err=',(root/'review.js').read_text()+'\nfunction draw(data,err=')
    js=replace(js,' latest=data;',' latest=data;reviewView(data);')
    js=replace(js,"put('why',a?.reason||'数据未核实，暂停选股。');","put('why',a?.assessment&&w?a.assessment.label+' · '+a.assessment.note:a?.reason||'数据未核实，暂停选股。');")
    js=replace(js,"el(watch,'h2','暂无新增观察股');","el(watch,'h2',a?.review?.code?'昨日观察股复核':'暂无新增观察股');")
    js=replace(js,"观察至 '+a.until+' 开盘。","复核日 '+a.until+'。")
    js=js.replace('次日若没有更多个股跟随或板块落后于沪深300，取消跟踪。','次日核对新增涨停与昨日样本，样本落后沪深300ETF时降级。')
    js=replace(js,"put('call',!m?", "put('call',a?.review?.code?a.review.name+' · '+a.review.label:!m?")
    return e,replace(html,'/*SCRIPT*/',js)
if __name__=='__main__':
    base,priv,out=map(Path,sys.argv[1:])
    if priv.resolve()==out.resolve():raise ValueError('choose a staging directory')
    e,h=compose(base)
    s=replace((priv/'server.py').read_text(),(base/'engine.py').read_text(),e)
    ast.parse(s)
    out.mkdir(exist_ok=True)
    (out/'server.py').write_text(s)
    (out/'index.html').write_text(h)
