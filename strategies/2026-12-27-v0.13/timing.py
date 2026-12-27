"""2026-12-27 v0.13 · paired timing diagnostic. v0.8 frozen signals & unadjusted 1-min OHLCV."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import csv
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys

import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'2026-12-25-v0.8'
sys.path.insert(0,str(HERE.parent/'2026-12-25-v0.9'))
from gap import selection
sys.path.pop(0)
PIN='ba589a11534825044fe5a6b84838f50ba8d8d188'
URL='https://huggingface.co/datasets/neigezhu/china-a-share-1min-ohlcv/resolve/'+PIN+'/data/stock_1m/'
START,END='2025-03-31','2026-08-06'
LOT,BUDGET=100,15000


def signals(work):
    import shutil
    if not (work/'study.py').exists():
        shutil.copyfile(BASE/'study.py',work/'study.py')
    if sha256((work/'groups.txt').read_bytes()).hexdigest()!='c5b7b71e15453926c801f016ae06185901e4c69442fad7bacdc61a708f2d978e':
        raise ValueError('unexpected v0.8 groups')
    raw=selection(work)
    data={k:raw[k] for k in ('days','codes','c','h','l','o','fac','status','good')}
    days=list(data['days'])
    start,end=days.index(START),days.index(END)
    assert 60+int(.7*(len(days)-60))==start
    # S+1 late and S+2 early. S+3 common exit. Allow two additional exit attempts.
    pairs=[(i,int(j),name) for i in range(start,end-4) for name in ('low','platform')
           for j in raw['orders'][name][i]]
    assert len({i for i,_,_ in pairs})==len(pairs)>0
    return data,pairs


def retrieve(folder,k):
    exchange='SH' if k.startswith('6') else 'SZ'
    path=folder/(k+'.parquet')
    if not path.exists():
        tmp=path.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--max-time','120','--retry','2',URL+exchange+'/'+path.name,'-o',str(tmp)],check=True)
        tmp.replace(path)
    digest=sha256(path.read_bytes()).hexdigest()
    print(k,digest[:12],flush=True)
    return digest


def read_bars(path,k):
    src=pd.read_parquet(path,filters=[('timestamp','>=',pd.Timestamp(START)),('timestamp','<',pd.Timestamp(END)+pd.Timedelta(days=1))])
    ts=src.timestamp
    if (src.empty or not ts.is_monotonic_increasing or ts.duplicated().any() or ts.dt.tz is not None
            or not (src.symbol==k).all() or not (src.exchange==('SH' if k.startswith('6') else 'SZ')).all()):
        raise ValueError('invalid instrument or time order '+k)
    bars=src[(ts.dt.hour*100+ts.dt.minute).isin([930,945,946,1450,1451,1500])&(ts.dt.second==0)]
    return {r.timestamp.strftime('%Y-%m-%d %H:%M'):r for r in bars.itertuples()}


def trade_value(price,bp,sell=False):
    gross=LOT*price*(1+(-1 if sell else 1)*bp/10000)
    fees=max(5,gross*.00025)+gross*(.00001+.0005*sell)
    return gross-fees if sell else gross+fees


def mark(data,j,day,bars,early,sell):
    k=data['codes'][j]
    when=data['days'][day]+' '
    if data['status'][day,j]!=1 or not data['good'][day,j]:
        return 0,'status'
    if data['fac'][day,j]!=data['fac'][day-1,j]:
        return 0,'adjustment'
    # Decision at the stated minute. Fill proxy uses the following bar, never that minute's close.
    # Cross-vendor integrity check only, not a threshold or signal. Abort on disagreement.
    start,end=bars.get(when+'09:30'),bars.get(when+'15:00')
    if not start or not end or abs(start.open-data['o'][day,j])>.011 or abs(end.close-data['c'][day,j])>.011:
        raise ValueError('daily/minute mismatch '+k+' '+when+' '+str((start and start.open,end and end.close,data['o'][day,j],data['c'][day,j])))
    before,bar=(bars.get(when+t) for t in (('09:45','09:46') if early else ('14:50','14:51')))
    if before is None or bar is None:
        return 0,'missing'
    for b in (before,bar):
        if (not all(math.isfinite(v) and v>0 for v in (b.open,b.close,b.high,b.low,b.volume,b.turnover))
                or not 0<b.low<=min(b.open,b.close)<=max(b.open,b.close)<=b.high
                or b.low<data['l'][day,j]-.011 or b.high>data['h'][day,j]+.011):
            return 0,'unverified'
    if (not sell and before.volume<10000) or bar.volume<LOT:
        return 0,'thin'
    ref=data['c'][day-1,j]
    if not 0<ref<math.inf:
        return 0,'reference'
    pct=20 if k.startswith('30') else 10
    floor=(round(ref*100)*(100-pct)+50)//100/100
    cap=(round(ref*100)*(100+pct)+50)//100/100
    if (not sell and bar.open>=cap-.001) or bar.open<=floor+.001:
        return 0,'limit'
    return bar.open,''


def trial(data,i,j,bars,early,bp):
    day=i+1+int(early)
    row=dict(buy_day=day,reason='',buy=None,exit_day=None,exit_price=None,net=None)
    if not np.all(data['fac'][i:day+1,j]==data['fac'][i,j]):
        return dict(row,reason='adjustment')
    px,why=mark(data,j,day,bars,early,False)
    if why:return dict(row,reason=why)
    cost=trade_value(px,bp)
    if cost>3000:return dict(row,reason='budget')
    for x in range(i+3,i+6):
        if not np.all(data['fac'][day:x+1,j]==data['fac'][day,j]):
            raise ValueError('Unresolved corporate action on open lot')
        out,why=mark(data,j,x,bars,False,True)
        if why in ('limit','status','thin'):continue
        if why:raise ValueError('Unverified exit '+why)
        return dict(row,buy=px,exit_day=x,exit_price=out,net=round(trade_value(out,bp,True)-cost,2))
    raise ValueError('Unresolved exit, cannot report a closed result')


def metrics(data,all_rows,bp):
    rows=[r for r in all_rows if not r['reason']]
    if not rows:raise ValueError('no valid entries')
    pnl=[r['net'] for r in rows]
    pos=[v for v in pnl if v>0]
    neg=[v for v in pnl if v<0]
    peak=BUDGET
    dd=0
    # Include open marks and commissions, use no future sales to finance entries.
    for i in range(min(r['buy_day'] for r in rows),max(r['exit_day'] for r in rows)+1):
        active=[r for r in rows if r['buy_day']<=i<=r['exit_day']]
        cash=BUDGET+sum(r['net'] for r in rows if r['exit_day']<i)-sum(trade_value(r['buy'],bp) for r in active)
        if cash<0 or len(active)>3 or len({x['code'] for x in active})!=len(active):
            raise ValueError('portfolio limits breached, replay required')
        nav=BUDGET+sum(r['net'] for r in rows if r['exit_day']<=i)
        for r in active:
            if r['exit_day']>i:
                close=data['c'][i,r['j']]
                if not 0<close<math.inf:raise ValueError('missing daily mark')
                nav+=LOT*close-trade_value(r['buy'],bp)
        peak=max(peak,nav)
        dd=max(dd,1-nav/peak)
    return dict(n=len(rows),net=round(sum(pnl),2),ret=round(sum(pnl)/BUDGET,6),dd=round(dd,6),
                wins=len(pos),wr=round(len(pos)/len(rows),6),pl=round(-statistics.mean(pos)/statistics.mean(neg),4) if pos and neg else None,
                ex_best=round(sum(pnl)-max(pnl),2),late=sum(r['exit_day']>r['i']+3 for r in rows))


def main(work,download):
    d,pairs=signals(work)
    codes=sorted(set(str(d['codes'][j]) for i,j,m in pairs))
    print(len(pairs),'signals,',len(codes),'instruments',flush=True)
    folder=work/'minute'
    folder.mkdir(exist_ok=True)
    if download:
        with ThreadPoolExecutor(4) as ex:
            hashes=dict(zip(codes,ex.map(lambda k:retrieve(folder,k),codes)))
        (work/'minute.sha256').write_text(''.join(v+'  '+k+'.parquet\n' for k,v in hashes.items()))
    manifest=HERE/'minute.sha256'
    if not manifest.exists():manifest=work/'minute.sha256'
    expected={line.split()[1]:line.split()[0] for line in manifest.read_text().splitlines()}
    samples={}
    for k in codes:
        p=folder/(k+'.parquet')
        if expected[p.name]!=sha256(p.read_bytes()).hexdigest():raise ValueError('minute digest '+k)
        samples[k]=read_bars(p,k)
    results=[]
    records=[]
    for bp in (5,10):
        sides=[[],[]]
        for i,j,model in pairs:
            k=str(d['codes'][j])
            for early in (0,1):
                # No averaging down or replacement with proceeds expected later in the day.
                busy=[x for x in sides[early] if x['exit_day'] and x['exit_day']>=i+1+early]
                if len(busy)>=3 or any(x['code']==k for x in busy):
                    r=dict(buy_day=i+1+early,buy=None,exit_day=None,exit_price=None,net=None,reason='held_or_full')
                else:
                    r=trial(d,i,j,samples[k],early,bp)
                sides[early].append(dict(r,i=i,j=j,code=k,model=model))
                records.append(dict(signal=d['days'][i],code=k,model=model,bp=bp,clock='09:45' if early else '14:50',
                                    **dict(r,buy_day=d['days'][r['buy_day']],exit_day=d['days'][r['exit_day']] if r['exit_day'] else '')))
        for group in ('all','low','platform'):
            a,b=([r for r in side if group=='all' or r['model']==group] for side in sides)
            assert all(x['i']==y['i'] for x,y in zip(a,b))
            delta=[round(x['net']-y['net'],2) for x,y in zip(a,b) if not x['reason'] and not y['reason']]
            common=[(x,y) for x,y in zip(a,b) if not x['reason'] and not y['reason']]
            results.append(dict(pairedLate=metrics(d,[x for x,y in common],bp),pairedEarly=metrics(d,[y for x,y in common],bp),bp=bp,group=group,total=len(a),paired=len(delta),lateBetter=sum(v>0 for v in delta),
                                earlyBetter=sum(v<0 for v in delta),delta=round(sum(delta),2),median=round(statistics.median(delta),2),
                                noTopDelta=round(sum(delta)-max(delta),2),
                                late=metrics(d,a,bp),early=metrics(d,b,bp)))
    with (work/'timing.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=records[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)
    summary=json.dumps(dict(start=START,end=END,rows=results),indent=2,allow_nan=False)
    (work/'timing.json').write_text(summary+'\n')
    print(summary)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('work',type=Path,help='Directory with v0.7 panel.npz and v0.8 groups.txt')
    arg.add_argument('--download',action='store_true')
    opt=arg.parse_args()
    main(opt.work.resolve(),opt.download)
