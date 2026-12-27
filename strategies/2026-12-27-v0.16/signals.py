"""v0.16 · 2026-12-27. Research only, no signal requests or trading connections."""
from pathlib import Path
from functools import lru_cache
from bisect import bisect_right
import sys
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'2026-12-27-v0.15'))
import study as old

ENDS=('03-31','06-30','09-30','12-31')
RULES=('value','both','turn','continuous','improve','history','normal','trend','strict',
       'rank','exit','market','guard','rank_guard')
EXPLORATORY=('history_guard','history_three','value_three')
EXITS={'exit','guard','rank_guard','history_guard'}
MARKET={'market','guard','rank_guard','history_guard'}


def single(reports,q,field='deducted_net_profit'):
    """Quarter index is year * 4 + zero-based quarter. Reports are cumulative."""
    keys=[q] if q%4==0 else [q,q-1]
    if any(k not in reports or not np.isfinite(reports[k][field]) for k in keys):
        return None
    return (max(reports[k]['pub_date'] for k in keys),
            reports[q][field]-(0 if q%4==0 else reports[q-1][field]))


def improvement(qs,q,day):
    rows=[qs.get(k) for k in [q,q-4,q-1,q-5]]
    if any(not r or r[0]>=day for r in rows):return False,False,False
    new,base,last,prior=(r[1] for r in rows)
    if min(base,prior)<=0 or new<=base:return False,False,False
    turn=last<=prior
    continuous=last>prior
    return turn,continuous,turn or new/base>last/prior


def triggers(qs):
    """Re-evaluate only after a release. All inputs must have been published."""
    out=[]
    known={}
    for time,k,x in sorted((r[0],k,r[1]) for k,r in qs.items() if r):
        known[k]=x
        q=max(known)
        if k<q-5:continue
        if known[q]<0:
            why='loss'
        elif (all(j in known for j in (q-1,q-4,q-5)) and
              known[q]<known[q-4] and known[q-1]<known[q-5]):
            why='two_declines'
        else:
            why=''
        if out and out[-1][0]==time:out.pop()
        out.append((time,q,why))
    return out


def above_ma(close,i,rising=True):
    length=220 if rising else 200
    if i+1<length:return False
    x=close[i+1-length:i+1]
    if not (np.isfinite(x).all() and min(x)>0):return False
    ma=x[-200:].mean()
    return bool(x[-1]>=ma and (not rising or (x[-1]>ma and ma>x[:200].mean())))


class Research(old.Market):
    def __init__(self,root):
        super().__init__(root)
        self.idx=old.benchmark(root,self.days)
        self.raw={}
        for r in self.f[['stat_date','pub_date','net_profit','deducted_net_profit']].itertuples():
            q=int(r.stat_date[:4])*4+ENDS.index(r.stat_date[5:])
            self.raw.setdefault(r.Index,{})[q]=dict(pub_date=r.pub_date,
                net_profit=r.net_profit,deducted_net_profit=r.deducted_net_profit)

    @lru_cache(None)
    def quarters(self,code):
        reports=self.raw[code]
        return {q:single(reports,q) for q in reports}

    @lru_cache(None)
    def risk_events(self,code):
        return triggers(self.quarters(code))

    @lru_cache(None)
    def first(self,y,month):
        return int(self.days.searchsorted(f'{y}-{month:02d}-01'))

    def annual(self,code,year,asof):
        r=self.raw[code].get(year*4+3)
        return r['net_profit'] if r and r['pub_date']<asof else np.nan

    def factors_for(self,r,y,month):
        code=r.key[:6]
        t=self.june[y]
        day=self.days[t]
        turn,continuous,improve=improvement(self.quarters(code),y*4,day)
        caps=self.series(r.key,'total_mv')
        hist=[]
        earnings=[]
        for n in (1,2,3):
            i=self.first(y-n,month)
            profit=self.annual(code,y-n-1,self.days[i])
            hist.append(float(caps[i])*10000/profit if profit>0 and caps[i]>0 else np.nan)
            earnings.append(self.annual(code,y-n,day))
        history=np.isfinite(hist).all() and r.multiple<=np.median(hist)
        normal=np.isfinite(earnings).all() and min(earnings)>0 and r.mv<=30*np.mean(earnings)
        # Slice before forming the series. No future close or factor enters the averages.
        px=self.series(r.key,'close')[t-219:t+1].astype(float)
        fac=self.series(r.key,'factor')[t-219:t+1]
        trend=above_ma(px*fac,219)
        score=sum(map(int,(improve,history,normal,trend)))
        return dict(turn=turn,continuous=continuous,improve=improve,history=bool(history),
                    normal=bool(normal),trend=trend,score=score,strict=score==4)

    def prepare(self,month):
        # v0.15 frame uses "june" as its map of yearly selection dates.
        self.june={y:self.first(y,month) for y in old.YEARS}
        self.frames={}
        for y in range(2014,2026):
            a=old.screen(self.frame(y))
            a=a[a.value].copy()
            addon=pd.DataFrame([self.factors_for(r,y,month) for r in a.itertuples()],index=a.index)
            a=a.join(addon)
            self.frames[y]=a

    @lru_cache(None)
    def early_exit(self,key,i,j):
        """First close strictly after announcement, then next session's open."""
        code=key[:6]
        dates=self.days
        events=self.risk_events(code)
        first=bisect_right(dates,dates[i])
        for k,(release,q,why) in enumerate(events):
            if not why or release<dates[i]:continue
            review=bisect_right(dates,release)
            if review<first or review+1>=j:continue
            if k+1<len(events) and events[k+1][0]<dates[review]:continue
            return review+1,release,why,q
        return j,'','annual',None
