"""2026-12-27 v0.15 • Annual fundamental study. No orders or live ranking."""
import sys
import zipfile
from pathlib import Path
from functools import lru_cache
import pandas as pd
import numpy as np
from data import check

YEARS=range(2014,2027)
PREFIX=('000','001','002','003','600','601','603','605')
MODEL=('quality','growth','value','both')


def ranges(z,path):
    return pd.read_csv(z.open('cn_data/'+path+'.txt'),sep='\t',header=None,
                       names=['key','start','end'])


def active(df,day):
    return df.loc[(df.start<=day)&(df.end>=day)]


class Market:
    def __init__(self,root):
        self.z=zipfile.ZipFile(root/'cn_data.zip')
        self.days=np.array(self.z.read('cn_data/calendars/day.txt').decode().splitlines())
        self.june={y:int(np.flatnonzero(np.char.startswith(self.days,f'{y}-06-'))[0]) for y in YEARS}
        self.st=ranges(self.z,'instruments/st')
        self.all=ranges(self.z,'instruments/all')
        names=pd.read_csv(self.z.open('cn_data/industry/names.csv'))
        self.industries=pd.concat([ranges(self.z,'industry/'+k).assign(sector=s)
                                    for k,s in names.itertuples(index=False,name=None)])
        self.f=pd.read_parquet(root/'fundamentals.parquet')
        if self.f.duplicated(['stock_code','stat_date']).any():raise ValueError('ambiguous report')
        self.f=self.f.set_index('stock_code')
        self.f=self.f[self.f.pub_date>self.f.stat_date]

    @lru_cache(None)
    def series(self,key,field):
        path=f'cn_data/features/{key}/{field}.day.bin'
        a=np.full(len(self.days),np.nan,dtype='float32')
        if path in self.z.NameToInfo:
            raw=np.frombuffer(self.z.read(path),dtype='<f4')
            start=int(raw[0])
            a[start:start+len(raw)-1]=raw[1:]
        return a

    def frame(self,y):
        i=self.june[y]
        day=self.days[i]
        pool=active(self.industries,day)
        pool=pool[pool.key.isin(active(self.all,day).key)&~pool.key.isin(active(self.st,day).key)]
        pool=pool[~pool.sector.isin(['银行','非银金融'])]
        pool=pool[~pool.key.duplicated(keep=False)].copy()
        pool.index=pool.key.str[:6].rename("code")
        seen=self.f[self.f.pub_date<day]
        def report(yr,end,fields):
            return seen.loc[seen.stat_date==str(yr)+end,fields+['pub_date']]
        annual=['revenue','roe','net_profit','deducted_net_profit','ocf_ps']
        a=pool.join(report(y-1,'-12-31',annual))
        a=a.join(report(y-2,'-12-31',annual).add_suffix('_old'))
        for yr,suffix in [(y,'_q'),(y-1,'_q_old')]:
            a=a.join(report(yr,'-03-31',['deducted_net_profit']).add_suffix(suffix))
        a['mv']=[float(self.series(k,'total_mv')[i])*10000 for k in a.key]
        a['px']=[round(float(self.series(k,'close')[i]),2) for k in a.key]
        a=a[(a.px>0)&(a.mv>0)&(a.revenue>0)]
        a['multiple']=a.mv/a.net_profit.where(a.net_profit>0)
        return a

    def bar(self,key,i):
        return {f:round(float(self.series(key,f)[i]),2) for f in
                ('open','down_limit','up_limit')}

    @lru_cache(None)
    def risky(self,k,day):
        return k in set(active(self.st,day).key)


def screen(a):
    a=a.copy()
    g=a.groupby('sector')
    a['rank_rev']=g.revenue.rank(ascending=False,method='min')
    a['median']=g.multiple.transform('median')
    a['size']=g.key.transform('count')
    a['quality']=a[['roe','roe_old']].min(axis=1,skipna=False)
    a['growth']=((a.deducted_net_profit_old>0)&(a.deducted_net_profit>=1.1*a.deducted_net_profit_old)
                 &(a.revenue_old>0)&(a.revenue>a.revenue_old)&(a.deducted_net_profit_q_old>0)
                 &(a.deducted_net_profit_q>a.deducted_net_profit_q_old))
    a['value']=(a.multiple>0)&(a.multiple<=30)&(a.multiple<a['median'])
    a['both']=a.growth&a.value
    ok=(a['size']>=10)&(a.rank_rev<=3)&(a.quality>=.12)&(a.ocf_ps>0)&(a.net_profit>0)&(a.net_profit_old>0)
    ok &= a.key.str.startswith(PREFIX)
    return a[ok].sort_values(['quality','rank_rev','key'],ascending=[False,True,True])


def cost(v,day,sell=False):
    transfer=.00002 if day<'2022-04-29' else .00001
    stamp=(.001 if day<'2023-08-28' else .0005) if sell else 0
    return max(5,v*.00025)+v*(stamp+transfer)


def lots(budget,px,day,bp):
    # Size the order at the signal close with headroom to the ordinary upper limit.
    block=round(px*110+1e-7)*(1+bp/1e4)
    n=int(budget/block)
    while n and block*n+cost(block*n,day)>budget:n-=1
    return 100*n


def tradable(bar,buy):
    p=bar['open']
    if not 0<bar['down_limit']<=p<=bar['up_limit']:return False
    return bar['down_limit']<p<bar['up_limit'] if buy else p>bar['down_limit']


def select(a,model,n,budget,day,bp):
    choices=[]
    used=set()
    for r in a.itertuples():
        if model!='quality' and not getattr(r,model):continue
        if r.sector in used:continue
        qty=lots(budget,r.px,day,bp)
        if qty==0:continue
        choices.append((r,qty))
        used.add(r.sector)
        if len(choices)==n:break
    return choices


def benchmark(root,days):
    with zipfile.ZipFile(root/'cn_data_b.zip') as z:
        dates=z.read('cn_data/calendars/day.txt').decode().splitlines()
        raw=np.frombuffer(z.read('cn_data/features/sh000300/close.day.bin'),'<f4')
    early=pd.Series(raw[1:].astype(float),index=dates[int(raw[0]):])
    late=pd.read_parquet(root/'index_daily.parquet').query("index_code=='000300'").set_index('date').close.sort_index()
    late.index=late.index.strftime('%Y-%m-%d')
    scale=late.iloc[0]/early.loc[late.index[0]]
    overlap=(late/(early*scale)).dropna()
    if len(overlap)<1000 or abs(overlap-1).max()>.00001:raise ValueError('index mismatch')
    return late.combine_first(early*scale).reindex(days).to_numpy()


def drawdown(nav):
    return 1-min(nav/np.maximum.accumulate(nav))


def attribute(m,p,t,exit_open,earnings):
    # Post-trade diagnostic only. Never fed back into ranking or trading.
    r=p['r']
    key=r.key
    i=p['start']
    y=p['year']
    def shares(s):
        mv=float(m.series(key,'total_mv')[s])
        px=float(p['prices'][s])
        return mv*10000/px if px>0 else np.nan
    nxt=earnings.get((key[:6],y))
    eps_change=pe_change=hit=None
    if (nxt and nxt[0]<m.days[t] and nxt[1]>0 and np.isfinite(shares(t-1))
            and shares(t-1)>0 and p['factors'][t-1]==p['factors'][t]
            and p['factors'][i]==p['factors'][i+1]):
        eps_in=r.net_profit/shares(i)
        eps_out=nxt[1]/shares(t-1)
        eps_change=100*(eps_out/eps_in-1)
        pe_change=100*((exit_open/eps_out)/(p['buy']/eps_in)-1)
        hit=int(eps_change>0 and pe_change>0)
    return dict(year=y,code=key,industry=r.sector,signal=m.days[i],annual_pub=r.pub_date,
        q1_pub=r.pub_date_q,entry=m.days[i+1],exit=m.days[t],delay=t-p['due'],
        buy=p['buy'],sell=exit_open,lots=p['qty']//100,pe=r.multiple,peer_median=r.median,
        roe_floor=r.quality,eps_pct=eps_change,pe_pct=pe_change,double_hit=hit)


def simulate(m,frames,earnings,idx,tag,first,end,model,n,weight,initial,bp):
    start=m.june[first]
    finish=m.june[end]
    nav=np.zeros(len(m.days))
    held=np.zeros(len(nav))
    nav[start]=initial
    cash=initial
    trades=[]
    periods=[]
    rejected=0
    delayed=0
    positions={}
    for y in range(first,end):
        i=m.june[y]
        j=m.june[y+1]
        signal=m.days[i]
        capital=nav[i]
        # Positions still locked at signal close reserve their slot and sector.
        avail=n-len(positions)
        locked={p['sector'] for p in positions.values()}
        a=frames[y]
        budget=min(cash/avail,capital*weight/n) if avail else 0
        ids=select(a[~a.sector.isin(locked)&~a.key.isin(positions)],model,avail,budget,signal,bp) if avail else []
        executed=0
        for r,qty in ids:
            key=r.key
            bar=m.bar(key,i+1)
            if m.risky(key,m.days[i+1]) or not tradable(bar,True):
                rejected+=1
                continue
            amount=qty*bar['open']*(1+bp/10000)
            paid=amount+cost(amount,m.days[i+1])
            if paid>budget+1e-5:raise ValueError('over budget')
            cash-=paid
            factor=m.series(key,'factor')
            if not factor[i+1]>0:raise ValueError('missing entry factor')
            positions[key]=dict(sector=r.sector,r=r,qty=qty,paid=paid,buy=bar['open'],
                start=i,due=j,year=y,mark=qty*bar['open'],units=qty/float(factor[i+1]),
                factors=factor,prices=m.series(key,'close'))
            executed+=1
        for t in range(i+1,j+1):
            for key,p in list(positions.items()):
                factor=float(p['factors'][t])
                if t>=p['due']:
                    sell=m.bar(key,t)
                    if tradable(sell,False) and factor>0:
                        gross=p['units']*sell['open']*factor*(1-bp/10000)
                        proceeds=gross-cost(gross,m.days[t],True)
                        cash+=proceeds
                        log=attribute(m,p,t,sell['open'],earnings)
                        log.update(net=proceeds-p['paid'],trade_pct=100*(proceeds/p['paid']-1))
                        trades.append(log)
                        del positions[key]
                        continue
                    delayed+=1
                price=float(p['prices'][t])
                if price>0 and factor>0:p['mark']=price*p['units']*factor
            held[t]=sum(p['mark'] for p in positions.values())
            nav[t]=cash+held[t]
        periods.append(dict(year=y,placed=len(ids),filled=executed,
            return_pct=100*(nav[j]/capital-1),index_pct=100*(idx[j]/idx[i]-1)))
    if positions:raise ValueError('unliquidated position at end, no fabricated sale')
    curve=nav[start:finish+1]
    ref=idx[start:finish+1]
    if not np.isfinite(ref).all():raise ValueError('missing benchmark')
    horizon=(pd.Timestamp(str(m.days[finish]))-pd.Timestamp(str(m.days[start]))).days/365.25
    wins=[t['net'] for t in trades if t['net']>0]
    losses=[-t['net'] for t in trades if t['net']<0]
    hits=[t['double_hit'] for t in trades if t['double_hit'] is not None]
    if not np.isclose(sum(t['net'] for t in trades),cash-initial):raise ValueError('nav mismatch')
    stats=dict(period=tag,model=model,slots=n,cap_pct=round(100*weight),initial=initial,bp=bp,
        n=len(trades),wins=len(wins),win_pct=100*len(wins)/len(trades) if trades else None,
        payoff=np.mean(wins)/np.mean(losses) if wins and losses else None,
        return_pct=100*(cash/initial-1),cagr_pct=100*((cash/initial)**(1/horizon)-1),
        dd_pct=100*drawdown(curve),exposure_pct=100*np.mean(held[start:finish+1]/curve),
        excess_years=sum(r['return_pct']>r['index_pct'] for r in periods),
        empty_years=sum(not r['filled'] for r in periods),rejected=rejected,delayed=delayed,
        benchmark_pct=100*(ref[-1]/ref[0]-1),benchmark_cagr=100*((ref[-1]/ref[0])**(1/horizon)-1),
        benchmark_dd=100*drawdown(ref),double_hits=sum(hits),measurable=len(hits),
        worst_year=min(r['return_pct'] for r in periods),best_year=max(r['return_pct'] for r in periods))
    stats['best_net']=max((r['net'] for r in trades),default=0)
    return stats,trades,periods,curve


def run(root,out):
    check(root)
    out.mkdir(exist_ok=True,parents=True)
    m=Market(root)
    idx=benchmark(root,m.days)
    frames={y:screen(m.frame(y)) for y in range(2014,2026)}
    annual=m.f[m.f.stat_date.str.endswith('-12-31')]
    earnings={(r.Index,int(r.stat_date[:4])):(r.pub_date,r.net_profit) for r in annual.itertuples()}
    summary=[]
    logs=[]
    yearly=[]
    research={}
    opportunities=[]
    for y,screened in frames.items():
        i,j=m.june[y],m.june[y+1]
        for r in screened.itertuples():
            b=m.bar(r.key,i+1)
            e=m.bar(r.key,j)
            record=dict(year=y,code=r.key,growth=r.growth,value=r.value,both=r.both,double_hit=None)
            if tradable(b,True) and tradable(e,False) and not m.risky(r.key,m.days[i+1]):
                entry=dict(r=r,start=i,buy=b['open'],year=y,qty=100,due=j,prices=m.series(r.key,'close'),factors=m.series(r.key,'factor'))
                record.update(attribute(m,entry,j,e['open'],earnings))
            opportunities.append(record)
    pool=pd.DataFrame(opportunities)
    counts=[]
    for label,a,b in [('early',2014,2021),('later',2021,2026),('full',2014,2026)]:
        period=pool[(pool.year>=a)&(pool.year<b)]
        for model in MODEL:
            sample=period if model=='quality' else period[period[model]]
            hits=sample.double_hit
            counts.append(dict(period=label,model=model,signals=len(sample),observed=hits.count(),
                               hits=int(hits.sum()),hit_pct=100*hits.mean()))
    pd.DataFrame(counts).to_csv(out/'opportunities.csv',index=False,float_format='%.3f')
    for tag,a,b in [('early',2014,2021),('later',2021,2026),('full',2014,2026)]:
        for model in MODEL:
            for n,cap in [(1,.2),(1,.3),(1,.5),(1,1),(3,1),(5,1)]:
                for initial,bp in [(15000,5),(15000,10),(30000,5),(1000000,5)]:
                    r,t,p,curve=simulate(m,frames,earnings,idx,tag,a,b,model,n,cap,initial,bp)
                    summary.append(r)
                    if initial==15000 and bp==5:
                        if tag=='full' and model=='both' and cap==1:
                            research[n]=curve
                        keys=dict(period=tag,model=model,slots=n,cap_pct=round(cap*100))
                        logs.extend(dict(**keys,**v) for v in t)
                        yearly.extend(dict(**keys,**v) for v in p)
    # Sensitivity only. Remove the most profitable issuer in the five-slot later window.
    subset=[t for t in logs if t['period']=='later' and t['model']=='both' and t['slots']==5]
    totals=pd.DataFrame(subset).groupby('code').net.sum()
    winner=totals.idxmax()
    alt={y:x[x.key!=winner] for y,x in frames.items()}
    stress=simulate(m,alt,earnings,idx,'later',2021,2026,'both',5,1,15000,5)[0]
    pd.DataFrame([dict(excluded=winner,original_net=totals.max(),**stress)]).to_csv(
        out/'stress.csv',index=False,float_format='%.5f')
    sl=slice(m.june[2014],m.june[2026]+1)
    curves=pd.DataFrame(research,index=m.days[sl])/15000
    curves['index']=idx[sl]/idx[sl][0]
    curves.to_csv(out/'daily_nav.csv',float_format='%.6f')
    for name,rows in [('results',summary),('trades',logs),('annual',yearly)]:
        pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False,float_format='%.5f')
    print(len(summary),'scenarios,',len(logs),'overlapping simulated trades')

if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
