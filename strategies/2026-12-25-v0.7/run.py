# 2026-12-25 Swing v0.7. Sources pinned in fetch.py
import pandas as pd,numpy as np,io,zipfile,subprocess
subprocess.run(['sha256sum','-c','SHA256SUMS'],check=True)
idx=pd.read_parquet('index_daily.parquet').query("index_code=='000300'").set_index('date').close.sort_index().loc[:'2026-10-21']
days=idx.index
assert days.is_unique
trend=(idx>idx.rolling(20).mean())
market=(trend&trend.shift()).values
master=pd.read_parquet('stock_basic.parquet').set_index('stock_code')
bars=pd.read_parquet('qinglengfengbao-daily.parquet',filters=[('date','>=',days[0]),('date','<=',days[-1])])
codes=pd.Index(sorted(bars.stock_code.unique()))
print('dates/stocks/rows/delisted',days[[0,-1]],len(days),len(codes),len(bars),master.loc[codes].out_date.notna().sum())
assert not bars.duplicated(['date','stock_code']).any() and bars.date.isin(days).all()
i,j=days.get_indexer(bars.date),codes.get_indexer(bars.stock_code)
shape=(len(days),len(codes))
def matrix(col):
 x=np.full(shape,np.nan);x[i,j]=bars[col].values;return x
o,h,l,c=[matrix(k).round(2) for k in ['open','high','low','close']]
good=(matrix('volume')>0)&(matrix('amount')>0)&(l>0)&(l<=np.minimum(o,c))&(h>=np.maximum(o,c))
print('invalid or zero',len(bars)-good.sum())
amount=matrix("amount");volume=matrix("volume");del bars
z=zipfile.ZipFile('st.zip')
status=np.zeros(shape,np.int16)
for f in sorted(z.namelist()):
 if not f.startswith('ashare_status_v2/') or not f.endswith('checkpoint.parquet') or f.split('/')[1][:7]<'2021-04':continue
 def read(k):return pd.read_parquet(io.BytesIO(z.read(f.replace('checkpoint',k))))
 final=read('checkpoint').set_index('symbol').state.to_dict()
 if f.split('/')[1][:7]=='2021-04':prev=final;continue
 events={d:g for d,g in read('changes').groupby('date')}
 for row in read('coverage').itertuples():
  if row.date in events:prev.update(dict(zip(events[row.date].symbol,events[row.date].state)))
  if pd.Timestamp(row.date) in days:
   status[days.get_loc(pd.Timestamp(row.date))]=[prev.get(k+('.SH' if k[0]=='6' else '.SZ'),0) for k in codes]
   assert sum(v==1 for v in prev.values())==row.members-row.st-row.paused+sum(v==7 for v in prev.values())-row.st_unknown
 assert {k:v for k,v in prev.items() if v}==final,f
 prev=final
assert (status==1).sum(1).min()>3000
a=pd.read_parquet('qinglengfengbao-adj_factor.parquet')
a.ex_date=pd.to_datetime(a.ex_date)
fac=a.pivot(index='ex_date',columns='stock_code',values='back_factor').reindex(columns=codes).ffill().reindex(days,method='ffill').to_numpy()
print('no factor', (good&~(fac>0)).sum(),'no status',(good&(status==0)).sum())
good &= fac>0
np.savez('panel.npz',amount=amount,volume=volume,h=h,o=o,l=l,c=c,good=good,status=status,fac=fac,market=market,days=days.strftime('%Y-%m-%d').to_numpy(str),codes=codes.to_numpy(str),idx=idx.values)
