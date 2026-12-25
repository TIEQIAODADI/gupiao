# v0.9 | 2026-12-25 | trading session review, informational only.
import re
from urllib.request import Request, urlopen

SECTOR_CODES=('BK0475','BK0473','BK0474','BK1033','BK1036','BK0459','BK0481','BK0420')
def flow_row(raw,code,days,close=None):
    if not isinstance(raw,dict) or not isinstance(raw.get('data'),dict):return None
    d=raw['data']
    if not isinstance(d.get('klines'),list) or not all(isinstance(r,str) for r in d['klines']):return None
    if str(d.get('code'))!=code or not isinstance(d.get('name'),str) or not d['name'].strip():return None
    rows=[r.split(',') for r in d.get('klines',[])][-5:]
    if len(days)!=5 or [r[0] for r in rows]!=days or len(set(days))!=5:return None
    try:
        vals=[float(r[1]) for r in rows]
        for v,r in zip(vals,rows):
            large,huge=float(r[4]),float(r[5])
            if not all(math.isfinite(a) for a in (v,large,huge)) or abs(large+huge-v)>max(10,abs(v)*.001):return None
        ratio=float(rows[-1][6]);px=float(rows[-1][11])
        if not (0<px<1e9 and -100<=ratio<=100) or (close is not None and abs(close-px)>.001):return None
        if all(x==0 for x in vals) or ratio*vals[-1]<0 or not math.isfinite(sum(vals)):return None
        return dict(code=code,name=d['name'][:22],day=days[-1],net=round(vals[-1],2),
                    net5=round(sum(vals),2),positive=sum(v>0 for v in vals),ratio=ratio)
    except (ValueError,IndexError,TypeError):return None
def money_feed(code,days,close=None):
    if not re.fullmatch(r'(BK[0-9]{4}|[0-9]{6})',code):return None
    zone='90' if code.startswith('BK') else ('1' if code.startswith('6') else '0')
    base='https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get'
    url=base+'?lmt=5&klt=101&fields1=f1,f2,f3,f7&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63&secid='+zone+'.'+code
    try:
        r=Request(url,headers={'User-Agent':'Mozilla/5.0','Referer':'https://data.eastmoney.com/'})
        with urlopen(r,timeout=5) as f:payload=json.loads(f.read(500000))
        return flow_row(payload,code,days,close)
    except Exception:return None

def turnover(pool,qs):
    # Turnover on rising stocks is NOT a net fund flow.
    data=defaultdict(list)
    for k,q in qs.items():
        if pool.get(k):data[pool[k]].append(q)
    groups=[]
    for name,rows in data.items():
        if len(rows)<10:continue
        total=sum(x['amount'] for x in rows)
        if total<=0:continue
        groups.append(dict(name=name,n=len(rows),amount=total,
            share=sum(x['amount'] for x in rows if x['d']>0)/total,
            change=st.fmean(x['d'] for x in rows)))
    return sorted(groups,key=lambda x:-x['amount'])[:6]

def decision(w,flow):
    if not w:return {'label':'无观察股','note':'没有通过日线条件的标的。'}
    if not flow or flow['code']!=w['code']:
        return {'label':'资金待核实','note':'缺少同日资金记录，保留形态模拟，不提升优先级。'}
    if flow['net']<0 and flow['net5']<0:
        return {'label':'降低优先级','note':'当日和近五日主力估算均为净流出。次日仅跟踪是否修复。'}
    if flow['net']>0 and flow['net5']>0:
        return {'label':'重点复核','note':'当日和近五日主力估算均为净流入。次日仍须通过开盘复核。'}
    return {'label':'继续观察','note':'当日与五日资金方向未同时转强，暂不提高优先级。'}

def compare_themes(prior,current,qs,benchmark):
    checks=[]
    for group in prior[:2]:
        members=group.get('members',[])
        ds=[qs[c]['d'] for c in members if c in qs]
        live=next((t for t in current if t['name']==group['name']),None)
        if not live or len(ds)<2 or len(ds)<len(members)*.8:
            checks.append(dict(name=group['name'],label='证据不足',note='当前题材榜或昨日样本覆盖不足。'));continue
        new=len(set(live['members'])-set(members))
        breadth=sum(r>0 for r in ds)/len(ds)
        lead=st.fmean(ds)-benchmark
        ok=live['free']>=2 and new>0 and breadth>.5 and lead>0
        checks.append(dict(name=group['name'],label='延续' if ok else '未确认',
          note='非一字 %d 家，新增涨停 %d 家。昨日涨停样本上涨 %.0f%%，相对沪深300ETF %+.2f 个百分点。'%(live['free'],new,breadth*100,lead*100)))
    return checks

def review_watch(seed,qs,ctx,day,prev,tm,halt):
    # Neither a live order nor the opening trade used by the independent backtest.
    def result(label,why,**more):return dict(label=label,note=why,**more)
    if halt:return result('暂停','风险保护已触发。')
    if not seed or seed['day']!=prev or nextday(prev)!=day:
        return result('无有效交接','缺少上一交易日收盘记录，不能用今日行情推算昨日信号。')
    if tm<'09:45':return result('等待开盘确认','09:45 后核对当日行情。')
    if tm>='15:00':return result('复核结束','等待收盘扫描生成下一交易日观察。')
    if tm>'11:30' and tm<'13:00':return result('午间休市','午后重新核对。')
    bench=qs.get('510300')
    if not bench:return result('待核实','基准行情缺失。')
    def current(item):
        t=item.get('stamp','')
        if len(t)!=14 or t[:8]!=fmt(day):return False
        minutes=int(tm[:2])*60+int(tm[3:])-int(t[8:10])*60-int(t[10:12])
        return -1<=minutes<=3 and t[8:12]>=('1445' if tm>='14:45' else '0945')
    if not current(bench):return result('待核实','基准行情尚未更新至复核时段。')
    topics=compare_themes(seed['groups'],ctx.get('_topics',[]),qs,bench['d'])
    w=seed['watch']
    if not w:return result('没有待复核个股','昨日无有效观察标的。',topics=topics)
    k=w['code'];q=qs.get(k)
    if not q or not current(q) or not safe(q) or abs(q['prev']-seed['close'])>.001:
        return result('暂停复核','个股行情缺失或延迟、风险标识或昨收不一致。',topics=topics)
    ident={'name':q['name'],'code':k,'topics':topics,'prior':seed['day'],'stamp':q['stamp'][8:10]+':'+q['stamp'][10:12]}
    gap=q['op']/q['prev']-1
    if gap<-.03000001 or gap>.01000001:
        return result('取消观察','开盘跳空超出 −3% 至 +1% 的模拟区间。',**ident)
    if not q.get('volume'):return result('待核实','成交量缺失。',**ident)
    avg=q['amount']/(q['volume']*100)
    if not q['lo']-.02<=avg<=q['hi']+.02:return result('待核实','成交均价与日内范围不一致。',**ident)
    if q['hi']<=q['lo']:return result('取消观察','一字行情无法核实成交。',**ident)
    if q['price']<q['op'] or q['price']<avg or q['d']<=bench['d']:
        return result('转弱','股价未同时守住开盘价、日内成交均价并跑赢沪深300ETF。',**ident)
    if q['d']>.03:return result('不追价','日内涨幅超过 3%，取消本次重点跟踪。',**ident)
    if ctx['breadth']<.3 or (w['model']=='platform' and w['sector'] not in ctx['top']):
        return result('继续等待','市场上涨占比不足 30%，或平台回踩对应行业未继续领先。',**ident)
    if tm>='14:45':return result('尾盘复核','价格仍有相对强度，只记录收盘前状态，不提前使用收盘选股结果。',**ident)
    if not seed.get('flow') or seed['flow']['code']!=k or seed['flow']['day']!=prev or seed['flow']['net']<=0 or seed['flow']['net5']<=0:
        return result('价格修复','价格条件满足，昨日资金仍缺少同向确认。仅模拟观察。',**ident)
    return result('延续观察','价格、资金和市场条件均满足研究阈值，请人工核查公告和交易风险。',**ident)

def review_layer(desk,day,dates,ctx,qs,topics,at,closed):
    # Dates and snapshots are checked by the caller. Retain no account information.
    obj=dict(turnover=turnover(desk.pool,qs),funds=[],stock=None,board_count=len(SECTOR_CODES))
    if not closed:
        obj['live']=review_watch(desk.seed,qs,dict(ctx,_topics=topics),day,dates[-2],at.strftime('%H:%M'),desk.paper.public()['stop'])
        return obj
    if desk.flows.get('day')!=day:desk.flows={'day':day}
    def update(c):
        if c not in desk.flows:
            item=money_feed(c,dates[-5:])
            if item:desk.flows[c]=item
    with futures.ThreadPoolExecutor(2) as ex:list(ex.map(update,SECTOR_CODES))
    obj['funds']=sorted([desk.flows[c] for c in SECTOR_CODES if c in desk.flows],key=lambda x:-x['net'])
    return obj

def handoff(desk,layer,day,dates,qs,topics,pick):
    row=None;close=None
    if pick:
        code=pick['code'];q=qs.get(code)
        if q:
            close=q['price'];row=desk.flows.get(code)
            if row and row.get('_close')!=close:row=None
            if not row:
                row=money_feed(code,dates[-5:],close)
                if row:desk.flows[code]=dict(row,_close=close)
    if row:row={k:v for k,v in row.items() if not k.startswith('_')}
    layer['stock']=row
    layer['assessment']=decision(pick,row)
    prior=desk.seed
    groups=[g for g in topics if g['free']>=2][:2]
    if not groups and prior and prior['day']==day:groups=prior['groups']
    desk.seed=dict(day=day,watch=pick if close else None,close=close,flow=row,groups=groups)
