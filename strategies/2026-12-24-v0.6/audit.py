"""2026-12-24 v0.6. Proxy replay through the deployed forward ledger. No external requests."""
from daily import advance_forward,init_forward,metrics
from replay import data,signals
from strength import strength
import sys

def run(days,X,ss,lo,hi):
    start=days[lo-2]
    prev=dict(day=start,daily6=init_forward(start))
    confirmed=0
    logs=[]
    for i in range(lo-1,hi):
        day=days[i];old=prev['daily6']
        k=ss.get(i)
        c=None
        if k and i+5<hi:
            price=X[k][i]['c']
            c=dict(code=k,confirm_close=price,limit=(round(price*100)*99//100)/100)
            confirmed+=1
        from datetime import date,timedelta
        until=date.fromisoformat(day)+timedelta(days=1)
        while until.weekday()>=5:until+=timedelta(days=1)
        a=dict(day=day,previous=prev['day'],until=until.isoformat(),confirmed=c)
        q={}
        p=old['position'] or old['signal']
        if p:
            code=p['code']
            bar=X[code][i];y=X[code][i-1]
            if bar and y:
                # Date marker only: OHLC is a completed day, not a time-stamped intraday feed.
                q[code]=dict(name=code,time=day.replace('-','')+'150000',open=bar['o'],high=bar['h'],
                             low=bar['l'],price=bar['c'],prev=y['c'],volume=bar['v'])
        b=advance_forward(prev,a,q,True)
        if b['blocked']:raise RuntimeError('quote gap during hold')
        logs.extend(reversed([x for x in b['events'] if x not in old['events']]))
        a['daily6']=b
        prev=a
    assert not b['position']
    m=metrics(b)
    return dict(start=days[lo],end=days[hi-1],confirmed=confirmed,**{k:m[k] for k in ('closed','wins','net','stress','dd','minus_best','eligible')}),logs

if __name__=='__main__':
    days,X=data(sys.argv[1])
    for label,ss in [('行业确认代理',signals(X,len(days))),('行业动量',dict((i,strength(X,i)) for i in range(24,len(days))))]:
        for lo,hi in [(25,120),(25,72),(72,120)]:
            result,logs=run(days,X,ss,lo,hi)
            print(label,result)
            if lo==25 and hi==120:print(*logs,sep='\n')
