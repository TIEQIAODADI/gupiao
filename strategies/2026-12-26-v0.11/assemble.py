"""2026-12-26 v0.11. Stage v0.9 service + v0.10 dashboard without private files in Git."""
from pathlib import Path
import argparse
import ast
import hashlib
import importlib.util

ROOT = Path(__file__).resolve().parent
V8 = ROOT.parent/'2026-12-25-v0.8'
V9 = ROOT.parent/'2026-12-25-v0.9'
V10 = ROOT.parent/'2026-12-26-v0.10'
ENGINE = '87e90e9134bac9371e65ac87b58cfc6986a0f9836eb215c0269aceaefaa406ea'


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    impl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(impl)
    return impl


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('unexpected source: '+old[:30])
    return s.replace(old,new)


def engine():
    prior = module(V9/'upgrade.py').compose(V8)[0]
    if hashlib.sha256(prior.encode()).hexdigest() != ENGINE:
        raise ValueError('unexpected base engine')
    code = (ROOT/'pulse.py').read_text(encoding='utf8')
    out = once(prior, "VERSION='2026-12-25.9'", "VERSION='2026-12-26.11'")
    out = once(out, 'class Desk:', code+'\nclass Desk:')
    out = once(out, 'self.pool=pool;self.paper=Paper();',
               'self.pulse=PulseDesk(pool);self.pool=pool;self.paper=Paper();')
    out = once(out, 'watch=pick,paper=self.paper.public(),version=VERSION,',
               "watch=pick,paper=self.paper.public(),version=VERSION,pulse=(analysis or {}).get('pulse'),")
    out = once(out, 'review=None,assessment=None,status=', 'review=None,assessment=None,pulse=None,status=')
    out = once(out, "        return {k:data[k] for k in ('ts',", """        if data['daily'].get('pulse') and not pulse_fresh(data['daily']['pulse'],now()):
            data=dict(data,daily=dict(data['daily'],pulse=None),analysis=dict(data['analysis'],pulse=None))
        return {k:data[k] for k in ('ts',""")
    out = once(out,"self.topic={day:themes(day,prev)}","self.topic={day:dict(themes(day,prev),_received=now())}")
    out = once(out,"        daily=dict(status=status,", """        if status=='pause' and pulse_session(at):
            self.pulse.reset()
        daily=dict(status=status,""")
    out = once(out,'        ctx=context(self.pool,qs)' ,"""        observed=now()
        ctx=context(self.pool,qs)""")
    out = once(out,'        def push(status,msg,pick=None,scan=None):',"""        try:
            if observed.date()==at.date() and pulse_session(observed)==pulse_session(at):
                received=feed.get('_received')
                recent_topics=topics if received and 0<=(observed-received).total_seconds()<=180 else []
                layer['pulse']=self.pulse.run(observed,qs,ctx,recent_topics,layer.get('live'),self.paper.public()['stop'])
        except Exception:
            self.pulse.reset()
            layer['pulse']=None
        live=layer.get('live') or {}
        if live.get('code'):
            live['note']+=' 盘中资金另行核对，原复核仅使用昨日资金和当日行情。'
        def push(status,msg,pick=None,scan=None):""")
    out = once(out, '            result=copy.deepcopy(layer)',"""            result=copy.deepcopy(layer)
            if status=='pause' or self.paper.public()['stop']:
                result['pulse']=None
                self.pulse.reset()""")
    ast.parse(out)
    return prior,out


def page(offline=False):
    html = module(V10/'build.py').render(offline)
    html = once(html,'20261226v10','20261226v11')
    html = once(html,'界面 v0.10　/　策略 v0.9','核心观察 v0.11　/　选股 v0.9')
    html = once(html,'<button data-tab="list">','<button data-tab="core">板块核心</button><button data-tab="list">')
    html = once(html,'<section id="list" hidden>',(ROOT/'panel.html').read_text(encoding='utf8')+'\n<section id="list" hidden>')
    html = once(html,'<div id="flow" class="panel"></div>',
                '<aside class="panel pulse-link" id="homeCore"></aside><div id="flow" class="panel"></div>')
    html = once(html,'<p id="steps"', '<div id="watchCore"></div><p id="steps"')
    html = once(html,'<article><h2>哪些信息还不能确认？</h2>', '<article><h2>板块核心怎么复核？</h2>')
    html = once(html,'缺少个股启动时间与其他成分股随后跟涨的记录。涨停榜只能提供观察线索。',
                '用连续行情核对先动幅度与随后跟涨的家数。未覆盖全组成分时不做题材推断。')
    html = once(html,'目前只有行业成交汇总，缺少题材内逐股成交排名、持续性和分歧日承接证据。',
                '分别看三段成交额排名、相对强度、均价和回撤。候选可能兼任龙头。')
    html = once(html,'日度大单估算无法验证盘中每个时段的买卖方向，也无法确认机构身份。',
                '查看三个五分钟增量和两次采样结果。大单分类无法确认机构身份。')
    html = once(html,'盘中判断使用价格和上一交易日的资金记录，未验证今日盘中净流入。',
                '原复核使用昨日资金记录。今日分钟资金按独立口径展示。')
    html = once(html,'</style>',(ROOT/'panel.css').read_text(encoding='utf8')+'\n</style>')
    js = (ROOT/'panel.js').read_text(encoding='utf8')
    if '</script' in js.lower():
        raise ValueError('invalid inline script')
    html = once(html,'function paint(d,error=', js+'\nfunction paint(d,error=')
    html = once(html,"d.version!=='2026-12-25.9'","!['2026-12-25.9','2026-12-26.11'].includes(d.version)")
    html = once(html,'subtitle();market(d);observation(d);','subtitle();market(d);observation(d);displayPulse(d);')
    html = once(html,"navigate(source.offline?'test':'home');","navigate(source.offline?'core':'home');")
    html = once(html,'setInterval(expire,5000);','setInterval(()=>{expire();expirePulse();},5000);')
    return html


def stage(target, private=None, offline=False):
    content = page(offline)
    if private and offline:
        raise ValueError('offline report cannot replace site assets')
    if private:
        prior,out = engine()
        old = private/'server.py'
        # Only the existing v0.9 engine is replaced. Never stage over a private source file.
        service = once(old.read_text(encoding='utf8'), prior, out)
        ast.parse(service)
        if private.resolve() == target.resolve():
            raise ValueError('use a fresh staging directory')
    target.mkdir(parents=True,exist_ok=False)
    (target/'index.html').write_text(content, encoding='utf8')
    if private:
        (target/'server.py').write_text(service, encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('target', type=Path)
    parser.add_argument('--private', type=Path, help='Local copy containing the existing v0.9 server.py')
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    stage(args.target,args.private,args.offline)
