"""v0.19 • 2026-12-28 • 独立研究，不接实盘。Python 3.10+"""
from rules import *
import csv, gzip, hashlib
from pathlib import Path
from collections import defaultdict, Counter
START=15000
def source(k,n):
    p=Path('raw')/f'{k}.{n}.gz'
    if not p.exists():return []
    blob=gzip.decompress(p.read_bytes())
    assert hashlib.sha256(blob).hexdigest()==hashes[k,str(n)],p
    return rp_json.loads(blob)

def charge(x,sell,day):
    return max(5,x*.00025)+x*(.00002 if day<'2022-04-29' else .00001)+(x*(.001 if day<'2023-08-28' else .0005) if sell else 0)

def resolve(b,basis,age,prev,forced):
    if not b:return None
    floor=int(prev*90+.5000001)/100
    if forced:return (b.o,'延卖') if b.o>floor else None
    stop=round(basis*.97,2)
    target=round(basis*1.06,2)
    if b.o>=target:return (b.o,'高开')
    if b.l<=stop:
        px=min(b.o,stop)
        return (px,'止损') if px>floor else None
    if b.h>=target:return target,'止盈'
    if age>=5:return (b.c,'到期') if b.c>floor else None
    return False

def run(period,mode,days,slip):
    cash=peak=START
    dd=0
    held=None
    log=[]
    rejects=Counter()
    for i,d in enumerate(days):
        offers=sorted(signals[mode][d])
        if offers:rejects['信号']+=len(offers)
        if held:
            b=tape[held].get(d)
            out=resolve(b,entry,i-start+1,mark,forced)
            if b:mark=b.c
            if out is None:
                if forced or i-start+1>=5 or b:
                    forced=True
                    rejects['延卖日']+=1
            elif out:
                px,why=out
                proceeds=qty*px*(1-slip/1e4)
                net=proceeds-charge(proceeds,True,d)
                cash+=net
                log.append([period,mode,slip,held,stamp,days[start],d,i-start+1,entry,qty,px,why,round(net-cost,3)])
                held=None
        elif offers and i+4<len(days):
            stamp,k,ref,op=offers[0]
            prev=tape[k][cal[pos[d]-1]].c
            if not op or not rp_entry_ok(op,ref) or not (int(prev*90+.5000001)/100<op<int(prev*110+.5000001)/100):
                rejects['跳空停牌或限价']+=1
            else:
                entry=op*(1+slip/1e4)
                qty=int(cash/(100*entry))*100
                while qty>0 and qty*entry+charge(qty*entry,False,d)>cash:qty-=100
                if qty:
                    held=k
                    forced=False
                    mark=tape[k][d].c
                    start=i
                    cost=qty*entry+charge(qty*entry,False,d)
                    cash-=cost
                else:rejects['资金不足']+=1
        equity=cash+(qty*mark if held else 0)
        peak=max(peak,equity)
        dd=min(dd,equity/peak-1)
    gains=[r[-1] for r in log if r[-1]>0]
    losses=[-r[-1] for r in log if r[-1]<0]
    total=len(log)
    return [period,mode,slip,days[0],days[-1],rejects['信号'],total,
        round(100*len(gains)/total,2) if total else '-',
        round(sum(gains)*len(losses)/(sum(losses)*len(gains)),2) if gains and losses else '-',
        round(equity-START,2),round(100*(equity/START-1),2),round(dd*100,2),rejects['跳空停牌或限价'],
        rejects['资金不足'],rejects['延卖日'],int(bool(held))],log

def generate(k):
    raw=source(k,240)
    if not raw:return
    hist=rp_parse(raw)
    t=tape[k]={b.t:b for b in hist}
    setups=set()
    for j in range(23,len(cal)-1):
        d=cal[j]
        if not all(x in t for x in cal[j-23:j+1]):continue
        audit['合格日线窗口']+=1
        if rp_daily([t[x] for x in cal[j-23:j+1]]):
            day=cal[j+1]
            setups.add(day)
            signals['日线'][day].append((d+' 15:00',k,t[d].c,t[day].o if day in t else None))
    groups=defaultdict(list)
    for r in source(k,5):groups[r['day'][:10]].append(r)
    for d in small:
        if cal[pos[d]-1] not in t:continue
        try:bs=rp_parse(groups[d],True)
        except ValueError:bs=[]
        if len(bs)!=48 or [b.t[11:] for b in bs]!=RP_ENDS or d not in t or abs(bs[-1].c-t[d].c)>.011:
            audit['整日缺失或核对失败']+=1
            continue
        audit['完整分钟日']+=1
        sig=rp_minute(bs)
        if not sig:continue
        i=sig['idx']
        if i>45 or i in (22,23):continue
        # Leave one full bar for server capture and manual reaction.
        offer=(bs[i].t,k,bs[i].c,bs[i+2].o)
        signals['分时'][d].append(offer)
        if d in setups:signals['组合'][d].append(offer)
def write(name,cols,rows):
    with open(name,'w',encoding='utf-8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(cols.split())
        w.writerows(rows)
if __name__=='__main__':
    hashes={(k,n):h for k,n,_,_,_,h in csv.reader(open('manifest.csv'))}
    cal=[r.t for r in rp_parse(source('510300',240)) if r.t<='2026-12-28']
    assert cal[-1]=='2026-12-28' and cal[0]<'2019-01-01'
    pos={d:i for i,d in enumerate(cal)}
    small=[d for d in cal if d>='2026-11-02']
    signals={m:defaultdict(list) for m in ('日线','分时','组合')}
    tape={}
    audit=Counter()
    for code in RP_CODES:generate(code)
    print(len(tape),len(small),audit)
    summary=[]
    trades=[]
    for label,dates in [('长训练',[d for d in cal if '2019-01-01'<=d<'2025-01-01']),
            ('长留出',[d for d in cal if d>='2025-01-01']),
            ('短训练',[d for d in small if d<'2026-12-01']),('短留出',[d for d in small if d>='2026-12-01']),
            ('短全段',small)]:
        for m in signals:
            if label.startswith('长') and m!='日线':continue
            for bp in (5,10):
                brief,log=run(label,m,dates,bp)
                summary.append(brief)
                trades.extend(log)
                if bp==5:print(*brief)
    write('results.csv','区间 模型 单边基点 开始 结束 个股信号数 平仓 胜率% 盈亏比 净损益元 收益% 最大回撤% 拒绝入场 资金不足 延卖日 未平',summary)
    write('trades.csv','区间 模型 单边基点 代码 触发日时 入场日 卖出日 持有天数 含滑点入场 股数 卖出基价 原因 扣费损益元',trades)
