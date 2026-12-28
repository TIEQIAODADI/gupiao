"""2026-12-28. Verify archived simulation group counts and P&L from both studies."""
import csv
from pathlib import Path
from collections import defaultdict

def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)

def reconcile(name,keys,count,net,trade):
    path=Path(__file__).parent/name
    def key(row):
        return tuple(row[k] for k in keys)
    logs=defaultdict(list)
    for row in rows(path/'trades.csv'):
        logs[key(row)].append(float(row[trade]))
    equity={key(r) for r in rows(path/'equity.csv')}
    seen=set()
    for row in rows(path/'summary.csv'):
        k=key(row)
        pnl=logs.get(k,[])
        if k in seen or len(pnl)!=int(row[count]) or abs(sum(pnl)-float(row[net]))>.01:
            raise ValueError((name,k,len(pnl),row[count],sum(pnl),row[net]))
        seen.add(k)
    if set(logs)-seen or equity!=seen:
        raise ValueError('Mismatching groups',name,seen^equity,set(logs)-seen)
    print(name,len(seen),'scenarios;',sum(map(len,logs.values())),'simulation rows verified')

if __name__=='__main__':
    reconcile('2026-12-25-boll-rsi-v1.1',['period','group','bp'],'n','net','net')
    reconcile('2026-12-25-etf-v1.0',['策略','时段','单边滑点bp','最低佣金','情景'],'笔数','净元','净元')
