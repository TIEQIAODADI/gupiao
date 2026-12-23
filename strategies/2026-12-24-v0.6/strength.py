"""2026-12-24 v0.6 | Sector breadth and risk-adjusted momentum research."""
from statistics import median,pstdev
from pools6 import GROUPS

def strength(X,i):
    sectors={}
    for sec,ks in GROUPS.items():
        stocks=[]
        for k in ks.split():
            a=X[k][i-20:i+1]
            if not all(a) or len(a)!=21:continue
            cs=[t['c'] for t in a]
            if min(cs)<=0:continue
            r=[b/p-1 for p,b in zip(cs,cs[1:])]
            if max(map(abs,r))>.105: continue
            stocks.append((cs[-1]/cs[0]-1,cs[-1]>sum(cs[1:])/20,
                           cs[-1]/cs[-6]-1,r[-1],pstdev(r),cs[-1],k,
                           median(t['c']*t['v']*100 for t in a[1:])))
        if len(stocks)>=4:sectors[sec]=stocks
    if len(sectors)<8:return
    ranks=[]
    for s,stocks in sectors.items():
        mid=median(x[0] for x in stocks)
        if mid<=0 or sum(x[1] for x in stocks)<len(stocks)*.6:continue
        for mom,above,week,day,sigma,c,k,turn in stocks:
            if above and mom>0 and week>0 and -.02<=day<=.03 and 3<=c<=29 and turn>=1e8 and sigma>0:
                ranks.append((-mid,-mom/sigma,k))
    return min(ranks)[-1] if ranks else None
