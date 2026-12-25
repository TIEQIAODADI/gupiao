# 2026-12-25 v0.8. Same OHLCV/status sources as v0.7. Industry membership fixed as of 2026-12.

import numpy as np,pandas as pd
with np.load('panel.npz') as f:globals().update({k:f[k] for k in f.files})
pool={code:('G%03d'%i if i else '') for i,line in enumerate(open('groups.txt')) for code in line.split()}
assert len(pool)==5224 and sum(bool(v) for v in pool.values())==2892
trad=good&np.isin(status,[1,3])
x=np.where(trad,c*fac,np.nan)
def roll(a,n):return pd.DataFrame(a).rolling(n)
def lag(a,n=1):
 y=np.roll(a,n,axis=0);y[:n]=np.nan;return y
d=x/lag(x)-1
up=(d>0).sum(1)/np.isfinite(d).sum(1).clip(min=1)
mov=roll(x,10).mean().values
v=volume/fac
v5=roll(v,5).mean().values
vol=roll(d,20).std().values
base=(status==1)&(c>=3)&(c<=29)&(np.abs(d)<.08)&(amount>0)
base[:,np.char.startswith(codes,'68')]=False
ok=(roll(x,60).count().values==60)&(roll(amount,20).mean().values>=5e7)&(vol>0)
hot=np.zeros_like(base)
sectors=np.array([pool.get(c,'') for c in codes])
when={}
marketavg=np.nansum(d,axis=1)/np.isfinite(d).sum(1).clip(min=1)
for sec in sorted(set(sectors)-{''}):
 js=np.where(sectors==sec)[0]
 y=d[:,js];n=np.isfinite(y).sum(1);r=np.nansum(y,axis=1)/n.clip(min=1)
 when[sec]=np.where((n>=10)&(r>0)&(r>=marketavg+.01)&((y>0).sum(1)>=.60*n),r,-np.inf)
names=list(when)
for i,line in enumerate(np.array(list(when.values())).T):
 for j in np.argsort(-line,kind='stable')[:3]:
  if np.isfinite(line[j]):hot[i,sectors==names[j]]=True
strength=lag(x,2)/lag(x,7)-1
roof=lag(roll(h*fac,20).max().values,3)
test={
 'first':(hot&(up[:,None]>=.45)&(d<=.01)&(d>-.035),(strength>=.06)&(lag(x)>=lag(mov))&(lag(x,2)>=lag(mov,2))&(d<0)&(lag(d)>=0)&(l*fac<=mov*1.015)&(x>=mov)&(v<lag(v5)*.85),-strength),
 'platform':(hot&(up[:,None]>=.45)&(d<=.01)&(d>-.035),(lag(x,2)>roof*1.01)&(lag(v,2)>lag(v5,3)*1.5)&(lag(x)>=roof)&(l*fac<=roof*1.02)&(x>=roof)&(x<=roof*1.04)&(v<lag(v,2)*.8),-strength),
 'low':((up[:,None]<.15)&(d>-.02)&(d<0),x>lag(x,20),vol)
}
orders={}
for k,(mask,hit,score) in test.items():
 orders[k]=[]
 for i,line in enumerate(mask&base):
  js=np.flatnonzero(line)
  js=js[np.argsort(-amount[i,js],kind='stable')[:120]]
  js=js[(hit[i,js]&ok[i,js])]
  orders[k].append(js[np.argsort(score[i,js],kind='stable')[:1]])
def fee(v,sale=False):return max(5,v*.00025)+v*(.00001+.0005*sale)
logs=[];curves=[];summary=[]
def sim(k,start,end,bp,tag,mode):
 slip=bp/10000; cash=15000.;pos={};pnl=[];eq=[cash];blocked=0;late=0;actions=0
 for i in range(start,end):
  # Reserve cash at open. Do not reuse proceeds from later sales.
  if i+4<end:
   for j in orders[k][i-1]:
    if len(pos)>=3:break
    if j in pos or status[i,j]!=1 or not np.isfinite(o[i,j]) or o[i,j]<=0 or fac[i,j]!=fac[i-1,j]:continue
    op=o[i,j]
    ref=c[i-1,j]
    limit_buy=np.floor(ref*101+1e-7)/100
    if op>limit_buy or op<ref*.97:continue
    # opening price proxy
    lot=200 if codes[j].startswith('68') else 100
    budget=min(cash,3000)
    n=int(budget/(limit_buy*(1+slip)*100))*100
    while n>=lot and (n*limit_buy*(1+slip)+fee(n*limit_buy*(1+slip))>budget or n*limit_buy*.042+13>150):n-=100
    if n<lot:continue
    assert trad[i,j]
    v=n*op*(1+slip);cost=v+fee(v)
    pos[j]=[i,n,cost,op,fac[i,j],op,''];cash-=cost
  for j,(t,n,cost,buy,base,last,wait) in list(pos.items()):
   age=i-t+1
   if not trad[i,j]:
    if age>=5:pos[j][-1]='blocked';blocked+=1
    continue
   factor=fac[i,j]/base
   op=o[i,j]*factor;cl=c[i,j]*factor
   pos[j][5]=cl
   if age==1:continue
   stop=np.floor(.96*buy*100+1e-7)/100
   take=np.ceil(1.05*buy*100-1e-7)/100
   reason=wait
   if wait:price=op
   elif op<=stop:reason='stop';price=op
   elif op>=take:reason='target';price=take
   elif l[i,j]*factor<=stop:reason='stop';price=stop
   elif h[i,j]*factor>take:reason='target';price=take
   elif age>=5:reason='time';price=cl
   else:continue
   limit=(.20 if codes[j].startswith(('30','68')) else .10)
   if status[i,j]==3:limit=.05
   if price<=last*(1-limit)+.011*factor:
    pos[j][-1]='blocked';blocked+=1;continue
   gross=n*price*(1-slip);net=gross-fee(gross,True)-cost
   cash+=net+cost;del pos[j];pnl.append(net);late+=age>5;actions+=factor!=1
   logs.append([tag,k,bp,mode,codes[j],days[t-1],days[t],days[i],age,n,buy,price/factor,factor,cost,net,reason])
  assert cash>=-1e-6 and len(pos)<=3
  eq.append(cash+sum(q[1]*q[5] for q in pos.values()))
  curves.append([tag,k,bp,mode,days[i],eq[-1],cash,len(pos)])
 assert not pos and abs(sum(pnl)+15000-eq[-1])<.001
 p=np.array(pnl);w=p[p>0];b=-p[p<0]
 summary.append([tag,k,bp,mode,days[start],days[end-1],len(p),len(w),100*len(w)/max(1,len(p)),sum(p),sum(p)/150,max(1-np.array(eq)/np.maximum.accumulate(eq))*100,(w.mean() if len(w) else 0),-(b.mean() if len(b) else 1),(w.mean() if len(w) else 0)/(b.mean() if len(b) else 1),sum(w)/max(1e-6,sum(b)),sum(p)-max(p,default=0),min(p,default=0),blocked,late,actions,100*(idx[end-1]/idx[start-1]-1)])
start=60;cut=start+int(.7*(len(days)-start))
for k in test:
 for tag,a,b in [('train',start,cut),('test',cut,len(days)),('full',start,len(days))]:
  for mode in ['open']:
   for bp in [5,10]:sim(k,a,b,bp,tag,mode)
for name,rows,cols in [('summary',summary,'period group bp mode start end n wins win_pct net ret_pct dd_pct avgwin avgloss ratio PF ex_best worst blocked late actions index_pct'),('trades',logs,'period group bp mode code signal entry exit days shares buy_raw sell_raw factor cost net reason'),('equity',curves,'period group bp mode date equity cash positions')]:
 pd.DataFrame(rows,columns=cols.split()).to_csv(name+'.csv',index=False,float_format='%.6f')
