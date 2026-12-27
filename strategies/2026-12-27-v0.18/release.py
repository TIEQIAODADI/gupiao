"""2026-12-27 v0.18. Stage both original service files from a private v0.17.2 backup."""
from pathlib import Path
import argparse
import hashlib

HERE = Path(__file__).resolve().parent
PINS = {
    'server.py': '8579fe23070ebc32f6d6e5065e9e4c294a9ab4442591d95a58c5f447016d1375',
    'index.html': 'afd3295e3296373fdaaff15981bd19ca2a431a8aa614b3552bc00f3251589c41'
}
VERSION = '2026-12-27.18'


def read(name):
    return (HERE/name).read_text(encoding='utf8')


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('missing or ambiguous anchor: '+old[:48])
    return source.replace(old, new, 1)


def service(s):
    s = once(s, "VERSION='2026-12-27.14'", f"VERSION='{VERSION}'")
    s = once(s, 'class PulseDesk:', read('evidence.py')+'\n\nclass PulseDesk:')
    s = once(s, "obj['live']=review_watch(", "obj['live']=timed_review(")
    s = once(s, 'result, state = pulse_check(raw,key,at,obs[key],',
             'result, state = paired_flow(raw,key,at,obs[key],')
    s = once(s, '        self.previous = pending', """        relevant = set(targets) | {'510300'} | {r['anchor'] for r in self.tracked.values()}
        payload['oldest_quote'] = min(obs[k].ts for k in relevant if k in obs).isoformat()
        self.previous = pending""")
    # The same filter runs before serializing either API view. No changes to the ledger.
    s = once(s, "        lens=data['daily'].get('lens')",
             "        data=evidence_view(data,now())\n        lens=data['daily'].get('lens')")
    s = once(s, "        minute=fresh and len(rows)==1 and rows[0].get('state')=='sustained'",
             """        minute=(fresh and len(rows)==1 and rows[0].get('state')=='sustained'
                and rows[0].get('rounds')==2 and rows[0].get('quote_time')==live.get('price_time')
                and bool(live.get('price_time')) and bool(live.get('benchmark_time')))""")
    # A broad positive note must not override an unresolved review or a failed guard.
    s = once(s, "        data=dict(version=VERSION,ts=at.", """        if stage=='盘中' and daily['quality'] and daily['quality']['reasons']:
            daily['reason']=' · '.join(daily['quality']['reasons'])
        data=dict(version=VERSION,ts=at.""")
    compile(s, 'app/server.py', 'exec')
    return s


def page(s):
    s = once(s, '20261227v172', '20261227v18')
    s = once(s, "const version='2026-12-27.14'", f"const version='{VERSION}'")
    s = once(s, 'v0.14 · 2026-12-27', '信号台 v0.18 · 日线规则 v0.14 · 2026-12-27')
    s = once(s, '</style>', """
.evidence{border-top:1px solid #e0e9e9;padding:12px 0;overflow-wrap:anywhere}
.evidence small{display:block;margin-top:4px}
.segments{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:8px}
.segments div{background:#eff5f5;border-radius:8px;padding:5px 8px 8px}
.segments b{font-variant-numeric:tabular-nums}
</style>""")
    s = once(s, 'function render(data,', read('panel.js')+'\nfunction render(data,')
    s = once(s, "const note=problem||p.stop||rev.note||d.reason;",
             "const note=problem||p.stop||(stop?d.reason:reviewNote(q,rev,d));")
    s = once(s, "(q&&q.reasons.length?'<small>'+esc(q.reasons.join(' · '))+'</small>':'')",
             """(d.evidence_until&&!stop?'<small>本轮有效至 '+esc(d.evidence_until.slice(11,19))+'（上海时间）</small>':'')""")
    s = once(s, ".map(g=>row(g.name,g.kind,'龙头 '+ident(g.leader)+'　中军 '+ident(g.anchor)))",
             ".map(roleEvidence)")
    s = once(s, '.map(f=>row(ident(f),f.label,f.note))', '.map(moneyEvidence)')
    s = once(s, "timer=setTimeout(()=>fail('快照过期，等待新数据。'),Math.min(ttl-age,midnight-now));",
             """const left=Math.min(ttl-age,midnight-now,evidenceEnd(d)-now);
      if(left<=0)return fail('本轮核验到期，等待新行情。');
      timer=setTimeout(()=>fail('本轮核验到期，等待新行情。'),left);""")
    s = once(s, "const r=rows.find(x=>x.model===focus);",
             "const r=rows.find(x=>x.model===focus);\n stressSummary(r);")
    s = once(s, 'function show(){', read('stress.js')+'\nfunction show(){')
    s = once(s, 'let focus=\'vol_heat\';', """const sensitivity=document.createElement('div');
sensitivity.id='sensitivity';sensitivity.className='note';
$('message').after(sensitivity);
let focus='vol_heat';""")
    s = once(s, "const f=v.finance?.items?.[s.code], pe=f?.mark?.pe;",
             """const raw=v.finance?.items?.[s.code];
    const f=raw?.code===s.code&&raw?.name===s.name?raw:null;
    const proof=markCheck(f,s,data.ts.slice(0,10));
    const pe=proof?.pe;""")
    s = once(s, "f?finDetails(f)+finPrice(f):",
             """f?finDetails(f)+(proof?finPrice(f)+'<small>'+esc(proof.age===0?'当日收盘记录':
        '历史收盘记录 · 距快照 '+proof.age+' 个自然日')+'</small>':'<small>收盘日期或数据未核实</small>'):""")
    s = once(s, "const bar=ratio===null?'':(", """const bar=ratio===null?'':(
      (proof.age>0?flag('历史对照，不能判断当前是否过热',true):
       flag(ratio>=100?'已达历史估值阈值，需复核':'低于历史估值阈值',ratio>=100))+""")
    return s


def stage(backup, target):
    if target.exists() or HERE.parents[1] in (target.resolve(), *target.resolve().parents):
        raise ValueError('use a new, private directory outside the repository')
    results = {}
    for name, transform in (('server.py', service), ('index.html', page)):
        raw = (backup/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != PINS[name]:
            raise ValueError('baseline changed: '+name)
        results[name] = transform(raw.decode())
    target.mkdir(mode=0o700)
    for name, text in results.items():
        (target/name).write_text(text, encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('backup', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    stage(args.backup, args.target)
