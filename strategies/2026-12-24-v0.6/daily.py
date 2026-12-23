# 2026-12-24 v0.6 | TradingDesk daily review. No order interface.
import datetime as dt
import math
import re

VERSION='2026-12-24.6'
CN=dt.timezone(dt.timedelta(hours=8))

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)

def charges(value, sale=False, slip=.0005):
    return round(max(5,value*.00025)+value*(.00001+.0005*sale)+value*slip,2)

def size_plan(close, assets, cash, slip=.0005):
    """Prices in fen; risk includes both legs. A gap can exceed this amount."""
    if not all(finite(v) and v>0 for v in (close,assets,cash)):
        return None
    price=round(close*100)*99//100
    if price<1:return None
    limit=min(3000,assets*.2,cash)
    stop=price*96//100
    target=(price*104+99)//100
    for lots in range(int(limit//price),0,-1):
        cost=price*lots+charges(price*lots,False,slip)
        loss=round(cost-stop*lots+charges(stop*lots,True,slip),2)
        gain=round(target*lots-charges(target*lots,True,slip)-cost,2)
        if cost<=limit and loss<=min(150,assets*.01) and gain>0:
            return dict(limit=price/100,stop=stop/100,target=target/100,shares=lots*100,
                        cost=round(cost,2),loss=loss,gain=gain)
    return None

def daily_review(data, now=None):
    now=(now or dt.datetime.now(CN)).astimezone(CN)
    d=now.date();today=d.isoformat(); hm=now.strftime('%H%M')
    result=dict(version=VERSION,status='wait',reason='数据暂不完整，暂停筛选。',candidate=None,
                checked_at=now.strftime('%Y-%m-%d %H:%M:%S'))
    def halt(reason,status='wait'):
        result.update(status=status,reason=reason)
        return result
    try:
        leader=data['meta']['leader']
        stamp=dt.datetime.strptime(data['ts'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=CN)
        if not -30<=(now-stamp).total_seconds()<=720 or leader.get('note'):
            return halt('收盘扫描更新中或快照过期。')
        day=dt.date.fromisoformat(leader['day'])
        prev=dt.date.fromisoformat(leader['previous'])
        until=dt.date.fromisoformat(leader['until'])
        nxt=day+dt.timedelta(days=1)
        while nxt.weekday()>4:nxt+=dt.timedelta(days=1)
        if not (prev<day<=d<=until and nxt==until and day.weekday()<5 and prev.weekday()<5):
            return halt('计划日期无效或已过期，等待新的收盘数据。')
        if d==day and hm<'1540' or d==until and hm>='1500':
            return halt('当日计划已结束，15:40 后等待新一轮收盘扫描。')
        if data['sentiment'].get('date') not in ({day.isoformat(),today} if d==until else {day.isoformat()}):
            return halt('行情与行业扫描日期不一致。')
        if leader['industries']<48 or leader['universe']<2250:
            return halt('有效行业或股票覆盖不足。')
        result.update(day=day.isoformat(),until=until.isoformat(),universe=leader['universe'],
                      industries=leader['industries'],fresh=leader['fresh'])
        b=leader.get('daily6')
        if not b:
            if day.isoformat()>='2026-12-24':return halt('新模拟记录尚未建立，暂停候选。')
            b=init_forward(day.isoformat())
        if b['day']!=leader['day'] or b.get('error'):
            return halt('当日模拟记录未对齐。')
        result['paper']=metrics(b)
        if b['blocked'] or b['dd']>=.05:
            return halt('模拟组回撤达到 5% 或交易数据异常，已停止新候选。','pause')
        if b['position']:
            pos=b['position']
            result['position']={k:pos[k] for k in ('code','age','qty','pending')}
            return halt('模拟持仓尚未退出，暂停新候选。','pause')
        h=data['holdings'];t=data['trades']
        if not (isinstance(h['items'],list) and isinstance(t['items'],list) and
                all(finite(x) for x in (h['total_assets'],h['cash'],h['position_pct'],t['open'])) and
                h['total_assets']>0 and 0<=h['cash']<=h['total_assets']+.01):
            return halt('账户信息不完整。')
        if h['items'] or h['position_pct']!=0 or t['open']:
            return halt('记录持仓或同策略模拟持仓尚未结束，暂停新候选。','pause')
        if len(t['items'])!=t['total'] or t['total']!=t['closed']:
            return halt('交易记录未对齐。')
        if any(dt.date.fromisoformat(r['sell_date'])>=until for r in t['items']):
            return halt('目标日已有卖出记录，避免同日再开仓。','pause')
        c=leader['confirmed']
        if not c:
            return halt('没有上一交易日的合格龙头可确认。' if not leader['prior'] else
                        '原行业未延续强势，或个股次日未通过确认。','empty')
        prior=leader['prior']
        if not (prior and c['code']==prior['code'] and c['sector']==prior['sector']
                and c['day']==prior['day']==prev.isoformat() and c['close']==prior['close']
                and re.fullmatch(r'(000|001|002|003|600|601|603|605)\d{3}',c['code'])
                and c['name'] and not re.search('ST|退|XD|XR|DR',c['name'],re.I)
                and all(finite(c[x]) for x in ('score','close','confirm_close','limit'))
                and 0<=c['score']<=100 and 0<round(c['close']*100)*100<=round(c['confirm_close']*100)*100<=round(c['close']*100)*105):
            return halt('确认链或风险标识不完整，取消本次计划。')
        if not b.get('risk_on') or data.get('regime',{}).get('allow_momentum') is not True:
            return halt('市场强度开关未通过。','pause')
        plan=size_plan(c['confirm_close'],h['total_assets'],h['cash'])
        if not plan:return halt('计入费用或计划亏损后不足一手，不替补。','empty')
        if plan['limit']!=c['limit']:return halt('限价与收盘确认记录不一致。')
        recorded=b.get('signal')
        if not recorded or recorded['code']!=c['code'] or recorded['until']!=leader['until'] or recorded['limit']!=round(plan['limit']*100):
            return halt('未通过当日模拟额度与信号一致性核验。','pause')
        if d==until and hm>='0925':
            q=leader.get('quote') or {}
            tick=dt.datetime.strptime(q.get('time',''),'%Y%m%d%H%M%S').replace(tzinfo=CN)
            if tick.date()!=d or not 0<=(now-tick).total_seconds()<=180 or not finite(q['price']) or q['price']<=0:
                return halt('盘中报价未更新或停牌，暂停展示候选。')
            if q['price']<=plan['stop']:
                return halt('报价已越过计划止损线，不作新仓观察。','pause')
            plan.update(quote=q['price'],quote_time=q['time'])
        plan.update({k:c[k] for k in ('code','name','sector','confirm_close','score')})
        if not result['paper']['eligible']:
            result['watch']={k:c[k] for k in ('code','name','sector')}
            return halt('仅记入模拟。验证不足，不列入可复核的新仓候选。','observe')
        result.update(status='review',candidate=plan,reason='行业次日仍领先且上涨占比至少一半，个股收盘涨幅在 0% 至 5% 之间。仅供人工复核。')
        return result
    except (KeyError,ValueError,TypeError,StopIteration,AttributeError,OverflowError):
        return halt('行情、报价或记录缺失，暂停展示。')

# Independent paper ledger. Stored inside the existing daily leader snapshot.
def init_forward(day):
    return dict(day=day,start=day,position=None,signal=None,net=0.,peak=15000.,
                dd=0.,closed=[],events=[],stress=0.,blocked=False)

def metrics(book):
    rows=book['closed']
    wins=[p for p in rows if p>0]
    gross_loss=-sum(p for p in rows if p<0)
    after=round(book['net']-max(wins,default=0),2)
    checks=[len(rows)>=20,len(wins)*2>len(rows),sum(wins)>0 and sum(wins)>=1.2*gross_loss,
            book['stress']>0,after>0,book['dd']<.05 and not book['blocked']]
    return dict(start=book['start'],closed=len(rows),wins=len(wins),net=round(book['net'],2),
                stress=round(book['stress'],2),minus_best=after,dd=round(100*book['dd'],3),
                eligible=all(checks),checks=checks,events=book['events'][:4])

def advance_forward(old,leader,quotes,allow):
    import copy
    b=copy.deepcopy(old.get('daily6') or init_forward(old['day']))
    day=leader['day']
    if not (b['day']==old['day']==leader['previous']<day):
        raise ValueError('invalid trading day')
    b['day']=day
    def event(message):
        b['events']=([day+'  '+message]+b['events'])[:6]
    p=b['position']
    signal=b['signal']
    b['signal']=None
    if b['blocked']:return b
    if p or signal:
        k=(p or signal)['code']
        q=quotes.get(k) or {}
        stamp=q.get('time') or ''
        o,h,l,c,y=(round(100*(q.get(key) or 0)) for key in ['open','high','low','price','prev'])
        if (not q.get('name') or re.search('ST|退|XD|XR|DR',q['name'],re.I) or not q.get('volume')
                or stamp[:8]!=day.replace('-','') or stamp[8:12]<'1500'
                or not 0<l<=min(o,c)<=max(o,c)<=h or y!=(p or signal)['last']):
            if p:b['blocked']=True
            event(k+' 报价不连续，'+('持仓冻结待核对' if p else '信号取消'))
            return b
        if not p:
            lim=signal['limit']
            if signal['until']!=day or h==l or l>=lim or o<=y*.901 or o<=signal['stop']:
                event(k+' 未满足模拟成交条件，信号作废')
            else:
                buy=min(o,lim)
                p=dict(code=k,qty=signal['qty'],buy=buy,age=1,stop=buy*96//100,
                       target=(buy*104+99)//100,last=c,pending=l<=buy*96//100)
                event(k+' 模拟买入 '+str(p['qty'])+' 股 @ %.2f'%(buy/100))
        else:
            p['age']+=1
            p['last']=c
            floor=(y*90+50)//100
            sell=None
            if p['pending'] or o<=p['stop'] or o>=p['target']:sell=o
            elif l<=p['stop']:sell=p['stop']
            elif h>p['target']:sell=p['target']
            elif p['age']>=5:sell=c
            if sell is not None:
                if sell<=floor:
                    p['pending']=True
                    event(k+' 跌停受限，等待可卖日')
                else:
                    buy=p['buy']*p['qty']/100
                    value=sell*p['qty']/100
                    def pnl(slip):
                        return round(value-buy-charges(buy,False,slip)-charges(value,True,slip),2)
                    pl=pnl(.0005)
                    b['closed'].append(pl)
                    b['net']=round(b['net']+pl,2)
                    b['stress']=round(b['stress']+pnl(.001),2)
                    event(k+' 模拟卖出 @ %.2f，净额 %+.2f 元'%(sell/100,pl))
                    p=None
    b['position']=p
    nav=15000+b['net']
    if p:
        mark=p['last']*p['qty']/100
        paid=p['buy']*p['qty']/100
        nav+=mark-charges(mark,True)-paid-charges(paid)
    b['peak']=max(b['peak'],nav)
    b['dd']=max(b['dd'],1-nav/b['peak'])
    a=leader['confirmed']
    b['risk_on']=allow is True
    if not p and b['dd']<.05 and a and allow is True:
        plan=size_plan(a['confirm_close'],nav,nav)
        if plan and plan['limit']==a['limit']:
            b['signal']=dict(code=a['code'],last=round(a['confirm_close']*100),qty=plan['shares'],
                             limit=round(plan['limit']*100),stop=round(plan['stop']*100),until=leader['until'])
            event(a['code']+' 收盘确认，仅下一交易日模拟')
    return b
