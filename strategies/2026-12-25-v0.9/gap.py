"""2026-12-25 v0.9. Overnight changes of v0.8 signals, not simulated fills.
Input data: the verified v0.8 panel from qinglengfengbao and kinokokkaa.
"""
from pathlib import Path
import hashlib
import os
import sys
import numpy as np

def selection(base):
    # Run exactly the selection section, without modifying v0.8 study outputs.
    source=(base/'study.py').read_text(encoding='utf-8')
    if hashlib.sha256(source.encode()).hexdigest()!='219935ff7ffb46007616930231343405ba9e76f66a43cc5fae73a9c5b72f95d8':
        raise ValueError('Review the changed study first')
    old=Path.cwd()
    data={}
    try:
        os.chdir(base)
        exec(compile(source.split('def fee(')[0],'study-selection','exec'),data)
    finally:
        os.chdir(old)
    return data

def collect(data,group,start,end):
    gaps=[]
    missing=0
    for i in range(start,end-1):
        js=data['orders'][group][i]
        assert len(js)<=1
        for j in js:
            price=data['o'][i+1,j]
            prior=data['c'][i,j]
            if (data['status'][i+1,j]!=1 or data['fac'][i,j]!=data['fac'][i+1,j]
                or not data['good'][i+1,j] or not 0<price<np.inf or not 0<prior<np.inf):
                missing+=1
                continue
            gaps.append((price/prior-1)*100)
    a=np.array(gaps)
    if not len(a):
        raise ValueError('No valid pairs')
    return (len(a)+missing,missing,len(a),int(sum(a<-3-1e-7)),int(sum(a>1+1e-7)),
            round(float(a.min()),4),round(float(a.max()),4),round(float(np.median(a)),4),
            round(float(a.mean()),4),int(sum(a<0)),int(sum(a>0)))

if __name__=='__main__':
    base=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent.parent/'2026-12-25-v0.8'
    data=selection(base.resolve())
    days=data['days']
    cut=60+int(.7*(len(days)-60))
    assert str(days[cut])=='2025-03-31' and str(days[-1])=='2026-10-21'
    print('group,period,start,end,signals,excluded,pairs,below_minus3,above_plus1,min_pct,max_pct,median_pct,mean_pct,down,up')
    for group in ('low','platform'):
        for period,(start,end) in [('train',(60,cut)),('test',(cut,len(days)))]:
            print(group,period,days[start],days[end-1],*collect(data,group,start,end),sep=',')
