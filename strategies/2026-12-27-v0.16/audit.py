"""v0.16 diagnostics. Overlapping windows and fixed-book costs are not new samples."""
from pathlib import Path
import sys
import pandas as pd
from research import Research,check,replay,PERIODS,old

MODELS=('value','both','rank_guard','history','history_three')


def cashflow(m,trade,bp):
    slip=bp/10000
    data=m.series(trade['code'],'factor')
    buy,sell=[int(m.days.searchsorted(trade[k])) for k in ('entry','exit')]
    amount=trade['buy']*trade['qty']*(1+slip)
    gross=trade['sell']*trade['qty']*(1-slip)*float(data[sell])/float(data[buy])
    return gross-old.cost(gross,trade['exit'],True)-amount-old.cost(amount,trade['entry'])


def audit(m,out):
    windows=[]
    fixed=[]
    for y in range(2014,2022):
        key='rolling_'+str(y)
        PERIODS[key]=(y,y+5)
        try:
            for model in MODELS:
                curve,ts,open_keys=replay(m,model,key,mark_open=True)
                d0,d1=(pd.Timestamp(str(m.days[m.june[yr]])) for yr in (y,y+5))
                windows.append(dict(start=y,end=y+5,model=model,stuck='|'.join(open_keys),
                    cagr_pct=100*((curve[-1]/curve[0])**(365.25/(d1-d0).days)-1),
                    dd_pct=100*old.drawdown(curve)))
                if y!=2021:continue
                _,rerun,_,_=replay(m,model,key,bp=10)
                if any(abs(cashflow(m,t,5)-t['net'])>1e-6 for t in ts):
                    raise ValueError('cashflow mismatch')
                ids=lambda trades:{(t['entry'],t['code']) for t in trades}
                fixed.append(dict(model=model,n=len(ts),replaced=len(ids(ts)-ids(rerun)),
                    original_net=sum(t['net'] for t in ts),
                    fixed_net=sum(cashflow(m,t,10) for t in ts),
                    reselected_net=sum(t['net'] for t in rerun)))
        finally:
            del PERIODS[key]
    for name,rows in [('rolling',windows),('slippage',fixed)]:
        pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False,float_format='%.5f')


if __name__=='__main__':
    root,out=map(Path,sys.argv[1:])
    check(root)
    m=Research(root)
    m.prepare(6)
    audit(m,out)
