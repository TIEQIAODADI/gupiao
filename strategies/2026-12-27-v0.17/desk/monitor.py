"""Davis v0.17.1 • 2026-12-27. Read-only. No ledger writes or additional feeds."""
import datetime as dt
import math


def davis_view(cohort, data, at):
    result = dict(cohort, quotes={}, mode='archive')
    stage = data.get('stage')
    if stage not in ('盘中', '收盘') or data['daily']['status']=='pause':
        return result
    hm = at.strftime('%H:%M')
    closed = stage=='收盘'
    session = '09:30' if '09:30'<=hm<'11:31' else '13:00' if '13:00'<=hm<'15:00' else ''
    if (not closed and not session) or (closed and hm<'15:35'):
        return result
    for item in cohort['samples']:
        code = item['code']
        try:
            q = data.get('_long_marks', {}).get(code)
            if not q or q['code']!=code or q['name']!=item['name']:
                continue
            ts = dt.datetime.strptime(q['stamp'], '%Y%m%d%H%M%S').replace(tzinfo=at.tzinfo)
            if ts.date()!=at.date() or ts>at:
                continue
            if closed:
                if ts.strftime('%H:%M')<'15:00':
                    continue
            elif (at-ts).total_seconds()>180 or ts.strftime('%H:%M')<session:
                continue
            if not all(math.isfinite(q[k]) and q[k]>0 for k in ('price','prev')):
                continue
            result['quotes'][code] = dict(price=q['price'], change=q['price']/q['prev']-1,
                                         time=ts.strftime('%H:%M:%S'))
        except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
            continue
    if result['quotes']:
        result.update(mode='close' if closed else 'intraday', day=at.date().isoformat())
    return result
