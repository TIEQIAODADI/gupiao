"""v0.18, 2026-12-27. Reconcile archived v0.14 trades and v0.17 scenario sensitivity."""
from pathlib import Path
from decimal import Decimal as D
import argparse
import csv


def read(path):
    with path.open(encoding='utf8') as src:
        return list(csv.DictReader(src))


def audit(short, long):
    sim = read(short/'trades.csv')
    stats = read(short/'report.csv')
    for period in ('holdout','extension'):
        def choose(r):
            return r['period']==period and r['rule']=='no_chase' and r['guard']=='True'
        rows = [r for r in sim if choose(r)]
        net = [D(r['net']) for r in rows]
        basic, stress = [next(r for r in stats if choose(r) and r['bp']==bp) for bp in ('5','10')]
        if (sum(net)!=D(basic['net']) or len(rows)!=int(basic['n'])
                or sum(x>0 for x in net)!=int(basic['wins'])
                or sum(net)-max(net)!=D(basic['ex_best'])
                or any(not (r['signal']<r['entry']<r['exit'] and 2<=int(r['held'])<=5) for r in rows)):
            raise ValueError('trade reconciliation failed: '+period)
        print(period, 'closed', len(net), 'net', sum(net), 'best', max(net),
              'excluding best',sum(net)-max(net),'10bp (reported only)',stress['ex_best'])
    rows=[r for r in read(long/'report/results.csv') if r['model']=='vol_heat'
          and r['period']=='full' and r['months']=='12']
    if len(rows)!=5 or len({(r['month'],r['initial'],r['bp']) for r in rows})!=5:
        raise ValueError('unexpected long scenario set')
    dd=[D(r['dd']) for r in rows]
    print('full vol_heat 12m',len(dd),'above 20%',sum(v>20 for v in dd),'worst',max(dd))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('long',type=Path,help='v0.17 report directory parent from #11')
    p.add_argument('--short',type=Path,default=Path(__file__).resolve().parent.parent/'2026-12-27-v0.14')
    args=p.parse_args()
    audit(args.short,args.long)
