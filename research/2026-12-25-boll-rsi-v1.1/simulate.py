# 2026-12-25 v1.1 / sources and input validation in fetch.py, run.py
import numpy as np,pandas as pd
with np.load('panel.npz') as f:globals().update({k:f[k] for k in f.files})
trad=good&np.isin(status,[1,3])
x=np.where(trad,c*fac,np.nan)
mid=pd.DataFrame(x).rolling(20).mean().values
low=mid-2*pd.DataFrame(x).rolling(20).std(ddof=0).values
r=np.full_like(x,np.nan)
gain=loss=np.zeros(len(codes));count=np.zeros(len(codes))
for i in range(1,len(days)):
 d=x[i]-x[i-1];valid=np.isfinite(d)
 count=np.where(valid,count+1,0)
 gain,loss=[np.where(valid,v+(np.maximum(y,0)-v)/np.maximum(1,np.minimum(14,count)),0) for y,v in [(d,gain),(-d,loss)]]
 r[i]=np.where(count>=14,np.where(gain+loss>0,100*gain/np.maximum(1e-30,gain+loss),50),np.nan)
lag=lambda a:np.roll(a,1,axis=0)
A=(lag(x)<=lag(low))&(x>low)&(r>lag(r))&(r<40)
B=(x<=low)&(r<30)
C=(lag(r)<30)&(r>=30)&(x>low)
D=A&market[:,None]
masks=dict(A=A,B=B,C=C,D=D)
orders={}
for k,mask in masks.items():
 orders[k]=[]
 for i,line in enumerate(mask & (status==1)&(pd.DataFrame(x).rolling(60).count().values==60)):
  js=np.where(line)[0];orders[k].append(js[np.argsort(r[i,js],kind='stable')])
def fee(v,sale=False):return max(5,v*.00025)+v*(.00001+.0005*sale)
logs=[];curves=[];summary=[]
def sim(k,start,end,bp,tag):
 slip=bp/10000; cash=15000.;pos={};pnl=[];eq=[cash];blocked=0;late=0;actions=0
 for i in range(start,end):
  # Reserve cash at open. Do not reuse proceeds from later sales.
  if i+4<end:
   for j in orders[k][i-1]:
    if len(pos)>=5:break
    if j in pos or status[i,j]!=1 or not np.isfinite(o[i,j]) or o[i,j]<=0 or fac[i,j]!=fac[i-1,j]:continue
    op=o[i,j]
    if abs(op/c[i-1,j]-1)>=.049:continue
    lot=200 if codes[j].startswith('68') else 100
    budget=min(cash,3000)
    n=int(budget/(op*(1+slip)*100))*100
    while n>=lot and n*op*(1+slip)+fee(n*op*(1+slip))>budget:n-=100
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
   stop=.96*buy
   reason=wait
   if wait:price=op
   elif op<=stop:reason='stop';price=op
   elif x[i-1,j]>=mid[i-1,j]:reason='mid';price=op
   elif l[i,j]*factor<=stop:reason='stop';price=stop
   elif age>=5:reason='time';price=cl
   else:continue
   limit=(.20 if codes[j].startswith(('30','68')) else .10)
   if status[i,j]==3:limit=.05
   if price<=last*(1-limit)+.011*factor:
    pos[j][-1]='blocked';blocked+=1;continue
   gross=n*price*(1-slip);net=gross-fee(gross,True)-cost
   cash+=net+cost;del pos[j];pnl.append(net);late+=age>5;actions+=factor!=1
   logs.append([tag,k,bp,codes[j],days[t-1],days[t],days[i],age,n,buy,price/factor,factor,cost,net,reason])
  assert cash>=-1e-6 and len(pos)<=5
  eq.append(cash+sum(q[1]*q[5] for q in pos.values()))
  curves.append([tag,k,bp,days[i],eq[-1],cash,len(pos)])
 assert not pos and abs(sum(pnl)+15000-eq[-1])<.001
 p=np.array(pnl);w=p[p>0];b=-p[p<0]
 summary.append([tag,k,bp,days[start],days[end-1],len(p),len(w),100*len(w)/len(p),sum(p),sum(p)/150,max(1-np.array(eq)/np.maximum.accumulate(eq))*100,w.mean(),-b.mean(),w.mean()/b.mean(),sum(w)/sum(b),sum(p)-max(p),min(p),blocked,late,actions,100*(idx[end-1]/idx[start-1]-1)])
start=60;cut=start+int(.7*(len(days)-start))
for k in masks:
 for tag,a,b in [('train',start,cut),('test',cut,len(days)),('full',start,len(days))]:
  for bp in [5,10]:sim(k,a,b,bp,tag)
for name,rows,cols in [('summary',summary,'period group bp start end n wins win_pct net ret_pct dd_pct avgwin avgloss ratio PF ex_best worst blocked late actions index_pct'),('trades',logs,'period group bp code signal entry exit days shares buy_raw sell_raw factor cost net reason'),('equity',curves,'period group bp date equity cash positions')]:
 pd.DataFrame(rows,columns=cols.split()).to_csv(name+'.csv',index=False,float_format='%.6f')
