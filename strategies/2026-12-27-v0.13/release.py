"""2026-12-27 · v0.13 · Stage from a checked v0.9, v0.11 or v0.12 service copy."""
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'2026-12-26-v0.12'
spec=importlib.util.spec_from_file_location('release12',BASE/'release.py')
v12=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v12)
once=v12.once
ENGINE='93a3f3b6cdf02c091864cd32e649e0130675a991b80401b45df69a9102a82382'
VERSION='2026-12-27.13'


def read(name):
    return (ROOT/name).read_text(encoding='utf8')


def bind(code):
    return once(code,'def __init__(self,pool,state_path=None):',
        """def __init__(self,pool,state_path=None):
        if state_path is None:
            state_path=os.getenv('TRADINGDESK_PAPER_FILE') or StatePath.home()/'.local/state/tradingdesk/paper-v12.sqlite3'""")


def engine():
    earlier,base=v12.engine()
    if hashlib.sha256(base.encode()).hexdigest()!=ENGINE:
        raise ValueError('unexpected v0.12 engine')
    s=once(base,"VERSION='2026-12-26.12'","VERSION='"+VERSION+"'")
    s=once(s,'class PulseDesk:',read('lens.py')+'\nclass PulseDesk:')
    s=once(s,'        self.history = deque(maxlen=16)','        self.tracked = {}\n        self.history = deque(maxlen=16)')
    s=once(s,'        self.history.clear()','        self.tracked.clear()\n        self.history.clear()')
    s=once(s,'        # At most 2 topics and 3 industries, both roles plus yesterday\'s observation.',
           '        follow_leaders(self.tracked,groups,targets,obs,at)  # Up to five additional former leaders.')
    s=once(s,'        self.previous = pending',
           '        evaluate_leaders(self.tracked,payload,cuts,obs)\n        self.previous = pending')
    # Track ladder buckets only when the site actually reported a positive streak.
    s=once(s,"int(item.get('up_limit_keep_times') or 1),k", "int(item.get('up_limit_keep_times') or 0),k")
    s=once(s,'height=max(x[2] for x in stocks),',
           """ladder=[sum(x[2]==1 for x in stocks),sum(x[2]==2 for x in stocks),sum(x[2]>=3 for x in stocks)],
               height=max(x[2] for x in stocks),""")
    # Ledger schema is backward compatible with v0.12. The optional rolling window is checksummed with it.
    s=once(s,"need(doc['version']==VERSION and", "need(doc['version']=='2026-12-26.12' and")
    s=once(s,'doc = dict(version=VERSION,universe=self.signature,paper=vars(desk.paper),',
           "doc = dict(version='2026-12-26.12',closes13=desk.closes,universe=self.signature,paper=vars(desk.paper),")
    s=once(s,'    need(not day or opened(dt.date.fromisoformat(day)))',"""    need(not day or opened(dt.date.fromisoformat(day)))
    window=doc.get('closes13',[])
    need(isinstance(window,list) and len(window)<=5)
    prior_day=''
    for row in window:
        need(prior_day<row['day']<=day and opened(dt.date.fromisoformat(row['day'])))
        need(not prior_day or nextday(prior_day)==row['day'])
        need(0<=row['breadth']<=1 and (row['rate'] is None or 0<=row['rate']<=1))
        need(row['premium'] is None or math.isfinite(row['premium']))
        need(isinstance(row['themes'],list) and len(row['themes'])<=2)
        for g in row['themes']:
            need(isinstance(g['name'],str) and isinstance(g['members'],list) and g['free']>=2)
            need(all(isinstance(k,str) and k.isdigit() and len(k)==6 for k in g['members']))
        prior_day=row['day']""")
    s=once(s,"                    desk.paper.__dict__.update(doc['paper'])",
           "                    desk.closes=doc.get('closes13',[])\n                    desk.paper.__dict__.update(doc['paper'])")
    s=once(s,'        self.store=PaperStore(self,state_path)','        self.closes=[]\n        self.store=PaperStore(self,state_path)')
    s=once(s,'        daily=dict(status=status,',"""        if status=='pause' and analysis:
            analysis=dict(analysis,lens=None,pulse=None)
        daily=dict(status=status,""")
    s=once(s,"version=VERSION,pulse=(analysis or {}).get('pulse'),",
           "version=VERSION,lens=(analysis or {}).get('lens'),pulse=(analysis or {}).get('pulse'),")
    s=once(s,"assessment=None,pulse=None,status='pause'", "assessment=None,pulse=None,lens=None,status='pause'")
    s=once(s,"        return {k:data[k] for k in ('ts',", """        lens=data['daily'].get('lens')
        if lens and not lens['closed'] and not pulse_fresh(dict(lens,mode='live'),now()):
            data=dict(data,daily=dict(data['daily'],lens=None),analysis=dict(data['analysis'],lens=None))
        return {k:data[k] for k in ('ts',""")
    s=once(s,"        if not closed:\n            live=layer.get('live') or {}", """        def enrich():
            try:layer['lens']=market_lens(self,dates,qs,ctx,feed,observed,closed)
            except Exception:layer['lens']=None
        if not closed:
            enrich()
            live=layer.get('live') or {}""")
    s=once(s,"        if not sessions(nextday(day)):", "        enrich()\n        if not sessions(nextday(day)):")
    s=once(s,"        push('wait','正在比对", """        if (layer.get('lens') or {}).get('phase')=='退潮':
            layer['lens']['gated']=True
            self.complete=(day,('empty',COOL_REASON,None,dict(pool=0,checked=0,model='low')))
            push(*self.complete[1]);return 300
        push('wait','正在比对""")
    ast.parse(s)
    return (*earlier,bind(base),base),s


def stage(target,private=None,offline=False):
    html=page(offline)
    if private:
        if offline or target.resolve()==private.resolve():raise ValueError('use a separate private staging directory')
        old=(private/'server.py').read_text(encoding='utf8')
        versions,new=engine()
        found=[v for v in versions if old.count(v)==1]
        if len(found)!=1:raise ValueError('unrecognized or ambiguous engine')
        service=once(old,found[0],bind(new))
        ast.parse(service)
    target.mkdir(parents=True,exist_ok=False)
    (target/'index.html').write_text(html,encoding='utf8')
    if private:(target/'server.py').write_text(service,encoding='utf8')


def page(offline=False):
    html=v12.page(offline)
    for old,new in [
        ('20261226v12','20261227v13'),
        ('2026-12-26 · 五日波段 UI v0.12','2026-12-27 · 五日波段 UI v0.13'),
        ('盘中观察　/　v0.12','盘中观察　/　v0.13'),
        ('模拟风控 v0.12　/　选股 v0.9','情绪与主线 v0.13　/　日线 v0.9'),
        ('2026.12.26　·　仅供研究','2026.12.27　·　仅供研究'),
        ('v0.12 的资金复核与模拟改动尚未独立回测，无法比较 09:45 和 14:50 的优劣。',
         '新版情绪与预警规则没有独立回测。时点对照仅复用历史日线信号，不能推断新版整体收益。'),
        ('<button data-tab="core">','<button data-tab="monitor">情绪主线</button><button data-tab="core">'),
        ('<section id="risk" hidden>',read('monitor.html')+'\n<section id="risk" hidden>'),
        ('<aside class="panel pulse-link" id="homeCore">','<aside id="jump13" hidden></aside><aside class="panel pulse-link" id="homeCore">'),
        ('<div id="pulseFlags"','<div id="coreGuard"></div><div id="pulseFlags"'),
        ('</style>',read('monitor.css')+'\n</style>'),
        ("['2026-12-25.9','2026-12-26.11','2026-12-26.12']", "['2026-12-25.9','2026-12-26.11','2026-12-26.12','2026-12-27.13']"),
        ("['2026-12-26.11','2026-12-26.12']", "['2026-12-26.11','2026-12-26.12','2026-12-27.13']"),
        ("if(d.version==='2026-12-26.12')", "if(['2026-12-26.12','2026-12-27.13'].includes(d.version))"),
        ("d.version!=='2026-12-26.12'||", "!['2026-12-26.12','2026-12-27.13'].includes(d.version)||"),
        ("const modern=d?.version==='2026-12-26.12';","const modern=['2026-12-26.12','2026-12-27.13'].includes(d?.version);"),
        ('p.flows.length>11', "p.flows.length>(data.version==='2026-12-27.13'?16:11)"),
        ('displayPulse(d);ledgerView(d);','displayPulse(d);ledgerView(d);showMonitor(d);'),
        ("navigate(source.offline?'risk':'home');","navigate(source.offline?'monitor':'home');"),
        ('expire();expirePulse();','expire();expirePulse();showMonitor(latest);'),
    ]:
        html=once(html,old,new)
    data=json.dumps(json.loads(read('timing.json')),allow_nan=False,separators=(',',':'))
    js=once(read('monitor.js'),'/*TIMING13*/',data)
    if '</script' in js.lower():raise ValueError('invalid embedded input')
    return once(html,'function paint(d,error=',js+'\nfunction paint(d,error=')


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('target',type=Path)
    args.add_argument('--private',type=Path)
    args.add_argument('--offline',action='store_true')
    opt=args.parse_args()
    stage(opt.target,opt.private,opt.offline)
