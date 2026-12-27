"""v0.14 2026-12-27. Daily study only. Point-in-time concept/flow data is unavailable."""
import argparse, csv, hashlib, importlib.util, math, types
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
D8=HERE.parent/'2026-12-25-v0.8'
D13=HERE.parent/'2026-12-27-v0.13'
CODE_HASH='219935ff7ffb46007616930231343405ba9e76f66a43cc5fae73a9c5b72f95d8'
GROUP_HASH='c5b7b71e15453926c801f016ae06185901e4c69442fad7bacdc61a708f2d978e'

def load_core():
    spec=importlib.util.spec_from_file_location('baseline',D13/'release.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    e=types.ModuleType('rules')
    exec(mod.engine()[1],vars(e))
    return e

E=load_core()
from policy import mainboard, gap_allowed

def signals(path):
    # Same verified selection block and frozen membership as v0.8, before its fee or fill code.
    src=(D8/'study.py').read_bytes()
    groups=(D8/'groups.txt').read_bytes()
    assert hashlib.sha256(src).hexdigest()==CODE_HASH and hashlib.sha256(groups).hexdigest()==GROUP_HASH
    with np.load(path,allow_pickle=False) as z:
        ns={k:z[k] for k in z.files}
    assert np.all(ns['days'][1:]>ns['days'][:-1])
    code=src.decode().split('def fee(')[0]
    block=code[code.index('trad='):code.index('orders={}')]
    ns.update(pool={k:'G%03d'%i if i else '' for i,line in enumerate(groups.decode().splitlines()) for k in line.split()})
    import pandas as pd
    ns.update(np=np,pd=pd)
    exec(compile(block,str(D8/'study.py'),'exec'),ns)
    result={}
    eligible=np.array([mainboard(str(k)) for k in ns['codes']])
    prior=ns['lag'](ns['x'])
    high=ns['h']*ns['fac']
    low=ns['l']*ns['fac']
    span=np.maximum(high,prior)-np.minimum(low,prior)
    atr=ns['roll'](span,14).mean().values/ns['x']
    for model in ('low','platform'):
        mask,hit,rank=ns['test'][model]
        for i,row in enumerate(mask&ns['base']):
            if i<60:continue
            all_ids=np.flatnonzero(row)
            ranked=all_ids[np.argsort(-ns['amount'][i,all_ids],kind='stable')]
            for rule,ids in [('prior',ranked),('main',ranked[eligible[ranked]])]:
                ids=ids[:120]
                ok=ids[hit[i,ids]&ns['ok'][i,ids]]
                if not len(ok):continue
                j=int(ok[np.argmin(rank[i,ok])])
                result[rule,i]=(j,model)
                if rule!='main':continue
                if np.mean(ns['x'][i-19:i+1,j])>np.mean(ns['x'][i-24:i-4,j]):result['trend',i]=(j,model)
                result['auction',i]=result['flat_or_up',i]=result['no_chase',i]=(j,model)
                if ns['v'][i,j]<ns['v5'][i-1,j]:result['shrink',i]=(j,model)
                if atr[i,j]<.04:result['atr',i]=(j,model)
                if ns['h'][i,j]>ns['l'][i,j] and 2*round(ns['c'][i,j]*100)>=round(ns['h'][i,j]*100)+round(ns['l'][i,j]*100):
                    result['half',i]=(j,model)
    return {k:ns[k] for k in ('days','codes','c','o','l','h','fac','status','good')},result

def fill(px,qty,sell,bp,day):
    amount=px*qty*(1+(-1 if sell else 1)*bp/10000)
    trans=.00002 if day<'2022-04-29' else .00001
    stamp=(.001 if day<'2023-08-28' else .0005) if sell else 0
    costs=max(5,amount*.00025)+amount*(trans+stamp)
    return amount-costs if sell else amount+costs

def entry(code,ref,op,bp,day,auction=False):
    if not (math.isfinite(op) and op>0 and 3<=ref<=29):return 0
    qty,cap=E.size(ref)
    band=20 if code.startswith('30') else 10
    low,high=[(round(ref*100)*(100+x)+50)//100/100 for x in [-band,band]]
    if auction:  # Bid at the previous close, do not count ties. No ex-post gap-down veto.
        if not low<=op<ref:return 0
    elif not (low<op<high and ref*.97-1e-8<=op<=cap+1e-8):return 0
    while qty and fill(cap,qty,False,bp,day)>3000:qty-=100
    return qty

def simulate(d,picks,start,end,rule,bp,guard,period):
    days=d['days']
    cash=peak=15000.
    dd=0.;pos={};tr=[];nav=[]
    potential=miss=halt=blocked=actions=0
    for i in range(start,end):
        day=str(days[i])
        if i>start and i+4<end and (rule,i-1) in picks:
            j,model=picks[rule,i-1]
            code=str(d['codes'][j])
            potential+=1
            qty=0
            if not halt and not any(p['blocked'] for p in pos.values()) and len(pos)<3 and j not in pos:
                # Only status, corporate action, previous close and opening price at the buy decision.
                ref=float(d['c'][i-1,j]);op=float(d['o'][i,j])
                if d['status'][i,j]==1 and d['fac'][i,j]==d['fac'][i-1,j]:
                    qty=entry(code,ref,op,bp,day,auction=rule=='auction')
                    if (rule=='flat_or_up' and op<ref) or (rule=='no_chase' and not gap_allowed(ref,op)):qty=0
            if qty:
                cost=fill(op,qty,False,bp,day)
                assert cost<=min(3000,cash)
                cash-=cost
                pos[j]=dict(code=code,buy=op,signal=days[i-1],entry=day,qty=qty,cost=cost,
                            blocked=False,model=model,age=0,last=ref,factor=d['fac'][i,j])
            else:miss+=1
        for j,p in list(pos.items()):
            p['age']+=1
            if not d['good'][i,j] or d['status'][i,j] not in (1,3):
                if p['age']>=5:p['blocked']=True
                blocked+=1
                continue
            factor=d['fac'][i,j]/p['factor']
            if factor!=1:
                if guard:raise ValueError(('guarded account needs corporate action review',day,p['code']))
                # Diagnostic path only: same total-return convention as v0.8.
                actions+=1
            q={k:float(d[v][i,j])*factor for k,v in [('op','o'),('hi','h'),('lo','l'),('price','c')]}
            price,why=E.exit_estimate(p,q)
            floor=E.limit_floor(p['code'],'ST' if d['status'][i,j]==3 else 'ordinary',p['last'],day)
            p['last']=q['price']
            if price is None:continue
            if price<=floor+1e-7:
                p['blocked']=True;blocked+=1;continue
            net=round(fill(price,p['qty'],True,bp,day)-p['cost'],2)
            cash+=net+p['cost']
            tr.append(dict(code=p['code'],model=p['model'],signal=p['signal'],entry=p['entry'],exit=day,
                           held=p['age'],shares=p['qty'],open=p['buy'],price=round(price/factor,4),factor=round(factor,8),reason=why,net=net))
            del pos[j]
        equity=cash+sum(p['last']*p['qty'] for p in pos.values())
        peak=max(peak,equity);dd=max(dd,1-equity/peak)
        if guard and not halt and (dd>=.05 or len(tr)>=3 and all(x['net']<0 for x in tr[-3:])):
            halt=day
        nav.append((day,round(equity,2)))
    if pos:raise ValueError('open at end of period, do not report as closed')
    values=[x['net'] for x in tr]
    w=[x for x in values if x>0];l=[-x for x in values if x<0]
    assert abs(sum(values)+15000-cash)<.01
    s=dict(period=period,rule=rule,guard=guard,bp=bp,start=days[start],end=days[end-1],signals=potential,
           skipped=miss,n=len(tr),wins=len(w),win_pct=round(100*len(w)/len(tr),2) if tr else None,
           net=round(sum(values),2),return_pct=round(sum(values)/150,3),max_dd_pct=round(100*dd,3),
           payoff=round(sum(w)/len(w)/(sum(l)/len(l)),3) if w and l else None,
           ex_best=round(sum(values)-max(values,default=0),2),adjusted_sessions=actions,deferred_sessions=blocked,overdue=sum(x['held']>5 for x in tr),halt=halt or '')
    return s,tr,nav

def save(file,rows):
    with file.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows)

def run(panel,extension,out):
    scores=[];trades=[];series=[]
    for path in [panel,extension]:
        d,p=signals(path)
        n=len(d['days'])
        if path==panel:
            assert n==1317 and d['days'][-1]=='2026-10-21'
            cut=60+int(.7*(n-60))
            parts=[('dev',60,cut),('holdout',cut,n),('full',60,n)]
        else:
            start=int(np.searchsorted(d['days'],'2026-10-22'))
            assert d['days'][start]=='2026-10-22' and d['days'][-1]=='2026-12-18'
            parts=[('extension',start,n)]
        for tag,a,b in parts:
            for rule in ['prior','main','half','shrink','atr','trend','flat_or_up','no_chase','auction']:
                for guard in [True,False]:
                    for bp in [5,10]:
                        r,t,nav=simulate(d,p,a,b,rule,bp,guard,tag)
                        scores.append(r)
                        if bp==5 and guard:
                            print(tag,rule,r['n'],r['win_pct'],r['net'],r['max_dd_pct'],r['payoff'],r['halt'],flush=True)
                        if bp==5 and guard and rule in ('main','prior','no_chase','auction'):
                            trades.extend(dict(period=tag,rule=rule,guard=guard,**x) for x in t)
                        if bp==5 and guard and rule=='no_chase':
                            series.extend(dict(period=tag,date=day,nav=val) for day,val in nav)
        del d,p
    out.mkdir(parents=True,exist_ok=True)
    for k,z in [('report',scores),('trades',trades),('equity',series)]:save(out/(k+'.csv'),z)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ['panel','extension','out']:parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    run(args.panel,args.extension,args.out)
