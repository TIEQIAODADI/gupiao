"""2026-12-23 v0.1 | Stock Analysis / S&P Global | Python 3.9+ | archived 2026-12-24"""
print_header = "2026-12-23 v0.1 | Stock Analysis / S&P Global | simulation only | archived 2026-12-24"
import csv, sys, statistics as st
from collections import defaultdict, namedtuple
from datetime import date
Bar = namedtuple('Bar','o h l c adj v')
bars=defaultdict(dict)
with open(sys.argv[1],encoding='utf8') as f:
    for code,d,*r in list(csv.reader(f))[1:]:
        b=Bar(*map(float,r))
        assert d not in bars[code] and b.v>0 and 0<b.l<=min(b.o,b.c)<=max(b.o,b.c)<=b.h
        bars[code][d]=b
days=sorted(next(iter(bars.values())))
assert len(bars)==10 and len(days)==50 and all(sorted(x)==days for x in bars.values())
assert all(date.fromisoformat(d).weekday()<5 for d in days)
B={k:[data[d] for d in days] for k,data in bars.items()}
def fee(value,sell=False):
    return max(5,value*.00025)+value*(.00001+.0005*sell)

def run(start,end,slip=.0005,verbose=False):
    cash=peak=1000000
    dd=blocked=0
    pos={}
    gains=[]
    for i in range(start,end):
        # Schedule orders using information available at previous close.
        orders=[]
        if i>=6 and i+2<end:
            for k,x in B.items():
                prev=x[i-6:i-1]
                t=x[i-1]
                ratio=t.v/st.mean(b.v for b in prev)
                if k not in pos and t.c>max(b.h for b in prev) and ratio>=1.2:
                    orders.append((-ratio,k,int(180000/t.c/100)*100))
        for k,(j,n,cost) in list(pos.items()):
            x=B[k]
            if i==j: continue
            if abs((x[i].adj/x[i].c)/(x[i-1].adj/x[i-1].c)-1)>.002:
                raise ValueError(("Check corporate action",k,days[i]))
            if i-j<2 and x[i-1].c>x[j].o*.97: continue
            if i-j>=5: raise ValueError("Exceeded five trading days")
            if x[i].o<=round(x[i-1].c*.9+1e-8,2):
                blocked+=1
                continue
            gross=n*x[i].o*(1-slip)
            net=gross-fee(gross,True)
            cash+=net
            gains.append(net-cost)
            if verbose: print(k,days[j-1],days[j],days[i],n,x[j].o,x[i].o,round(net-cost,2))
            del pos[k]
        for _,k,n in sorted(orders):
            x=B[k]
            if x[i].o>=round(x[i-1].c*1.1+1e-8,2):
                blocked+=1
                continue
            gross=n*x[i].o*(1+slip)
            cost=gross+fee(gross)
            if n and len(pos)<5 and cash>=cost:
                cash-=cost
                pos[k]=(i,n,cost)
        equity=cash+sum(n*B[k][i].c for k,(j,n,cost) in pos.items())
        peak=max(peak,equity)
        dd=min(dd,equity/peak-1)
    assert not pos and abs(cash-1e6-sum(gains))<.001
    w=[g for g in gains if g>0]
    l=[-g for g in gains if g<0]
    print(days[start],days[end-1],slip,len(gains),len(w),len(l),cash-1e6,dd,st.mean(w)/st.mean(l) if w and l else None,blocked)
print(print_header)
for start,end in [(0,25),(25,50)]:
    for s in [.0005,0,.001]:
        run(start,end,s,s==.0005)
