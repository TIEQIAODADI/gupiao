"""v0.18 · 2026-12-27 · intraday estimates from Tencent and Eastmoney.
Embedded in the service. The rolling evidence is in memory, separate from Paper.
"""


def paired_flow(data, key, at, quote, prior=None):
    # Existing flow thresholds, revision checks and window continuity stay in force.
    last = prior[2] if prior else None
    result, state = pulse_check(data, key, at, quote, prior)
    if not state or not quote:
        return result, None
    if result['state'] == 'stale':
        return result, None
    points, passed = state[:2]
    if last:
        if (last.name, last.prev, last.op) != (quote.name, quote.prev, quote.op):
            result.update(state='revised', label='待核实', note='证券名称、昨收或开盘价变化，重新采样。')
            return result, None
        if quote.ts <= last.ts or quote.amount <= last.amount:
            result.update(state='stale', label='待核实', note='报价时间与成交额未同时推进，重新采样。')
            return result, None
    if passed and not quote.eligible():
        result.update(state='weak', label='价格未确认', note='本轮未守住开盘价和均价，或交易状态异常。重新累计两轮。')
        passed = False
    result['rounds'] = 2 if result['state'] == 'sustained' else int(passed)
    result['quote_time'] = quote.ts.isoformat(timespec='seconds')
    if result['rounds'] == 2:
        result['previous_time'] = last.ts.isoformat(timespec='seconds')
        result['note'] = '两轮价格均守住开盘价和均价，报价、成交额与资金分钟均已推进。'
    return result, (points, passed, quote)


def timed_review(seed, qs, ctx, day, prev, tm, halt, cutoff=None):
    """Reject an old or future observation using seconds, not rounded minutes."""
    view = review_watch(seed, qs, ctx, day, prev, tm, halt, cutoff)
    if not view.get('code'):
        return view
    try:
        def clock(stamp):
            return dt.datetime.strptime(stamp, '%Y%m%d%H%M%S').replace(tzinfo=SH)
        end = clock(cutoff)
        stamps = [clock(qs[k]['stamp']) for k in (view['code'], '510300')]
        if (not pulse_session(end) or any(
                pulse_session(t) != pulse_session(end) or not 0 <= (end-t).total_seconds() < PULSE_TTL
                for t in stamps)):
            raise ValueError
        if view['name'] != seed['watch']['name']:
            return dict(label='暂停复核', note='个股名称与收盘记录不一致，请核查更名或风险状态。')
        return dict(view, price_time=stamps[0].isoformat(), benchmark_time=stamps[1].isoformat())
    except (TypeError, KeyError, ValueError):
        return dict(label='待核实', note='个股或基准报价已过期，等待同步行情。')


def evidence_view(data, at):
    """Use the earliest expiry. Never alter a cached snapshot or persisted position."""
    if data['stage'] != '盘中':
        return data
    d = data['daily']
    live, pulse = d.get('review') or {}, d.get('pulse') or {}
    try:
        start = dt.datetime.strptime(data['ts'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=SH)
        slot = pulse_session(start)
        if not slot or slot != pulse_session(at) or start > at or start.date() != at.date():
            raise ValueError
        edge = '11:31' if slot == 'am' else '14:45' if start.strftime('%H:%M') < '14:45' else '15:00'
        boundary = start.replace(hour=int(edge[:2]), minute=int(edge[-2:]), second=0)
        clocks = [start]
        if live.get('code'):
            clocks.extend(dt.datetime.fromisoformat(live[k]) for k in ('price_time','benchmark_time'))
        if pulse:
            clocks.append(dt.datetime.fromisoformat(pulse['asof']))
            if pulse.get('oldest_quote'):
                clocks.append(dt.datetime.fromisoformat(pulse['oldest_quote']))
        if any(t > at or t.date() != at.date() or pulse_session(t) != slot for t in clocks):
            raise ValueError
        until = min(boundary, min(clocks) + dt.timedelta(seconds=PULSE_TTL))
        if at < until:
            return dict(data, daily=dict(d, evidence_until=until.isoformat()))
    except (ValueError, TypeError, KeyError, OverflowError):
        pass
    reason = '盘中证据到期或已跨时段，等待新一轮同步核验。'
    cleared = dict(d, review=None, quality=None, pulse=None, lens=None, assessment=None,
                   watch=None, candidate=None, status='pause', reason=d.get('reason') if d['status']=='pause' else reason)
    return dict(data, daily=cleared, analysis=None, market=None, scan=None, topics=[], indices=[])
