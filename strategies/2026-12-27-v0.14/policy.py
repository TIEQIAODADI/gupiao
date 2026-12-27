"""2026-12-27 v0.14. Shanghai and Shenzhen ordinary main-board shares only."""
def mainboard(code):
    return (isinstance(code, str) and len(code)==6 and code.isascii() and code.isdigit()
            and code[:3] in ('000','001','002','003','600','601','603','605'))


def gap_allowed(ref, op):
    """Do not use the day's high/low or a later review to price the open."""
    return ref*.97-1e-8 <= op <= ref+1e-8


def review_quality(daily, seed, at):
    """Single manual review. Never writes paper, seed, orders or history."""
    if daily['status']=='pause' or daily['paper'].get('stop') or not seed:
        return None
    watch=seed.get('watch') or {}
    code=watch.get('code')
    ref=seed.get('close')
    if not mainboard(code) or not price_ok(ref):
        return None
    day=at.date().isoformat()
    closed=daily['status']=='observe'
    live=daily.get('review') or {}
    if day!=daily['day']:
        return None
    if closed:
        if seed['day']!=day or daily.get('watch')!=watch:
            return None
    elif (not pulse_session(at) or live.get('code')!=code or live.get('prior')!=seed['day']
          or nextday(seed['day'])!=day):
        return None
    entry=nextday(seed['day'])
    plan=sessions(entry)
    qty,_=size(ref)  # Retain v0.13's conservative sizing reserve.
    if not plan or not qty:
        return None
    lens=daily.get('lens') or {}
    flow=seed.get('flow') or {}
    market=(lens.get('day')==day and lens.get('closed') is closed
            and lens.get('phase') in ('启动','主升','分歧')
            and (closed or pulse_fresh(dict(lens,mode='live'),at)))
    money=flow.get('code')==code and flow.get('day')==seed['day'] and signal_days(flow)
    flags=[]
    if not market:flags.append('市场退潮或情绪数据不完整')
    if not money:flags.append('五日资金持续性未确认')
    price=minute=None
    if not closed:
        pulse=daily.get('pulse') or {}
        fresh=pulse.get('mode')=='live' and pulse_fresh(pulse,at)
        rows=[r for r in pulse.get('flows',[]) if r.get('code')==code]
        minute=fresh and len(rows)==1 and rows[0].get('state')=='sustained'
        price=live.get('label')=='延续观察'
        if not price:flags.append(live.get('label') or '价格待核实')
        if not minute:flags.append('分钟资金未连续两轮确认')
        if any(g['code']==code and (g.get('flags') or not g.get('complete'))
               for g in pulse.get('guards',[])):
            flags.append('龙头转弱或跟踪证据不足')
    label=('仅记录' if flags else '待次日复核' if closed else '可人工复核')
    if not closed and live.get('label') in ('取消观察','转弱','不追价','尾盘复核'):
        label=live['label']
    return dict(code=code,name=watch['name'],sector=watch.get('sector'),model=watch['model'],
                label=label,reasons=flags,signal=seed['day'],entry=entry,due=plan[-1],
                floor=math.ceil(ref*97-1e-7)/100,ceiling=ref,qty=qty,
                market=market,money=money,price=price,minute=minute)
