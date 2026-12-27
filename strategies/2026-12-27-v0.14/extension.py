"""2026-12-27 v0.14. Prepare only the dated extension and its warm-up. No imputation of bars."""
import argparse, hashlib, subprocess
from pathlib import Path
import pandas as pd
import numpy as np

REV='7943d4c4460117f7e6e933384e286b5e52c88afa'
SOURCE='https://huggingface.co/datasets/CryUshio/ashare-market-base/resolve/'+REV+'/base/'
HASH={
    'daily':'142e60895eb54d3788251199beec0e7dbbea3673650c42760587d0f0a677bf72',
    'valuation':'1b4ac2652d58700eb3ead49218ee0df805fbb674ad8d9e1df4dd88429b0b9270',
    'index_daily':'a01e601e061ae2c68547fe2e3070463075ef3eaa8907a55771982b0a2f48c09f',
    'adj_factor':'021a6c8ae9f044881f8ff0f70bad4a3f6464f23d04fc3df7aadae55963ef08b8',
}

def prepare(folder, out):
    folder.mkdir(parents=True,exist_ok=True)
    files={k:folder/(k+'.parquet') for k in HASH}
    for k,p in files.items():
        if not p.exists():
            subprocess.run(['curl','-fsSL','--retry','2',SOURCE+p.name,'-o',str(p)],check=True)
        with p.open('rb') as src:
            if hashlib.file_digest(src,'sha256').hexdigest()!=HASH[k]:
                raise ValueError('unexpected input '+k)
    idx=pd.read_parquet(files['index_daily']).query("index_code=='000300'").set_index('date').close.sort_index().loc['2026-06-01':'2026-12-18']
    dates=idx.index
    assert dates.is_unique and str(dates[-1].date())=='2026-12-18'
    flt=[('date','>=',dates[0]),('date','<=',dates[-1])]
    bars=pd.read_parquet(files['daily'],filters=flt)
    state=pd.read_parquet(files['valuation'],filters=flt,columns=['date','stock_code','is_st'])
    bars=bars.merge(state,on=['date','stock_code'],how='left',validate='one_to_one')
    codes=pd.Index(sorted(k for k in bars.stock_code.unique() if k.startswith(('00','30','60','68'))))
    bars=bars[bars.stock_code.isin(codes)]
    assert bars.date.isin(dates).all()
    def col(name):
        return bars.pivot(index='date',columns='stock_code',values=name).reindex(index=dates,columns=codes).to_numpy(dtype=float)
    data={k:col(n) for k,n in zip('ohlc',['open','high','low','close'])}
    for k in data:data[k]=data[k].round(2)
    a=pd.read_parquet(files['adj_factor'])
    a.ex_date=pd.to_datetime(a.ex_date)
    fac=a.pivot(index='ex_date',columns='stock_code',values='back_factor').reindex(columns=codes).ffill().reindex(dates,method='ffill').to_numpy()
    o,h,l,c=[data[k] for k in 'ohlc']
    amt=col('amount');vol=col('volume')
    good=(amt>0)&(vol>0)&(l>0)&(l<=np.minimum(o,c))&(h>=np.maximum(o,c))&(fac>0)
    flags=col('is_st')
    status=np.where(~np.isfinite(flags),0,np.where(flags==1,3,1))
    assert (status==1).sum(1).min()>3500
    np.savez(out,**data,days=dates.strftime('%Y-%m-%d').to_numpy(str),codes=codes.to_numpy(str),
             good=good,amount=amt,volume=vol,status=status,fac=fac,idx=idx.values)
    print('extension',len(dates),len(codes),int(good.sum()),'unknown status',int((good&(status==0)).sum()))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    prepare(args.folder,args.out)
