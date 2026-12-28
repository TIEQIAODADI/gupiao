import pandas as pd
t=pd.read_csv('trades.csv')
s=pd.read_csv('summary.csv')
assert len(s)==24 and t.days.min()>=2 and t.cost.max()<=3000.0001
for a in s.itertuples():
 x=t[(t.period==a.period)&(t.group==a.group)&(t.bp==a.bp)]
 assert len(x)==a.n and abs(x.net.sum()-a.net)<.01 and (x.days>5).sum()==a.late
 if a.period=='test' and a.bp==5:
  gross=(x.shares*(x.sell_raw*x.factor-x.buy_raw)).sum()
  print(a.group,'pre-cost',round(gross,2),'cost',round(gross-a.net,2),'max days',x.days.max())
