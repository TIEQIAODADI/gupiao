"""v0.17.1 / 2026-12-27 • Rebuild the last verifiable June cohort, offline."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from replay import Panel, check, market, old, plan, simulate

# Labels only, from stock_basic.parquet. Never used by the model.
NAMES = {'600690':'海尔智家', '600887':'伊利股份', '600662':'外服控股', '600795':'国电电力'}


def export(folder):
    check(folder)
    m = Panel(folder)
    i = m.first(2026, 6)
    end = int(m.days.searchsorted('2026-09-30'))
    if m.days[end] != '2026-09-30':
        raise ValueError('missing mark')
    s, _, cycles, _ = simulate(m, 'vol_heat', (2026, 2027), cutoff=end)
    with (ROOT/'report/partial.csv').open(encoding='utf8') as f:
        ref = next(x for x in csv.DictReader(f) if x['model']=='vol_heat')
    if (s['n'] or s['skipped'] or cycles[0]['bought']!=int(ref['bought'])
            or ref['through']!=s['end'] or ref['start']!=s['start']
            or any(abs(s[k]-float(ref[k]))>0.000005 for k in ('return_pct','dd','exposure'))):
        raise ValueError('cohort differs from published replay')
    orders = plan(m, 'vol_heat', i, 15000, 15000, {}, market(m.idx,i), 5, None)
    frame = old.screen(m.frame(2026))
    rows = []
    for p, qty, _ in orders:
        key = p.code
        code = key[:6]
        r = frame[frame.key==key].iloc[0]
        multiple = float(m.series(key, 'total_mv')[end])*10000/m.annual_profit(key)[end]
        if not (0 < multiple < 1.5*p.median and r['pub_date'] < m.days[i]):
            raise ValueError('unverified multiple or disclosure')
        rows.append(dict(code=code, name=NAMES[code], sector=p.sector, lots=qty//100,
                         rank=int(r.rank_rev), roe=round(100*r.quality,2), vol=round(100*p.vol,2),
                         signal_pe=round(r.multiple,2), mark_pe=round(multiple,2),
                         heat=round(1.5*p.median,2)))
    if set(s['stuck'].split('|'))!={p.code for p,_,_ in orders} or len(rows)!=len(NAMES):
        raise ValueError('cohort is no longer supported')
    return dict(version='0.17.1', model='vol_heat', signal=s['start'], entry=m.days[i+1],
                through=s['end'], capital=15000, samples=rows)


if __name__=='__main__':
    print(json.dumps(export(Path(sys.argv[1])), ensure_ascii=False, indent=2, allow_nan=False))
