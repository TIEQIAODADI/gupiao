"""v0.14 • 2026-12-27 • Assemble the same tested engine for the two existing HTTP files."""
import argparse
import ast
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'2026-12-27-v0.13'
spec=importlib.util.spec_from_file_location('release13',BASE/'release.py')
old=importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
once=old.once
PIN='30103e560dbf3ffcc4c3136929db458997c3ca8ed95141b33a90f9b26afcf67e'
VERSION='2026-12-27.14'


def read(file):
    return (ROOT/file).read_text(encoding='utf8')


def engine():
    earlier,base=old.engine()
    if hashlib.sha256(base.encode()).hexdigest()!=PIN:
        raise ValueError('unexpected v0.13 engine')
    s=once(base,old.VERSION,VERSION)
    s=once(s,'def safe(q):',read('policy.py')+'\n\ndef safe(q):')
    s=once(s,"not q['code'].startswith('68')","mainboard(q['code'])")
    s=once(s,'if (end.eligible() and early[k]', 'if (mainboard(k) and end.eligible() and early[k]')
    s=once(s,'if not end.eligible() or end.change <= 0','if not mainboard(k) or not end.eligible() or end.change <= 0')
    s=once(s,'op < ref*.97-1e-8 or op > cap+1e-8','not gap_allowed(ref,op)')
    s=once(s,"    gap=q['op']/q['prev']-1\n    if gap<-.03000001 or gap>.01000001:",
             "    if not gap_allowed(q['prev'],q['op']):")
    s=once(s,'−3% 至 +1%', '−3% 至 0%')
    s=once(s,"if closed and stamp[8:12]<'1500':continue",
             """if closed:
                    close_at=dt.datetime.strptime(stamp,'%Y%m%d%H%M%S').replace(tzinfo=SH)
                    if stamp[8:12]<'1500' or close_at>at:continue""")
    s=once(s,'        daily=dict(status=status,',"""        if pick and not mainboard(pick['code']):
            status,reason,pick,analysis='pause','历史观察超出主板范围，暂停展示。',None,None
        daily=dict(status=status,""")
    s=once(s,'        data=dict(version=VERSION,ts=at.',"""        daily['quality']=review_quality(daily,self.seed,at)
        data=dict(version=VERSION,ts=at.""")
    s=once(s,"if age>720 or age< -30", """if (age>720 or (data['stage']=='盘中' and
                (age>PULSE_TTL or pulse_session(now())!=pulse_session(dt.datetime.strptime(
                    data['ts'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=SH))))) or age< -30""")
    s=once(s,"review=None,assessment=None,pulse=None,lens=None,status='pause'",
             "review=None,assessment=None,pulse=None,lens=None,quality=None,status='pause'")
    for key in ('pulse','lens'):
        s=once(s,"daily=dict(data['daily'],"+key+"=None)",
                 "daily=dict(data['daily'],quality=None,"+key+"=None)")
    # 2026-12-27 v0.14.1. The quote batch may finish several seconds after
    # collection starts. Keep the conservative snapshot age, validate at publication.
    original=s
    s=once(s,"review_quality(daily,self.seed,at)",
             "review_quality(daily,self.seed,now() if stage=='盘中' else at)")
    ast.parse(s)
    return (*earlier,old.bind(base),base,old.bind(original),original),s


def page():
    rows=[x for x in csv.DictReader(read('report.csv').splitlines())
          if x['rule'] in ('prior','main','no_chase','auction') and x['period']!='dev']
    html=once(read('desk.html'),'__STUDY__',json.dumps(rows,ensure_ascii=False).replace('<','\\u003c'))
    logs=[dict(net=x['net'],exit=x['exit']) for x in csv.DictReader(read('trades.csv').splitlines())
          if x['period']=='extension' and x['rule']=='no_chase' and x['guard']=='True']
    html=once(html,'__LOGS__',json.dumps(logs).replace('<','\\u003c'))
    return once(html,'__VERSION__',VERSION)


def stage(target,private=None):
    if private:
        if target.resolve()==private.resolve() or ROOT.parents[1] in (target.resolve(),*target.resolve().parents):
            raise ValueError('stage private code outside the repository and backup')
        source=(private/'server.py').read_text(encoding='utf8')
        versions,new=engine()
        found=[v for v in versions if source.count(v)==1]
        if len(found)!=1:raise ValueError('ambiguous or unsupported source')
        service=once(source,found[0],old.bind(new))
        ast.parse(service)
    html=page()
    target.mkdir(mode=0o700,parents=True,exist_ok=False)
    if private:(target/'server.py').write_text(service,encoding='utf8')
    (target/'index.html').write_text(html,encoding='utf8')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('target',type=Path)
    p.add_argument('--private',type=Path)
    args=p.parse_args()
    stage(args.target,args.private)
