# ETF swing v1.0, 2026-12-25 | Tencent day bars
from inspectbars import *
names="沪深300 中证500 创业板 红利 半导体 证券 银行 军工 医药 消费".split()
dates=bars(codes[0],'raw').loc['2023':].index
assert len(dates)==964 and dates.is_unique and dates.is_monotonic_increasing
for f in open('hashes.txt'):
 h,file=f.split()
 assert hashlib.sha256(pathlib.Path(file).read_bytes()).hexdigest()==h,file
X=[];divs=[]
for k in codes:
 b,q=[bars(k,m).loc['2023':].copy() for m in ('raw','qfq')]
 for df in [b,q]:
  assert df.index.equals(dates) and (df>0).all().all() and (df.h>=df[['c','o']].max(axis=1)).all() and (df.l<=df[['c','o']].min(axis=1)).all()
 assert b.v.equals(q.v)
 b['unit']=1.
 if k in ['sh512480','sh512800']:
  b.loc['2026-07-03' if k=='sh512480' else '2025-07-07':,'unit']=2.
  assert abs((b.c*b.unit).pct_change()).max()<.12
  div=pd.Series(0.,index=dates)
 else:
  div=-(b.c-q.c).diff().fillna(0).round(3)
  assert (div>=0).all()
 for d in dates[div>0]:divs.append((k,d,div[d]))
 b['dist']=div.cumsum()
 b['p']=b.c*b.unit+b.dist
 b['a']=b.o*b.unit+b.dist
 b['val']=b.c*b.v/1e6
 X.append(b)
pd.DataFrame(divs,columns=['code','date','estimated_div']).to_csv('div.csv',index=False)
def mat(col):return pd.concat([df[col] for df in X],axis=1,keys=codes)
P=mat('p');O=mat('a');V=mat('v')/mat('unit');R1=P.diff()/(mat('unit')*mat('c')).shift()
T=(1+R1.fillna(0)).cumprod()
M=T.rolling(20).mean();R=T.pct_change(20);R5=T.pct_change(5)
def wilder(s):
 s=s.copy();s.iloc[14]=s.iloc[1:15].mean();s.iloc[:14]=np.nan
 return s.ewm(alpha=1/14,adjust=False).mean()
g=wilder(T.diff().clip(lower=0));loss=wilder(-T.diff().clip(upper=0))
RSI=100*g/(g+loss)
market=T.iloc[:,0]>M.iloc[:,0]
liquid=mat('val').rolling(20).median()>=1
signals={'反弹':(RSI.shift()<30)&(RSI>=30)&(T>M-2*T.rolling(20).std(ddof=0)),
'回调':(T>M)&(M>M.shift(5))&(R5<0)&(R1>0)&(V<V.rolling(20).mean()),
'轮动':(T>M)&(R>0)&(R5>0)&(R1<=.03)}
for k in signals:
 signals[k]&=liquid
 if k!='反弹':signals[k]=signals[k].mul(market,axis=0)
pool=[]
for j,k in enumerate(codes):
 pool.append([k,names[j],X[j].c.iloc[-1],R1.iloc[-1,j]*100,R5.iloc[-1,j]*100,R.iloc[-1,j]*100,(T/M-1).iloc[-1,j]*100,mat('val').iloc[-20:,j].median(),*(int(s.iloc[-1,j]) for s in signals.values())])
pd.DataFrame(pool,columns='代码 类别 收盘 1日% 5日% 20日% 距20均% 估算日额中位亿 反弹 回调 轮动'.split()).to_csv('review.csv',index=False,float_format='%.3f',encoding='utf-8-sig')
tr=[];eq=[];stats=[]
for k,mask in signals.items():
 rank=(RSI if k=='反弹' else -R).where(mask)
 choice=[None if row.isna().all() else codes.index(row.idxmin()) for _,row in rank.iterrows()]
 for part,s,e in [('前段',60,dates.searchsorted('2025')),('留出',dates.searchsorted('2025'),len(dates)),('全程',60,len(dates))]:
  for slip,minimum,mode in [(5,0,'基准'),(10,0,'滑点'),(5,5,'佣金'),(5,0,'预定')]:
   key=[k,part,slip,minimum,mode];cash=15000;pos=None;curve=[cash];pnl=[];blocking=0
   for i in range(s,e):
    if pos is None:
     j=choice[i-1]
     if j is not None and i+4<e:
      raw=X[j].o.iloc[i];gap=(O.iat[i,j]-P.iat[i-1,j])/(X[j].c.iloc[i-1]*X[j].unit.iloc[i-1])
      if mode=='预定' or -.02<=gap<=.01:
       bp=raw*(1+slip/1e4)
       cap=bp
       if mode=='预定':
        cap=(P.iat[i-1,j]-X[j].dist.iloc[i])/X[j].unit.iloc[i]*(1.21 if j==2 else 1.11)*(1+slip/1e4)
       n=int((3000-minimum)/cap/100)*100
       while n and n*cap+max(minimum,n*cap*.00025)>3000:n-=100
       if n:
        cost=n*bp+max(minimum,n*bp*.00025);cash-=cost
        pos=(i,j,n,cost,raw,X[j].unit.iloc[i],X[j].dist.iloc[i])
    mv=0
    if pos:
     t,j,n,cost,raw,u,div=pos;age=i-t+1
     mv=n*(P.iat[i,j]-div)/u
     if age>=2:
      ret=(P.iat[i-1,j]-div)/u/raw-1
      reason='止损' if ret<=-.03 else ('中轨' if k=='反弹' and T.iat[i-1,j]>=M.iat[i-1,j] else ('止盈' if ret>=.05 else ('到期' if age>=5 else None)))
      if reason:
       px=O.iat[i,j] if reason!='到期' else P.iat[i,j]
       if (px-P.iat[i-1,j])/(P.iat[i-1,j]-X[j].dist.iloc[i-1])<=(-.199 if j==2 else -.099):
        blocking+=1
       else:
        v=n*(px-X[j].dist.iloc[i])/u*(1-slip/1e4);back=v-max(minimum,v*.00025)+n*(X[j].dist.iloc[i]-div)/u
        cash+=back;pnl.append(back-cost);tr.append(key+[codes[j],dates[t-1],dates[t],dates[i],age,n,raw,(px-X[j].dist.iloc[i])/X[j].unit.iloc[i],cost,back-cost,reason]);pos=None;mv=0
    curve.append(cash+mv);eq.append(key+[dates[i],cash+mv])
   assert pos is None and abs(sum(pnl)+15000-cash)<.001
   p=np.array(pnl);w=p[p>0];b=-p[p<0]
   stats.append(key+[dates[s],dates[e-1],len(p),len(w),100*len(w)/len(p),sum(p),sum(p)/150,max(1-np.array(curve)/np.maximum.accumulate(curve))*100,w.mean()/b.mean(),w.sum()/b.sum(),sum(p)-max(p),min(p),blocking])
for f,rows,cols in [('summary',stats,'起 止 笔数 赢 胜率% 净元 收益% 回撤% 盈亏比 PF 去最佳 最差 阻单'),('trades',tr,'代码 信号 买 卖 天 份 开盘 卖价原价 含费成本 净元 原因'),('equity',eq,'日期 权益')]:
 df=pd.DataFrame(rows,columns=('策略 时段 单边滑点bp 最低佣金 情景 '+cols).split())
 if f=='trades':
  assert df.天.between(2,5).all() and df.含费成本.max()<=3000.0001 and (df.份%100==0).all()
  for _,g in df.groupby(list(df.columns[:5])):
   assert (g.信号<g.买).all() and (g.买<g.卖).all() and (g.买.values[1:]>g.卖.values[:-1]).all()
  m=df[(df.时段=='留出')&(df.单边滑点bp==5)&(df.情景=="基准")].copy()
  m['年度']=m.卖.str[:4]
  for label in ['年度','代码']:
   m.groupby(['策略',label]).净元.agg(['count','sum']).to_csv('by_'+('year' if label=='年度' else 'fund')+'.csv',encoding='utf-8-sig',float_format='%.3f')
 df.to_csv(f+'.csv',index=False,encoding='utf-8-sig',float_format='%.5f')
# Same capital buy-and-hold comparison. No reinvestment or interest.
out=[]
for part,s,e in [('前段',60,dates.searchsorted('2025')),('留出',dates.searchsorted('2025'),len(dates)),('全程',60,len(dates))]:
 for j,df in enumerate(X):
  n=100*int(3000/(df.o.iloc[s]*1.0005*1.00025*100))
  cost=n*df.o.iloc[s]*1.0005*1.00025
  val=(P.iloc[s:e,j]-df.dist.iloc[s])*n/df.unit.iloc[s]
  val.iloc[-1]-=n*df.c.iloc[e-1]*df.unit.iloc[e-1]/df.unit.iloc[s]*(1-.9995*.99975)
  nav=np.r_[15000,15000-cost+val.to_numpy()]
  out.append([part,codes[j],n,nav[-1]-15000,nav[-1]/150-100,max(1-nav/np.maximum.accumulate(nav))*100])
pd.DataFrame(out,columns='时段 代码 份 净元 收益% 回撤%'.split()).to_csv('passive.csv',index=False,encoding='utf-8-sig',float_format='%.5f')
# One-session closing filters only, no new corporate actions assumed
thresholds=[]
for k,b in zip(codes,X):
 assert b.unit.tail(20).nunique()==b.dist.tail(20).nunique()==1
 ticks=(b.c*1000).round().astype(int)
 ma=ticks.tail(19).sum()//19+1
 low=max(ma,ticks.iloc[-5]+1,ticks.iloc[-20]+1)
 high=ticks.iloc[-1]*103//100
 thresholds.append([k,ma/1000,low/1000,high/1000,int(low<=high)])
pd.DataFrame(thresholds,columns=['代码','次日站上MA20最低收盘','轮动价格下界','轮动价格上界','区间存在']).to_csv('conditions.csv',index=False,encoding='utf-8-sig')
