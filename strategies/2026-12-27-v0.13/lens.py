"""2026-12-27 · v0.13 · Tencent breadth, site limit-up groups and Eastmoney estimates.
Embedded after the v0.12 helpers. No broker API or independent trading authority.
"""

def classify_market(current, prior):
    def signals(row):
        if not row or row.get('rate') is None or row.get('premium') is None:
            return None
        b,r,p=row['breadth'],row['rate'],row['premium']
        if not (0<=b<=1 and 0<=r<=1 and math.isfinite(p)):
            return None
        return (sum((b<.30,r>=.40,p<=-.01)),sum((b>=.55,r<=.25,p>=.01)))
    now_flags,old=signals(current),signals(prior)
    if not now_flags or not old:
        return '待核实','缺少相邻交易日、炸板率或昨日涨停溢价。'
    weak,strong=now_flags
    if weak>=2 and old[0]>=2:
        return '退潮','连续两日各有至少两项偏弱。'
    if strong>=2 and old[1]>=2:
        return '主升','连续两日各有至少两项偏强。'
    if strong>=2 and current['breadth']-prior['breadth']>=.10-1e-9:
        return '启动','至少两项偏强，上涨占比较前收扩大至少 10 个百分点。'
    return '分歧','各项信号方向不一，或尚未连续两日确认。'


def topic_check(group,history,qs,benchmark,flow):
    name=group['name']
    chain=[]
    for day in reversed(history):
        prior=next((x for x in day['themes'] if x['name']==name and x['free']>=2),None)
        if not prior:break
        chain.append(prior)
    past=chain[0] if chain else None
    new=breadth=lead=None
    if past:
        members=set(past['members'])
        new=len(set(group['members'])-members)
        returns=[qs[c]['d'] for c in members if c in qs]
        if len(returns)>=max(2,len(members)*.8):
            breadth=sum(v>0 for v in returns)/len(returns)
            lead=st.fmean(returns)-benchmark
    strength=bool(new and breadth is not None and breadth>.5 and lead>0)
    board_ok=bool(flow and signal_days(flow))
    layers=group['ladder']
    relay=layers[0]>=1 and sum(layers[1:])>=1
    if len(chain)>=2 and strength and relay and board_ok:
        label='主线候选'
    elif strength and relay:
        label='延续观察'
    elif past and breadth is None:
        label='覆盖不足'
    elif not past:
        label='待跨日核对'
    else:
        label='延续未确认'
    return dict(name=name,days=1+len(chain),free=group['free'],ladder=layers,label=label,
                new=new,breadth=breadth,lead=lead,flow=flow,supported=board_ok)


def verified_funds(desk,groups,dates,at):
    """Only a complete, name-matched concept containing at least two intersecting members."""
    if not groups:return {}
    names=tuple(g['name'] for g in groups)
    # Avoid blocking on another full concept scan. Reuse the verified live cache or
    # allow a new background refresh at close. Recheck the intersection each time.
    boards=desk.pulse.themes.current(groups,at)
    funds={}
    for g in groups:
        name=g['name']
        board,basket=boards.get(name,('',frozenset()))
        if names.count(name)!=1 or not re.fullmatch(r'BK\d{4}',board) or len(basket.intersection(g['members']))<2:
            continue
        row=desk.flows.get(board)
        if not row or row['day']!=dates[-1]:
            row=money_feed(board,dates[-5:])
        if (row and row['day']==dates[-1] and row['code']==board and row['name'].strip()==name.strip()):
            funds[name]=row
            desk.flows[board]=row
    return funds


def market_lens(desk,dates,qs,ctx,feed,at,closed):
    day=dates[-1]
    if at.date().isoformat()!=day or nextday(dates[-2])!=day:return None
    if not closed and not pulse_session(at):return None
    stamp=feed.get('_received')
    recent=bool(stamp and stamp.date()==at.date() and 0<=(at-stamp).total_seconds()<=180
                and (not closed or stamp.strftime('%H:%M')>='15:35'))
    history=[]
    for row in reversed(desk.closes):
        if row['day']==day:continue
        if len(history)>=4 or row['day']!=dates[-len(history)-2] or nextday(row['day'])!=(history[0]['day'] if history else day):
            break
        history.insert(0,row)
    if not closed:
        # Narrow the intraday sample to synchronized quotes. Never use a stale index.
        fresh=pulse_quotes(qs,at)
        qs={k:qs[k] for k in fresh}
        ctx=context(desk.pool,qs)
        if '510300' not in qs or not ctx or ctx['n']<.94*len(desk.pool):return None
        ctx.update(heat(desk.pool,qs,feed.get('prior',[]) if recent else []))
    tags=feed.get('topics',[]) if recent else []
    selected=[g for g in tags if g['free']>=2 and isinstance(g.get('ladder'),list)
              and sum(t['name']==g['name'] for t in tags)==1][:2]
    current=dict(day=day,breadth=ctx['breadth'],rate=ctx['rate'],premium=ctx['premium'] if recent else None,
                 themes=[{k:t[k] for k in ('name','members','free')} for t in selected])
    phase,why=classify_market(current,history[-1] if history else None)
    try:funds=verified_funds(desk,selected,dates,at) if closed else {}
    except Exception:funds={}
    ranked=[topic_check(t,history,qs,qs['510300']['d'],funds.get(t['name'])) for t in selected]
    if closed and day==desk.paper.day and not desk.paper.error:
        # Preserve the original classification after the day's selection is sealed.
        last=desk.closes[-1] if desk.closes and desk.closes[-1]['day']==day else None
        if not last or not desk.complete or (last['premium'] is None and current['premium'] is not None):
            desk.closes=history+[current]
        elif recent and selected:
            last['themes']=current['themes']
        if last and desk.complete:
            current=desk.closes[-1]
            phase,why=classify_market(current,history[-1] if history else None)
    return dict(day=day,asof=at.isoformat(timespec='seconds'),closed=closed,phase=phase,why=why,
                prior=history[-1]['day'] if history else None,topics=ranked,
                trace=[{k:r[k] for k in ('day','breadth','rate','premium')} for r in history+[current]],
                gated=bool(closed and desk.complete and desk.complete[1][1]==COOL_REASON))


COOL_REASON='连续两日退潮，今晚不新增模拟观察，现有持仓按原计划核对。'


def follow_leaders(state,groups,targets,obs,at):
    """Keep tracking names even when the rolling role disappears. Hard cap of five per slot."""
    seen=set()
    for g in groups:
        if not g['leader']:continue
        k=g['leader']['code']
        if k in seen:continue
        seen.add(k)
        anchor=(g.get('anchor') or {}).get('code')
        if k not in state:
            state[k]=dict(group=g['name'],name=g['leader']['name'],anchor=None,previous=None)
        if state[k]['group']!=g['name']:
            state[k].update(group=g['name'],anchor=None,previous=None)
        if anchor and anchor!=k and anchor!=state[k]['anchor']:
            state[k].update(anchor=anchor,previous=None)
        state[k]['last']=at
    for k in sorted(state,key=lambda c:state[c]['last'],reverse=True)[5:]:
        del state[k]
    for k,r in list(state.items()):
        if (at-r['last']).total_seconds()>1800:
            del state[k]
        elif k in obs and k not in targets:
            targets[k]=[r['group']+' · 曾领涨']


def evaluate_leaders(state,payload,cuts,obs):
    checks=[]
    flows={f['code']:f['state'] for f in payload['flows']}
    for k,r in state.items():
        q=obs.get(k)
        flags=[]
        prior=r['previous']
        seq=pulse_series(cuts,k) if cuts else None
        other=obs.get(r['anchor'])
        complete=bool(q and seq and flows.get(k) in ('mixed','weak','burst','out','pending','sustained')
                      and (not r['anchor'] or other))
        if q and q.px<q.vwap and q.px<=q.hi*.98:
            flags.append('跌破均价且回落至少 2%')
        if flows.get(k)=='out':flags.append('分钟资金转出')
        if other and other.px<min(other.op,other.vwap) and other.px<=other.hi*.975:
            flags.append('中军失守开盘价和均价')
        if seq:
            a,b,c,d=seq
            normal=(c.amount-a.amount)/(c.ts-a.ts).total_seconds()
            last=(d.amount-c.amount)/(d.ts-c.ts).total_seconds()
            if normal>0 and last>=1.5*normal and abs(d.px/c.px-1)<=.002 and d.px>=1.03*d.prev and d.px>=.98*d.hi:
                flags.append('高位放量滞涨')
        jointly=bool(q and len(flags)>=2)
        last_minute=next((f.get('end') for f in payload['flows'] if f['code']==k),None)
        repeated=bool(jointly and prior and 60<=(q.ts-prior[0]).total_seconds()<=240
                      and last_minute and last_minute>prior[1] and len(set(flags)&set(prior[2]))>=2)
        if not jointly or not last_minute or flows.get(k) in ('missing','stale','revised'):
            r['previous']=None
            repeated=False
        elif not prior or q.ts!=prior[0]:
            r['previous']=(q.ts,last_minute,flags)
        level='失效预警' if repeated else '转弱观察' if flags else '证据不足' if not complete else '暂未触发'
        checks.append(dict(code=k,name=r['name'],group=r['group'],anchor=r['anchor'],flags=flags,
                           label=level,complete=complete))
        if repeated:
            for g in payload['groups']:
                if (g.get('leader') or {}).get('code')==k:
                    g['leader']=None
                    g['note']='已触发失效预警，撤下龙头候选。'
    payload['guards']=checks
