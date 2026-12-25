# 2026-12-25 v0.7, verify exports
import pandas as pd, numpy as np
t,e,m=(pd.read_csv(n+'.csv',dtype={'code':str}) for n in ['trades','equity','summary'])
assert len(m)==144 and t.days.min()>=2 and t.cost.max()<=3000 and (t.shares%100==0).all()
assert (t.signal<t.entry).all() and (t.entry<t.exit).all() and e.positions.max()<=3
for x in m.itertuples():
 def pick(s):return s[(s.period==x.period)&(s.group==x.group)&(s.bp==x.bp)&(s['mode']==x.mode)]
 a=pick(t);b=pick(e)
 assert len(a)==x.n and sum(a.net>0)==x.wins and abs(sum(a.net)-x.net)<.001
 assert abs(b.equity.iloc[-1]-15000-x.net)<.001 and sum(a.days>5)==x.late
 assert abs(100*(1-b.equity/b.equity.cummax().clip(lower=15000)).max()-x.dd_pct)<.0001
 assert all((g.entry.values[1:]>g.exit.values[:-1]).all() for _,g in a.groupby('code'))
r=t.query('group=="resilient" and period=="full" and bp==5 and mode=="open"')
assert len(r)==89 and r.days.max()==5
r.to_csv('resilient.csv',index=False)
print('verified',len(m),'scenarios',len(t),'records')
