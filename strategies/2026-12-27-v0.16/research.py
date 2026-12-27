"""2026-12-27 v0.16. Reproducible yearly cohorts, quarterly event exits."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from signals import Research, old, above_ma, MARKET, EXITS, RULES, EXPLORATORY
from data import check

PERIODS={'early':(2014,2021),'later':(2021,2026),'full':(2014,2026)}
REPORT=Path(__file__).resolve().parent/'report'


def choose(m,rule,y,cash,capital,positions,bp,exclude):
    i=m.june[y]
    weak=(rule in MARKET and not above_ma(m.idx,i,False))
    slots=3 if rule.endswith('_three') else 5
    avail=(2 if weak else slots)-len(positions)
    if avail<=0:return [],weak
    budget=min(cash/avail,capital/5)
    frame=m.frames[y]
    used={p['r'].sector for p in positions.values()}
    a=frame[~frame.sector.isin(used)&~frame.key.isin(positions)&(frame.key!=exclude)]
    if rule in ('rank','rank_guard'):
        a=a.sort_values('score',ascending=False,kind='stable')
    field='history' if rule.startswith('history_') else rule if rule in a.columns else 'value'
    return old.select(a,field,avail,budget,m.days[i],bp),weak


def replay(m,rule,period,initial=15000,bp=5,exclude='',mark_open=False):
    first,end=PERIODS[period]
    start,finish=m.june[first],m.june[end]
    days=m.days
    nav=np.zeros(len(days))
    held=np.zeros(len(nav))
    nav[start]=cash=initial
    trades,annual,positions=[],[],{}
    missed=blocked=0
    for y in range(first,end):
        i,j=m.june[y],m.june[y+1]
        orders,weak=choose(m,rule,y,cash,nav[i],positions,bp,exclude)
        fills=0
        for r,qty in orders:
            key=r.key
            bar=m.bar(key,i+1)
            if m.risky(key,days[i+1]) or not old.tradable(bar,True):
                missed+=1
                continue
            amt=bar['open']*qty*(1+bp/10000)
            cost=amt+old.cost(amt,days[i+1])
            if cost>min(cash,nav[i]/5)+1e-5:raise ValueError('budget')
            factors=m.series(key,'factor')
            if not factors[i+1]>0:raise ValueError('entry factor')
            cash-=cost
            due,release,reason,q=(m.early_exit(key,i,j) if rule in EXITS else (j,'','annual',None))
            positions[key]=dict(r=r,qty=qty,cost=cost,entry=i+1,year=y,buy=bar['open'],
                due=due,release=release,reason=reason,q=q,factors=factors,prices=m.series(key,'close'),
                units=qty/float(factors[i+1]),mark=qty*bar['open'])
            fills+=1
        for t in range(i+1,j+1):
            for key,p in list(positions.items()):
                factor=float(p['factors'][t])
                if t>=p['due']:
                    bar=m.bar(key,t)
                    if old.tradable(bar,False) and factor>0:
                        gross=bar['open']*factor*p['units']*(1-bp/10000)
                        proceeds=gross-old.cost(gross,days[t],True)
                        cash+=proceeds
                        r=p['r']
                        trades.append(dict(year=p['year'],code=key,sector=r.sector,score=r.score,
                            signal=days[p['entry']-1],entry=days[p['entry']],buy=p['buy'],qty=p['qty'],
                            release=p['release'],reason=p['reason'],due=days[p['due']],exit=days[t],
                            delay=t-p['due'],sell=bar['open'],net=proceeds-p['cost'],
                            trade_pct=100*(proceeds/p['cost']-1)))
                        del positions[key]
                        continue
                    blocked+=1
                px=float(p['prices'][t])
                if px>0 and factor>0:p['mark']=px*p['units']*factor
            held[t]=sum(p['mark'] for p in positions.values())
            nav[t]=cash+held[t]
        annual.append(dict(year=y,weak=weak,selected=len(orders),bought=fills,
                           return_pct=100*(nav[j]/nav[i]-1),index_pct=100*(m.idx[j]/m.idx[i]-1)))
    if positions and not mark_open:raise ValueError(('open position',period,rule,list(positions)))
    if not np.isclose(cash+sum(p['cost'] for p in positions.values())-initial,sum(t['net'] for t in trades)):raise ValueError('unreconciled')
    sl=slice(start,finish+1)
    curve=nav[sl]
    if mark_open:return curve,trades,sorted(positions)
    idx=m.idx[sl]
    exposure=held[sl]/curve
    # Descriptive benchmark only. Use previous close exposure, never the current day's return.
    matched=np.cumprod(1+exposure[:-1]*(idx[1:]/idx[:-1]-1))[-1]
    yrs=(pd.Timestamp(str(days[finish]))-pd.Timestamp(str(days[start]))).days/365.25
    def growth(mult):return 100*(mult**(1/yrs)-1)
    wins=[t['net'] for t in trades if t['net']>0]
    losses=[-t['net'] for t in trades if t['net']<0]
    stats=dict(period=period,model=rule,initial=initial,bp=bp,n=len(trades),wins=len(wins),
        win_pct=100*len(wins)/len(trades) if trades else None,
        payoff=np.mean(wins)/np.mean(losses) if wins and losses else None,
        return_pct=100*(cash/initial-1),cagr_pct=growth(cash/initial),dd_pct=100*old.drawdown(curve),
        exposure_pct=100*exposure.mean(),matched_cagr=growth(matched),
        index_cagr=growth(idx[-1]/idx[0]),index_dd=100*old.drawdown(idx),
        winning_years=sum(r['return_pct']>0 for r in annual),empty=sum(not r['bought'] for r in annual),
        missed=missed,blocked_days=blocked,early_exits=sum(t['reason']!='annual' for t in trades))
    return stats,trades,annual,curve


def compare_previous(out):
    previous=pd.read_csv(Path(old.__file__).parent/'report/results.csv')
    ref=previous[(previous.slots==5)&(previous.initial==15000)&(previous.bp==5)&previous.model.isin(['value','both'])]
    cols=['n','wins','return_pct','cagr_pct','dd_pct','exposure_pct']
    new=out[(out.month==6)&(out.initial==15000)&(out.bp==5)&out.model.isin(['value','both'])]
    for x in (new,ref):
        if len(x)!=6:raise ValueError('comparison coverage')
    def values(x):return x.sort_values(['period','model'])[cols].to_numpy()
    np.testing.assert_allclose(values(new),values(ref),atol=0.00001,rtol=0)


def run(root,out):
    check(root)
    m=Research(root)
    out.mkdir(exist_ok=True,parents=True)
    runs,trades,annual,sensitivity,counts=[],[],[],[],[]
    focus=('value','both','rank_guard','guard','rank','history')+EXPLORATORY
    for month in (6,5,7):
        m.prepare(month)
        if month==6:
            for y,a in m.frames.items():
                counts.append(dict(year=y,**{k:int(a[k].sum()) for k in
                    ['value','both','turn','continuous','improve','history','normal','trend','strict']}))
            at=slice(m.june[2014],m.june[2026]+1)
            curves=pd.DataFrame(index=m.days[at])
            curves['index']=m.idx[at]/m.idx[at][0]
        for rule in RULES+EXPLORATORY if month==6 else focus:
            for period in PERIODS:
                configs=[(15000,5)]
                if month==6 and rule in focus:configs.extend([(15000,10),(30000,5)])
                for initial,bp in configs:
                    stats,t,a,curve=replay(m,rule,period,initial,bp)
                    runs.append(dict(month=month,**stats))
                    if (month,initial,bp)!=(6,15000,5):continue
                    if period=='full' and rule in focus:curves[rule]=curve/initial
                    if rule in focus and period in ('later','full'):
                        trades.extend(dict(period=period,model=rule,**r) for r in t)
                        annual.extend(dict(period=period,model=rule,**r) for r in a)
                    if period=='later' and rule in focus and t:
                        totals=pd.DataFrame(t).groupby('code').net.sum().sort_values(ascending=False)
                        for k,net in totals.items():
                            r,_,_,_=replay(m,rule,period,exclude=k)
                            sensitivity.append(dict(model=rule,excluded=k,contribution=net,
                                top=k==totals.index[0],cagr_pct=r['cagr_pct'],dd_pct=r['dd_pct'],n=r['n']))
    # Each date and each capital level may buy different names because of lot sizing.
    compare_previous(pd.DataFrame(runs))
    curves.to_csv(out/'daily.csv',float_format='%.7f')
    for filename,records in [('results',runs),('trades',trades),('annual',annual),
                             ('exclusions',sensitivity),('counts',counts)]:
        pd.DataFrame(records).to_csv(out/(filename+'.csv'),index=False,float_format='%.5f')
    print(len(runs),'cases',len(sensitivity),'issuer removals, 6 prior scenarios match')

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
