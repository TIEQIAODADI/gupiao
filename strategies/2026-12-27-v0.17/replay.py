"""2026-12-27 v0.17 • Calendar rotations with daily accounting."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from features import Panel,old,allocation,market,check,RULES,CORE,EXTRA,ROOT

SPANS={'full':(2014,2026),'later':(2021,2026),'common':(2020,2026)}
EXITS=('fundamental','trailing','valuation')


def plan(m,rule,i,nav,cash,pos,state,bp,excluded):
    slots={'bull':5,'mixed':3,'bear':2}[state] if rule in ('regime','blend') else 5
    if len(pos)>=slots:return []
    picks=m.picks(i)
    if rule in ('timing','blend'):picks=sorted(picks,key=lambda p:-p.score)
    used={p['sector'] for p in pos.values()}
    orders=[]
    for p in picks:
        if p.sector in used or p.code in pos or p.code==excluded:continue
        if rule in ('weekly','volume','retest') and not getattr(p,rule):continue
        budget=min(cash,nav*allocation(rule,p.vol))
        qty=old.lots(budget,p.close,m.days[i],bp)
        if not qty:continue
        orders.append((p,qty,budget))
        cash-=budget
        used.add(p.sector)
        if len(pos)+len(orders)==slots:break
    return orders


def deadline(m,rule,p,i,j):
    if rule=='vol_heat':rule='valuation'
    if rule not in EXITS+('blend','exits'):return j,'rotation'
    dates=m.exit_dates(p.code,i,j,p.median)
    reason=min(EXITS,key=dates.get) if rule in ('blend','exits') else rule
    return (dates[reason],reason) if dates[reason]<j else (j,'rotation')


def simulate(m,rule,span,months=12,month=6,initial=15000,bp=5,excluded=None,cutoff=None):
    start,end=span
    bounds=m.dates_for(start,month,end,months)
    dates=m.days
    a,b=bounds[0],bounds[-1]
    if cutoff is not None:
        if len(bounds)!=2 or not a+1<=cutoff<b:raise ValueError('partial single cohort only')
        b=cutoff
    nav=np.zeros(len(dates))
    equity=np.zeros(len(dates))
    cash=nav[a]=initial
    pos,logs,rot={},[],[]
    missed=blocked=0
    for i,j in zip(bounds,bounds[1:]):
        state=market(m.idx,i)
        orders=plan(m,rule,i,nav[i],cash,pos,state,bp,excluded)
        count=0
        for pick,qty,budget in orders:
            key=pick.code
            bar=m.bar(key,i+1)
            if m.risky(key,dates[i+1]) or not old.tradable(bar,True):
                missed+=1
                continue
            amount=qty*bar['open']*(1+bp/10000)
            cost=amount+old.cost(amount,dates[i+1])
            if cost>budget+1e-6 or cost>cash+1e-6:raise ValueError('budget exceeded')
            fac=m.series(key,'factor')
            if not fac[i+1]>0:raise ValueError('entry factor')
            cash-=cost
            # For a partial year the deadline is beyond the mark, never force a sale.
            due,why=deadline(m,rule,pick,i,j if cutoff is None else b+1)
            if due<i+2:raise ValueError('T+1')
            count+=1
            pos[key]=dict(sector=pick.sector,qty=qty,cost=cost,buy=bar['open'],entry=i+1,
                          due=due,why=why,units=qty/float(fac[i+1]),fac=fac,px=m.series(key,'close'),
                          mark=qty*bar['open'],score=pick.score,regime=state,vol=pick.vol)
        j=min(j,b)
        for t in range(i+1,j+1):
            for key,p in list(pos.items()):
                f=float(p['fac'][t])
                if t>=p['due']:
                    bar=m.bar(key,t)
                    if old.tradable(bar,False) and f>0:
                        amount=p['units']*bar['open']*f*(1-bp/10000)
                        net=amount-old.cost(amount,dates[t],True)
                        cash+=net
                        logs.append(dict(code=key,sector=p['sector'],state=p['regime'],score=p['score'],
                                vol=p['vol'],signal=dates[p['entry']-1],entry=dates[p['entry']],buy=p['buy'],
                                qty=p['qty'],reason=p['why'],due=dates[p['due']],exit=dates[t],
                                delay=t-p['due'],sell=bar['open'],net=net-p['cost'],pct=100*(net/p['cost']-1)))
                        del pos[key]
                        continue
                    blocked+=1
                px=float(p['px'][t])
                if f>0 and px>0:p['mark']=px*p['units']*f
            equity[t]=sum(p['mark'] for p in pos.values())
            nav[t]=cash+equity[t]
        rot.append(dict(signal=dates[i],end=dates[j],state=state,bought=count,
                    pct=100*(nav[j]/nav[i]-1),index_pct=100*(m.idx[j]/m.idx[i]-1)))
    if not np.isclose(cash+sum(p['cost'] for p in pos.values())-initial,sum(t['net'] for t in logs)):
        raise ValueError('cash reconciliation')
    x=nav[a:b+1]
    idx=m.idx[a:b+1]
    years=(pd.Timestamp(str(dates[b]))-pd.Timestamp(str(dates[a]))).days/365.25
    cagr=lambda v:100*((v[-1]/v[0])**(1/years)-1)
    wins=[t['net'] for t in logs if t['net']>0]
    losses=[-t['net'] for t in logs if t['net']<0]
    trough=int(np.argmax(1-x/np.maximum.accumulate(x)))
    peak=int(np.argmax(x[:trough+1]))
    stats=dict(model=rule,months=months,month=month,initial=initial,bp=bp,
        start=dates[a],end=dates[b],n=len(logs),wins=len(wins),
        win_pct=100*len(wins)/len(logs) if logs else None,
        payoff=np.mean(wins)/np.mean(losses) if wins and losses else None,
        return_pct=100*(x[-1]/initial-1),cagr=cagr(x),dd=100*old.drawdown(x),
        exposure=100*np.mean(equity[a:b+1]/x),index_cagr=cagr(idx),index_dd=100*old.drawdown(idx),
        peak=dates[a+peak],trough=dates[a+trough],skipped=missed,delayed_days=blocked,
        stuck='|'.join(sorted(pos)),open_pnl=sum(p['mark']-p['cost'] for p in pos.values()),
        empty=sum(not r['bought'] for r in rot))
    return stats,logs,rot,x


def verify(s):
    ref=pd.read_csv(ROOT.parent/'2026-12-27-v0.16/report/results.csv')
    ref=ref.query("model=='history' and initial==15000 and bp==5 and period!='early'")
    cols=['n','wins','return_pct','cagr','dd','exposure']
    now=s.query("model=='history' and initial==15000 and bp==5 and months==12 and period!='common'")
    prior=ref.rename(columns={'cagr_pct':'cagr','dd_pct':'dd','exposure_pct':'exposure'})
    def extract(x):return x.sort_values(['period','month'])[cols].to_numpy()
    if len(now)!=6:raise ValueError('comparison rows missing')
    np.testing.assert_allclose(extract(now),extract(prior),atol=.00001,rtol=0)


def run(root,folder):
    check(root)
    m=Panel(root)
    results,trades,annual,omit,rolling=[],[],[],[],[]
    for tag,span in SPANS.items():
        for rule in (CORE if tag=='common' else RULES+EXTRA):
            for months in ((3,6,12,24) if rule in CORE else (12,)):
                if tag=='later' and months==24:continue
                configs=[(6,15000,5)]
                if rule in CORE+EXTRA and months==12 and tag!='common':
                    configs.extend([(5,15000,5),(7,15000,5),(6,30000,5),(6,15000,10)])
                for month,initial,bp in configs:
                    r,t,a,_=simulate(m,rule,span,months,month,initial,bp)
                    results.append(dict(period=tag,**r))
                    if (month,initial,bp)!=(6,15000,5) or rule not in CORE or months!=12 or tag=='common':continue
                    trades.extend(dict(period=tag,model=rule,**x) for x in t)
                    annual.extend(dict(period=tag,model=rule,**x) for x in a)
                    if tag=='later' and t:
                        totals=pd.DataFrame(t).groupby('code').net.sum()
                        for code,total in totals.items():
                            alt=simulate(m,rule,span,excluded=code)[0]
                            omit.append(dict(model=rule,code=code,contribution=total,top=code==totals.idxmax(),
                                             cagr=alt['cagr'],dd=alt['dd'],n=alt['n']))
    for start in range(2014,2022):
        for rule in CORE:
            s=simulate(m,rule,(start,start+5))[0]
            rolling.append({k:s[k] for k in ('model','start','end','cagr','dd','exposure','n','stuck')})
    regimes=[]
    grouped=pd.DataFrame(annual)
    for (rule,state),group in grouped[grouped.period=='full'].groupby(['model','state']):
        regimes.append(dict(model=rule,state=state,years=len(group),mean_pct=group.pct.mean(),
                            index_mean=group.index_pct.mean(),worst_pct=group.pct.min(),
                            positive=int((group.pct>0).sum())))
    partial=[]
    cutoff=int(m.days.searchsorted('2026-09-30'))
    if m.days[cutoff]!='2026-09-30':raise ValueError('mark missing')
    for rule in CORE:
        r,t,a,_=simulate(m,rule,(2026,2027),cutoff=cutoff)
        partial.append(dict(model=rule,start=r['start'],through=r['end'],bought=a[0]['bought'],
            closed=len(t),marked=a[0]['bought']-len(t),return_pct=r['return_pct'],dd=r['dd'],
            index_pct=a[0]['index_pct'],exposure=r['exposure']))
    verify(pd.DataFrame(results))
    folder.mkdir(exist_ok=True,parents=True)
    for name,rows in [('results',results),('trades',trades),('annual',annual),
                      ('exclusions',omit),('rolling',rolling),('regimes',regimes),('partial',partial)]:
        pd.DataFrame(rows).to_csv(folder/(name+'.csv'),index=False,float_format='%.5f')
    print(len(results),'cases,',len(omit),'exclusions,',len(rolling),'windows; six controls matched')


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
