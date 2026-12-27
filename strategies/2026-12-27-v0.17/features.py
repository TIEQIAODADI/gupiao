"""2026-12-27 · v0.17. Only information available by the scheduled close."""
from pathlib import Path
from functools import lru_cache
from typing import NamedTuple
import sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'2026-12-27-v0.16'))
from signals import Research, old
from data import check

RULES=('history','cash','weekly','volume','retest','timing','volatility','regime',
       'trailing','valuation','fundamental','exits','blend')
CORE=('history','cash','blend','volatility','vol_heat')
EXTRA=('vol_low','vol_high','vol_heat')


class Pick(NamedTuple):
    code:str
    sector:str
    close:float
    median:float
    vol:float
    weekly:bool
    volume:bool
    retest:bool

    @property
    def score(self):
        return int(self.weekly)+int(self.volume)+int(self.retest)


def market(index,i):
    x=index[i-219:i+1]
    if len(x)!=220 or not np.isfinite(x).all():raise ValueError('benchmark gap')
    level=x[-200:].mean()
    up=x[-1]>=level
    rising=level>=x[:200].mean()
    return 'bull' if up and rising else 'bear' if not up and not rising else 'mixed'


def cross(weeks):
    if len(weeks)!=21 or not np.isfinite(weeks).all():return False
    return bool(weeks[-2]<=weeks[:20].mean() and weeks[-1]>weeks[1:].mean())


def low_volume_signal(x,v):
    if len(x)<21 or len(v)!=21 or not np.isfinite(v).all() or min(v)<=0:return False
    return bool(x[-1]>x[-2] and x[-1]<=x[-21:-1].min()*1.10 and v[-1]>=1.5*v[:-1].mean())


def retested(x):
    if len(x)<70 or not np.isfinite(x).all():return False
    for k in range(len(x)-10,len(x)-1):
        ceiling=x[k-60:k].max()
        if x[k]>1.02*ceiling and min(x[k+1:])>=ceiling and x[-1]<=1.03*ceiling and x[-1]<x[k]:
            return True
    return False


def allocation(rule,vol):
    if rule=='cash':return .12
    if rule not in ('volatility','blend')+EXTRA:return .20
    if not np.isfinite(vol) or vol<=0:return 0.
    target={'vol_low':.15,'vol_high':.25}.get(rule,.20)
    return .20*min(1.,target/vol)


def fiscal(y,month):
    return y-1 if month>=5 else y-2


class Panel(Research):
    def __init__(self,root):
        super().__init__(root)
        dates=pd.to_datetime(self.days)
        self.week=dates.to_period('W-FRI').asi8
        self.ends=np.flatnonzero(np.diff(self.week))
        self.signals={}

    def dates_for(self,yr,month,end,step):
        if (end-yr)*12%step:raise ValueError('partial rotation')
        return [self.first(yr+(month-1+k)//12,(month-1+k)%12+1)
                for k in range(0,(end-yr)*12+1,step)]

    def picks(self,i):
        if i in self.signals:return self.signals[i]
        year,month=map(int,self.days[i][:7].split('-'))
        fy=fiscal(year,month)
        # The upstream annual frame uses y-1 as the most recent year and its
        # "june" map as the signal timestamp. No future Q1 fields enter value.
        self.june[fy+1]=i
        frame=old.screen(self.frame(fy+1))
        weeks=self.ends[self.ends<i]
        weeks=weeks[self.week[weeks]<self.week[i]][-21:]
        out=[]
        for r in frame[frame.value].itertuples():
            key=r.key
            hist=[]
            mv=self.series(key,'total_mv')
            for lag in range(1,4):
                j=self.first(year-lag,month)
                profit=self.annual(key[:6],fy-lag,self.days[j])
                if profit>0 and mv[j]>0:hist.append(float(mv[j])*10000/profit)
            if len(hist)!=3 or r.multiple>np.median(hist):continue
            px=self.series(key,'close')
            adj=self.series(key,'factor')
            x=px[i-69:i+1].astype(float)*adj[i-69:i+1]
            v=self.series(key,'volume')[i-20:i+1].astype(float)
            z=x[-61:]
            vol=np.std(z[1:]/z[:-1]-1,ddof=1)*np.sqrt(252) if np.isfinite(z).all() and min(z)>0 else np.nan
            out.append(Pick(key,r.sector,r.px,float(np.median(hist)),float(vol),
                            cross(px[weeks].astype(float)*adj[weeks]),low_volume_signal(x,v),retested(x)))
        self.signals[i]=out
        return out

    @lru_cache(None)
    def annual_profit(self,key):
        # Only update on/after May and strictly after a valid disclosure.
        values=np.full(len(self.days),np.nan)
        for y in range(2012,2026):
            r=self.raw[key[:6]].get(y*4+3)
            if not r:continue
            start=max(self.first(y+1,5),int(self.days.searchsorted(r['pub_date'],side='right')))
            end=self.first(y+2,5)
            if r['net_profit']>0:values[start:end]=r['net_profit']
        return values

    @lru_cache(None)
    def exit_dates(self,key,i,j,median):
        # Independent stopping times. A close is actionable only on the next open.
        result={'fundamental':self.early_exit(key,i,j)[0],'trailing':j,'valuation':j}
        price=self.series(key,'close')
        factor=self.series(key,'factor')
        caps=self.series(key,'total_mv')
        profit=self.annual_profit(key)
        peak=float(self.series(key,'open')[i+1])*float(factor[i+1])
        for t in range(i+1,j-1):
            mark=float(price[t])*float(factor[t])
            if not mark>0:continue
            peak=max(peak,mark)
            if result['trailing']==j and mark<=.85*peak:result['trailing']=t+1
            if result['valuation']==j and float(caps[t])*10000>=1.5*median*profit[t]:
                result['valuation']=t+1
        return result
