"""2026-12-26 · v0.12. Stage a checked v0.9/v0.11 private service and the matching page."""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent/'2026-12-26-v0.11'
spec = importlib.util.spec_from_file_location('v11',BASE/'assemble.py')
v11 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v11)
once = v11.once
ENGINE = '7f4ee6c139852ae27edb740f20ad0304a24d0a4f2b11c64996252301633cefdf'


def read(name):
    return (ROOT/name).read_text(encoding='utf8')


def between(source,start,end,replacement):
    if source.count(start)!=1 or source.count(end)!=1:
        raise ValueError('unexpected source boundary')
    a,b=source.index(start),source.index(end)
    if b<=a:
        raise ValueError('unexpected source order')
    return source[:a]+replacement+source[b:]


def engine():
    v9,prior = v11.engine()
    if hashlib.sha256(prior.encode()).hexdigest()!=ENGINE:
        raise ValueError('unexpected v0.11 engine')
    out = once(prior,"VERSION='2026-12-26.11'","VERSION='2026-12-26.12'")
    out = '# 2026-12-26 · v0.12 · simulation safeguards, SSE calendar and prior data feeds.\n'+out
    out = between(out,'def opened(d):','def nextday(s):','')
    out = between(out,'class Paper:', 'START=now()',read('risk.py')+'\n')
    out = once(out,"    if flow['net']>0 and flow['net5']>0:\n        return {'label':'重点复核','note':'当日和近五日主力估算均为净流入。次日仍须通过开盘复核。'}",
               """    if signal_days(flow):
        return {'label':'重点复核','note':'当日与此前四日合计均为净流入，五日至少三日为正。次日仍需复核。'}
    if flow['net']>0 and flow['net5']>0:
        return {'label':'继续观察','note':'五日合计含当日，前四日净额或流入天数不足。'}""")
    out = once(out,"seed['flow']['net']<=0 or seed['flow']['net5']<=0:", "not signal_days(seed['flow']):")
    out = once(out,'class Desk:\n    def __init__(self,pool):',
               'class Desk:\n    def __init__(self,pool,state_path=None):')
    out = once(out,'self.mu=threading.Lock()',"""self.mu=threading.Lock()
        self.store=PaperStore(self,state_path)""")
    out = once(out,"        if status=='pause' and pulse_session(at):","""        if stage=='收盘':
            self.store.save(self)
        halt=self.store.fault or self.paper.stop_reason()
        if halt:
            status,reason,pick,analysis='pause',halt,None,None
        if status=='pause' and pulse_session(at):""")
    out = once(out,'watch=pick,paper=self.paper.public(),version=VERSION,',
               "watch=pick,paper=self.store.public(self,at.date().isoformat()),version=VERSION,")
    out = once(out,"        if at.year>2027:", """        if self.store.fault:
            self.publish(at,'pause',self.store.fault,stage='待核对');return 300
        if at.year>2027:""")
    out = once(out,'        if nextday(prev)!=day or not nextday(day):',
               '        if nextday(prev)!=day:')
    out = once(out,'        self.paper.advance(day,prev,qs)',"""        previous=self.paper.day
        self.paper.advance(day,prev,qs)
        if self.paper.day!=previous:
            self.complete=self.seed=None
        if not sessions(nextday(day)):
            push('pause','五日计划超出交易日历，已核对现有持仓，暂停新增。');return 300""")
    out = once(out,"        if self.history.get('date')!=day:",
               """        if self.store.fault:return 300
        if self.history.get('date')!=day:""")
    # The old condition used a future minute when the quote and poll crossed a minute boundary.
    out = once(out,"return -1<=minutes<=3", "return 0<=minutes<=3")
    out = once(out, "day,prev,tm,halt):", "day,prev,tm,halt,cutoff=None):")
    out = once(out, "if len(t)!=14 or t[:8]!=fmt(day):return False",
               "if len(t)!=14 or not t.isdigit() or t[:8]!=fmt(day) or (cutoff and t>cutoff):return False")
    out = once(out,"at.strftime('%H:%M'),desk.paper.public()['stop'])",
               "at.strftime('%H:%M'),desk.paper.public()['stop'],at.strftime('%Y%m%d%H%M%S'))")
    out = once(out,"ctx,qs,topics,at,closed)\n        except Exception:layer=",
               "ctx,qs,topics,observed,closed)\n        except Exception:layer=")
    ast.parse(out)
    return (v9,prior),out


def stage(target,private=None,offline=False):
    html=page(offline)
    if private:
        if offline or private.resolve()==target.resolve():
            raise ValueError('separate staging directory and online mode required')
        service=(private/'server.py').read_text(encoding='utf8')
        versions,new=engine()
        found=[source for source in versions if service.count(source)==1]
        if len(found)!=1:
            raise ValueError('expected exactly one supported engine')
        service=once(service,found[0],new)
        # Bind a private path only for the actual staged service, never during pure module tests.
        service=once(service,'def __init__(self,pool,state_path=None):',
            """def __init__(self,pool,state_path=None):
        if state_path is None:
            state_path=os.getenv('TRADINGDESK_PAPER_FILE') or StatePath.home()/'.local/state/tradingdesk/paper-v12.sqlite3'""")
        ast.parse(service)
    target.mkdir(parents=True,exist_ok=False)
    (target/'index.html').write_text(html,encoding='utf8')
    if private:
        (target/'server.py').write_text(service,encoding='utf8')


def calendar():
    import datetime as dt
    # The staged Python engine and the UI use a single verified holiday table.
    rules = v11.module(ROOT/'risk.py')
    d = dt.date.fromisoformat(rules.FIRST_SESSION)
    dates = []
    while d.isoformat() <= rules.LAST_SESSION:
        if rules.opened(d):
            dates.append(d.isoformat())
        d += dt.timedelta(days=1)
    return dates


def page(offline=False):
    html=v11.page(offline)
    js=once(read('controls.js'),'/*CALENDAR*/',json.dumps(calendar()))
    if '</script' in js.lower():
        raise ValueError('inline script')
    html=once(html,'五日波段 UI v0.10 · v0.9 snapshot','五日波段 UI v0.12 · SSE calendar / v0.12 snapshot')
    html=once(html,'盘中观察　/　v0.11','盘中观察　/　v0.12')
    html=once(html,'v0.9 资金判断及盘中复核没有单独的分钟级回测','v0.12 的资金复核与模拟改动尚未独立回测')
    html=once(html,'20261226v11','20261226v12')
    html=once(html,'核心观察 v0.11　/　选股 v0.9','模拟风控 v0.12　/　选股 v0.9')
    html=once(html,'</style>',read('controls.css')+'\n</style>')
    html=once(html,'<section id="risk" hidden>','<section id="risk" hidden>\n'+read('controls.html'))
    html=once(html,'<section id="home" hidden>', '<aside id="riskNotice" hidden role="status"></aside><section id="home" hidden>')
    html=once(html,'本次运行的模拟账本','模拟账本')
    html=once(html,'<p class="note">v0.9 服务重启会清空账本、累计风控和交接记录。开盘模拟仍会受当日收盘价影响，仅用于排查流程。</p>',
              '<p class="note" id="ledgerNote"></p>')
    html=once(html,'<div class="days"><b>第 1 日</b><span>第 2 至 4 日</span><b>第 5 日</b></div>','')
    html=once(html,'连续三笔模拟亏损、收盘回撤达到 5% 或持仓数据异常。','连续三笔亏损、收盘回撤达到 5%、卖出受阻或账本异常时暂停新增。')
    html=once(html,'开盘模拟引用了当天收盘价','开盘模拟的时点修正')
    html=once(html,'应将检查限定在当时可得的信息。','v0.12 仅用信号日价格做范围检查，入场核对昨收、开盘价与证券标识。开盘价仍为模拟参考。')
    html=once(html,'引擎对 ST 股票统一按 5% 近似跌停，需按市场、日期和证券状态核对。重启后，模拟风控和昨日交接会丢失。',
              'v0.12 根据日期、板块和风险标识估算跌停价。受阻后暂停新增，保留未平仓记录并继续核对。模拟账本和收盘交接可在同一存档下恢复。')
    html=once(html,'一天净流入也可能被标为重点','日度资金需要跨日支持')
    html=once(html,'请同时看净流入天数和前四日合计。','v0.12 重点复核须当日和此前四日合计均为正，且五日至少三日净流入。该口径只调整观察标签。')
    html=once(html,'function paint(d,error=',js+'\nfunction paint(d,error=')
    html=once(html,"['2026-12-25.9','2026-12-26.11']","['2026-12-25.9','2026-12-26.11','2026-12-26.12']")
    html=once(html,"data?.version!=='2026-12-26.11'","!['2026-12-26.11','2026-12-26.12'].includes(data?.version)")
    html=once(html,"  if(![p.n,p.holding,p.wins].every(count)", """  if(d.version==='2026-12-26.12') {
    validateBook(p,today);
    if(p.unavailable) {
      if(a.status!=='pause'||a.watch||a.review||d.analysis) throw Error();
      return d;
    }
  }
  if(![p.n,p.holding,p.wins].every(count)""")
    html=once(html,"if(a.status!=='pause'||a.watch||a.review||d.analysis) throw Error();",
              "if(a.status!=='pause'||a.watch||a.review||a.pulse||d.analysis) throw Error();")
    html=once(html,"&&!(f.net>0&&f.net5>0)) {",
              "&&!(f.net>0&&f.net5>0&&(d.version!=='2026-12-26.12'||f.net5>f.net&&f.positive>=3))) {")
    html=once(html,"  put('since',p?'启动于 '","  if(p?.unavailable) return;\n  put('since',p?'启动于 '")
    html=once(html,"subtitle();market(d);observation(d);displayPulse(d);",
              "subtitle();market(d);observation(d);displayPulse(d);ledgerView(d);")
    html=once(html,"navigate(source.offline?'core':'home');","navigate(source.offline?'risk':'home');")
    return html


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('target',type=Path)
    args.add_argument('--private',type=Path,help='Existing v0.9 or v0.11 service copy')
    args.add_argument('--offline',action='store_true')
    options=args.parse_args()
    stage(options.target,options.private,options.offline)
