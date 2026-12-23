"""2026-12-24 v0.3 | Stock Analysis / S&P Global | Python 3.10+
Run: python desk.py bars.csv --capital AMOUNT --budget PER_NAME
Research only. See README.md for methodology."""
import csv
import json, argparse, math, re
from datetime import date

from collections import defaultdict, namedtuple
from pathlib import Path
from statistics import mean

Bar = namedtuple('Bar', 'o h l c adj v')
MODES = ['combined', 'quality']

def load(path):
    data = defaultdict(list)
    dates = defaultdict(list)
    with open(path,encoding='utf-8-sig') as f:
        rows=csv.reader(f)
        if next(rows,[])!='code date open high low close adj volume'.split():
            raise ValueError('Unexpected CSV columns')
        for code,day,*raw in rows:
            bar=Bar(*map(float,raw))
            if not (re.fullmatch(r'60[0-9]{4}',code) and date.fromisoformat(day).weekday()<5
                    and all(math.isfinite(v) and v>0 for v in bar)
                    and bar.l<=min(bar.o,bar.c)<=max(bar.o,bar.c)<=bar.h):
                raise ValueError((code,day))
            dates[code].append(day)
            data[code].append(bar)
    days=next(iter(dates.values()),[])
    if len(data)!=10 or len(days)<50 or days!=sorted(set(days)) or any(d!=days for d in dates.values()):
        raise ValueError('Need ten aligned, unique, chronological series, at least 50 sessions')
    return days,data

def fee(gross, sell=False):
    return max(5, gross*.00025) + gross*(.00001+.0005*sell)

def action(a,b):
    return abs((b.adj/b.c)/(a.adj/a.c)-1)>.002

def signal(history, mode, broad):
    if len(history)<6:
        return
    t = history[-1]
    c = [b.adj for b in history]
    if mode=='quality' and reason(history):
        return
    if c[-2]==min(c[-6:-1]) and c[-1]>c[-2] and t.c>t.o:
        return c[-2]/max(c[-6:-1]), 'rebound'
    if broad and len(c)>=10:
        ma = mean(c[-5:])
        if c[-2]<=mean(c[-6:-1]) and c[-1]>ma>mean(c[-10:]):
            return 1+mean(c[-10:])/ma, 'trend'

def factor(x,j,i):
    return (x[i].adj/x[i].c)/(x[j].adj/x[j].c) if action(x[j],x[i]) else 1.0

def reason(history):
    t=history[-1]
    if t.adj>=1.05*history[-2].adj:
        return '当日涨幅 ≥ 5%'
    if t.h<=t.l or t.c-t.l < .6*(t.h-t.l)-1e-9:
        return '收盘位置偏低或无振幅'
    return ''

def run(days, data, start, end, mode, capital, budget, slip=.0005):
    cash = peak = capital
    dd = blocked = 0
    pos, trades, curve = {}, [], []
    for i in range(start,end):
        orders = []
        available = cash
        if i>=6 and i+2<end:
            broad = sum(x[i-1].adj>mean(b.adj for b in x[i-5:i]) for x in data.values())>=6
            for k,x in data.items():
                s = signal(x[:i], mode, broad)
                n = int(budget/(100*x[i-1].c))*100
                if s and n and k not in pos:
                    orders.append((s[0],k,s[1],n))
        for k,(j,n,cost,label,due) in list(pos.items()):
            x = data[k]
            if i==j+1 and x[j].c<=.97*x[j].o:
                due = i
                pos[k] = j,n,cost,label,due
            if i<due:
                continue
            if x[i].o<=round(x[i-1].c/factor(x,i-1,i)*.9+1e-8,2):
                blocked += 1
                if i-j>=4:
                    raise ValueError('Cannot exit within five days')
                continue
            gross = n*x[i].o*factor(x,j,i)*(1-slip)
            net = gross-fee(gross,True)
            cash += net
            trades.append((label,k,days[j-1],days[j],days[i],i-j+1,n,x[j].o,x[i].o,action(x[j],x[i]),net-cost))
            del pos[k]
        for _,k,label,n in sorted(orders):
            if len(pos)>=2:
                break
            x = data[k]
            if action(x[i-1],x[i]) or x[i].o>=round(x[i-1].c*1.1+1e-8,2):
                blocked += 1
                continue
            gross = n*x[i].o*(1+slip)
            cost = gross+fee(gross)
            if cost<=available:
                available -= cost
                cash -= cost
                pos[k] = i,n,cost,label,i+2
        value = cash+sum(p[1]*data[k][i].c*factor(data[k],p[0],i) for k,p in pos.items())
        peak = max(peak,value)
        dd = max(dd,1-value/peak)
        curve.append((days[i],cash,len(pos),value))
    if pos or abs(cash-capital-sum(t[-1] for t in trades))>.00001:
        raise ValueError('Open position or cash mismatch')
    return trades,curve,dd,blocked


def report(days,data,capital,budget):
    if not 0<budget<=capital/2 or not math.isfinite(capital):
        raise ValueError('Budget must be positive and at most half of capital')
    result=[]
    mid=len(days)//2
    for start,end in [(0,len(days)),(0,mid),(mid,len(days))]:
        for mode in MODES:
            for bp in [5,0,10]:
                trades,curve,dd,blocked=run(days,data,start,end,mode,capital,budget,bp/10000)
                result.append(dict(mode=mode,bp=bp,trades=trades,curve=curve,
                                   dd=dd,blocked=blocked,pnl=curve[-1][-1]-capital))
    count=sum(x[-1].adj>mean(b.adj for b in x[-5:]) for x in data.values())
    pool=[]
    for code,x in data.items():
        base=signal(x,'combined',count>=6)
        n=int(budget/(100*x[-1].c))*100
        why='未触发形态' if not base else reason(x) or ('不足一手' if not n else '')
        pool.append(dict(code=code,why=why,rank=base[0] if base else 99,
                         name=base[1] if base else '',lots=n,
                         change=x[-1].adj/x[-2].adj-1,prices=[b.c for b in x[-15:]]))
    pool.sort(key=lambda p:(bool(p['why']),p['rank'],p['code']))
    return dict(capital=capital,count=count,pool=pool,result=result)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv')
    parser.add_argument('--capital',type=float,required=True)
    parser.add_argument('--budget',type=float,required=True)
    args=parser.parse_args()
    payload=report(*load(args.csv),args.capital,args.budget)
    Path('review.html').write_text(HTML.replace('__DATA__',json.dumps(payload,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c')),encoding='utf8')

HTML = Path(__file__).with_name('dashboard.tpl').read_text(encoding='utf8')
if __name__=='__main__':
    main()
