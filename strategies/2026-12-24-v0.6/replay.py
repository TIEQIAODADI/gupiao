"""2026-12-24 v0.6 | TradingDesk /api/detail daily candles (Tencent, adjusted).
Small-universe proxy. No historic turnover, ST tags or order book. No data download here.
Usage: python replay.py /path/to/private_json
"""
import json,sys
from pathlib import Path
from statistics import mean,median
from datetime import date
from pools6 import GROUPS
from daily import size_plan,charges

def data(root):
    def read(k):
        a=json.loads((Path(root)/(k+'.json')).read_text())
        if a['code']!=k:raise ValueError(k)
        out={}
        for b in a['daily']:
            d='2026-'+b['d']
            if d in out or date.fromisoformat(d).weekday()>=5:raise ValueError((k,d))
            if not (0<b['l']<=min(b['c'],b['o'])<=max(b['c'],b['o'])<=b['h'] and b['v']>0):raise ValueError((k,b))
            out[d]=b
        return out
    cal=sorted(read('510300'))
    if len(cal)!=120 or cal[0]!='2026-07-01' or cal[-1]!='2026-12-23':raise ValueError('check snapshot dates')
    X={}
    for codes in GROUPS.values():
        for k in codes.split():
            h=read(k)
            X[k]=[h.get(d) for d in cal]
    return cal,X

def signals(X,n,fresh=True):
    hist={s:[] for s in GROUPS}
    watch=None
    out={}
    for i in range(20,n):
        group={}
        for sec,ks in GROUPS.items():
            rows=[]
            for k in ks.split():
                bars=X[k][i-20:i+1]
                if None in bars:continue
                t=bars[-1];c=t['c']
                amt=c*t['v']*100
                avg=mean(b['c']*b['v']*100 for b in bars[:-1])
                ret=100*(c/bars[-2]['c']-1)
                loc=(c-t['l'])/(t['h']-t['l']) if t['h']>t['l'] else 0
                rows.append((k,ret,amt/avg,loc,c,amt,avg,max(b['h'] for b in bars[:-1]),c/bars[-6]['c']))
            if len(rows)>=4:group[sec]=rows
        market=mean(row[1] for rows in group.values() for row in rows)
        eligible=[]
        for sec,rows in group.items():
            r=mean(v[1] for v in rows)
            up=mean(v[1]>0 for v in rows)
            vr=median(v[2] for v in rows)
            excess=r-market
            hot=r>=2 and excess>=1.5 and up>=.7 and vr>=1.25
            past=hist[sec]
            first=len(past)==5 and not any(v[1] for v in past) and sum(v[0] for v in past)<5
            hist[sec]=past[-4:]+[(r,hot)]
            if watch and watch[0]==sec and up>=.5 and excess>0:
                for k,_,_,_,c,*_ in rows:
                    if k==watch[1] and watch[2]*100<=round(c*100)*100<=watch[2]*105:
                        out[i]=k
            if not hot or fresh and not first:continue
            for k,ch,ratio,loc,c,amt,avg,h20,r5 in rows:
                if ch>=3 and ch>r and ratio>=1.3 and loc>=.65 and 3<=c<=50 and amt>=1e8 and avg>=3e7 and r5<=1.25:
                    score=35*min(1,ch/10)+25*min(1,ratio/3)+20*loc+10*(c>h20)+10*min(1,amt/1e9)
                    eligible.append(((-excess,-vr,sec,-score,-amt,k),(sec,k,round(c*100))))
        watch=min(eligible)[1] if eligible else None
    return out

def replay(days,X,signals,lo,hi,bp=5):
    slip=bp/10000
    cash=peak=15000
    dd=0
    trades=[]
    orders=0
    p=None
    for i in range(lo,hi):
        if p:
            k,j,qty,cost,stop,target,hit=p
            t=X[k][i]
            if not t:raise ValueError('missing bar on hold')
            o,h,l,c=(t[z] for z in 'ohlc')
            lower=round(X[k][i-1]['c']*.9+1e-8,2)
            exit_price=o if hit or o<=stop or o>=target else stop if l<=stop else target if h>target else c if i-j>=4 else None
            if exit_price is not None and exit_price<=lower:
                if i-j>=4:raise ValueError('overdue')
                p=(*p[:-1],True)
            elif exit_price is not None:
                gross=qty*exit_price
                net=gross-charges(gross,True,slip)
                cash+=net
                trades.append(dict(code=k,signal=days[j-1],entry=days[j],exit=days[i],days=i-j+1,qty=qty,net=round(net-cost,2)))
                p=None
        elif cash>14250 and i-1 in signals and i+4<hi:
            k=signals[i-1]
            t=X[k][i]
            y=X[k][i-1]['c']
            a=size_plan(y,cash,cash,slip)
            if a:
                orders+=1
                if t and t['h']>t['l'] and t['o']>y*.901 and t['l']<a['limit']:
                    buy=min(t['o'],a['limit'])
                    qty=a['shares']
                    cost=buy*qty+charges(buy*qty,False,slip)
                    cash-=cost
                    stop=(round(buy*100)*96//100)/100
                    target=((round(buy*100)*104+99)//100)/100
                    p=k,i,qty,cost,stop,target,t['l']<=stop
        mark=p[2]*X[p[0]][i]['c'] if p else 0
        equity=cash+mark-(charges(mark,True,slip) if mark else 0)
        peak=max(peak,equity)
        dd=max(dd,1-equity/peak)
    assert not p and abs(sum(t['net'] for t in trades)-(cash-15000))<.01
    return dict(start=days[lo],end=days[hi-1],bp=bp,orders=orders,n=len(trades),wins=sum(t['net']>0 for t in trades),net=round(cash-15000,2),dd_pct=round(dd*100,3),trades=trades)

if __name__=='__main__':
    days,X=data(sys.argv[1])
    print('observed',sum(sum(x is not None for x in v) for v in X.values()),'out of',len(days)*len(X))
    for fresh in (True,False):
        ss=signals(X,len(days),fresh)
        print('fresh',fresh,'confirmations',len(ss))
        for lo,hi in ((25,120),(25,72),(72,120)):
            for bp in (5,10):
                print(replay(days,X,ss,lo,hi,bp))
