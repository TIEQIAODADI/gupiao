# 2026-12-25 · v0.8. Verify all independent paths including fees and duplicate entries.
import pandas as pd
t,e,m=(pd.read_csv(n+'.csv',dtype={'code':str}) for n in ['trades','equity','summary'])
assert len(m)==18 and t.days.min()>=2 and t.cost.max()<=3000 and (t.shares%100==0).all()
assert (t.signal<t.entry).all() and (t.entry<t.exit).all() and e.positions.max()<=3 and e.cash.min()>=0
for x in m.itertuples():
 def pick(s):return s[(s.period==x.period)&(s.group==x.group)&(s.bp==x.bp)]
 a=pick(t);b=pick(e)
 assert len(a)==x.n and sum(a.net>0)==x.wins and abs(sum(a.net)-x.net)<.001
 assert abs(b.equity.iloc[-1]-15000-x.net)<.001 and sum(a.days>5)==x.late
 assert abs(100*(1-b.equity/b.equity.cummax().clip(lower=15000)).max()-x.dd_pct)<.0001
 assert all((g.entry.values[1:]>g.exit.values[:-1]).all() for _,g in a.groupby('code'))
 assert a.entry.is_unique
print('OK',len(m),'variants',len(t),'rows')
