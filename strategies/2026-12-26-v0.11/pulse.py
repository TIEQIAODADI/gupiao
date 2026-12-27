"""五日波段 v0.11 | 2026-12-26 | Tencent quotes, site topics, Eastmoney baskets and flow.
Read-only research overlay. No access to order creation or simulated position updates.
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime as PulseTime, timedelta as pulse_delta
import json
import math
import re
from statistics import fmean, median
import threading
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

PULSE_ZONE = ZoneInfo('Asia/Shanghai')
PULSE_API = 'https://push2.eastmoney.com/api/qt/'
PULSE_TTL = 180


def pulse_session(at):
    hm = at.strftime('%H:%M')
    return 'am' if '09:30' <= hm <= '11:30' else 'pm' if '13:00' <= hm < '15:00' else ''


def pulse_http(path, params):
    url = PULSE_API + path + '?' + urlencode(params)
    req = Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://data.eastmoney.com/'})
    with urlopen(req, timeout=2.5) as f:
        raw = json.loads(f.read(512_000))
    if raw.get('rc', 0) != 0 or not isinstance(raw.get('data'), dict):
        raise ValueError('provider error')
    return raw['data']


def pulse_minutes(code):
    if not re.fullmatch(r'[036]\d{5}', code):
        raise ValueError('invalid stock')
    return pulse_http('stock/fflow/kline/get', dict(
        klt=1, lmt=0, secid=('1.' if code.startswith('6') else '0.') + code,
        fields1='f1,f2,f3,f7', fields2='f51,f52,f53,f54,f55,f56'))


def pulse_list(selector, listing=False, get=pulse_http):
    """Complete membership only. A truncated board is never the coverage denominator."""
    count = None
    out = {}
    for page in range(1, 6):
        d = get('clist/get', dict(fs=selector, fields='f12,f14', pn=page, pz=100, np=1,
                                  po=1 if listing else 0, fid='f3' if listing else 'f12', fltt=2))
        if count is None:
            count = int(d['total'])
        if count < 1 or int(d['total']) != count or not listing and count > 500:
            raise ValueError('unverified basket size')
        if not d['diff']:
            raise ValueError('missing constituents')
        for row in d['diff']:
            key, name = row['f12'], row['f14']
            if (not re.fullmatch(r'BK\d{4,6}' if listing else r'\d{6}', key)
                    or key in out or not isinstance(name, str) or not name.strip()):
                raise ValueError('invalid constituents')
            out[key] = name.strip()
        if listing or len(out) == count:
            return out
    raise ValueError('partial basket')


def pulse_baskets(names, get=pulse_http):
    board = pulse_list('m:90 t:3 f:!50', True, get)
    result = {}
    for name in names:
        codes = [key for key, label in board.items() if label == name]
        if len(codes) != 1:
            continue
        try:
            result[name] = (codes[0], frozenset(pulse_list('b:' + codes[0], False, get)))
        except Exception:
            continue
    return result


class PulseThemes:
    """One bounded background refresh, never block the original topic polling loop."""
    def __init__(self):
        self.loaded = None
        self.request = None
        self.lock = threading.Lock()

    def current(self, topics, at):
        names = tuple(g['name'] for g in topics if g['free'] >= 2)[:2]
        if not names:
            return {}
        # Only consume a completed batch available at the observation cut.
        batch = self.loaded
        last = self.request
        if (not last or last.date() != at.date() or (at-last).total_seconds() >= 600) and self.lock.acquire(False):
            self.request = at

            def worker():
                try:
                    data = pulse_baskets(names)
                    self.loaded = (PulseTime.now(PULSE_ZONE), data)
                except Exception:
                    self.loaded = None
                finally:
                    self.lock.release()
            threading.Thread(target=worker, daemon=True).start()
        if not batch or batch[0].date() != at.date() or not 0 <= (at-batch[0]).total_seconds() <= 900:
            return {}
        return batch[1]


@dataclass(frozen=True, slots=True)
class PulseQuote:
    ts: PulseTime
    name: str
    px: float
    prev: float
    op: float
    hi: float
    lo: float
    amount: float
    vwap: float

    @property
    def change(self):
        return self.px / self.prev - 1

    def eligible(self):
        name = self.name.upper()
        return (name and 'ST' not in name and '退' not in name and not name.startswith(('N','C','XD','XR','DR'))
                and self.hi > self.lo and self.px >= max(self.op, self.vwap))


def pulse_quotes(quotes, at):
    out = {}
    slot = pulse_session(at)
    if not slot:
        return out
    cutoff = at.strftime('%Y%m%d')
    for k, q in quotes.items():
        try:
            stamp = q['stamp']
            if (k != q['code'] or not re.fullmatch(r'\d{6}', k) or not isinstance(q['name'], str)
                    or not stamp.startswith(cutoff) or not re.fullmatch(r'\d{14}', stamp)):
                continue
            ts = at.replace(hour=int(stamp[8:10]), minute=int(stamp[10:12]),
                            second=int(stamp[12:]), microsecond=0)
            if not 0 <= (at-ts).total_seconds() <= 90 or pulse_session(ts) != slot:
                continue
            values = [float(q[x]) for x in ('price','prev','op','hi','lo','amount','volume')]
            if not all(math.isfinite(v) and v > 0 for v in values):
                continue
            px, prev, op, hi, lo, amount, volume = values
            avg = amount / (volume*100)
            if not (lo <= min(px, op) <= max(px, op) <= hi and lo-.02 <= avg <= hi+.02):
                continue
            out[k] = PulseQuote(ts, q['name'][:12], px, prev, op, hi, lo, amount, avg)
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
            continue
    return out


def pulse_cuts(frames):
    """Most recent four observations separated by 4–7 minutes. Never interpolate."""
    if len(frames) < 4:
        return []
    selected = [frames[-1]]
    for frame in reversed(list(frames)[:-1]):
        gap = (selected[-1][0] - frame[0]).total_seconds()
        if gap < 240:
            continue
        if gap > 420:
            return []
        selected.append(frame)
        if len(selected) == 4:
            return selected[::-1]
    return []


def pulse_series(cuts, key):
    series = [frame.get(key) for _, frame in cuts]
    if not all(series):
        return None
    for a, b in zip(series, series[1:]):
        if (not 180 <= (b.ts-a.ts).total_seconds() <= 510 or a.amount > b.amount
                or a.prev != b.prev or a.op != b.op or a.name != b.name):
            return None
    return series


def pulse_role(code, end, **facts):
    return dict(code=code, name=end.name, change=round(end.change, 6),
                drawdown=round(1-end.px/end.hi, 6), **facts)


def pulse_group(name, kind, members, cuts, market, board=''):
    """Compare the same constituents across all four cuts. The leader never counts itself."""
    group = dict(name=name, kind=kind, board=board, total=len(members), n=0, leader=None, anchor=None)
    bench = pulse_series(cuts, '510300') if cuts else None
    if not bench:
        return dict(group, note='需四次同一时段的有效行情与基准。')
    sample = {k: seq for k in members if (seq := pulse_series(cuts, k))}
    n = len(sample)
    group['n'] = n
    if n < 10 or n < len(members)*.8:
        return dict(group, note='连续行情不足 10 只或覆盖未达到 80%。')
    change = fmean(s[-1].change for s in sample.values())
    up = sum(s[-1].change > 0 for s in sample.values())/n
    group.update(change=round(change, 6), up=round(up, 6))
    if up < .60 or change <= 0 or change < market+.01:
        return dict(group, note='组内上涨占比或相对强度不足。')
    # Early relative impulse, then breadth among stocks that had not yet moved.
    early = {k: s[1].px/s[0].px-1 for k, s in sample.items()}
    late = {k: s[3].px/s[1].px-1 for k, s in sample.items()}
    index_first = bench[1].px/bench[0].px-1
    index_later = bench[3].px/bench[1].px-1
    impulse = sorted(early, key=lambda k: (-early[k], k))
    k = impulse[0]
    s = sample[k]
    end = s[-1]
    followers = sum(early[j] < .005 and late[j] >= .005 and late[j] > index_later
                    for j in sample if j != k)
    group['following'] = followers
    if (end.eligible() and early[k] >= .01 and early[k] - index_first >= .008
            and early[k]-early[impulse[1]] >= .001 and end.change >= .03
            and end.change >= change+.01 and end.px >= s[1].px*.995 and end.px >= end.hi*.98
            and followers >= max(3, math.ceil((n-1)*.30))
            and median(late[j] for j in sample if j != k) >= index_later+.002):
        group['leader'] = pulse_role(k, end, impulse=round(early[k],6), followers=followers,
                                    peers=n-1, start=cuts[0][0].strftime('%H:%M'),
                                    pivot=cuts[1][0].strftime('%H:%M'))
    # Rank interval turnover, never cumulative order-flow totals.
    amounts = {k: [b.amount-a.amount for a,b in zip(seq,seq[1:])] for k,seq in sample.items()}
    total = sum(map(sum, amounts.values()))
    top = [sorted((vals[i] for vals in amounts.values()), reverse=True)[2] for i in range(3)]
    for k in sorted(sample, key=lambda j:(-sum(amounts[j]), j)):
        seq = sample[k]
        end = seq[-1]
        cash = sum(amounts[k])
        if cash < 50_000_000 or total <= 0 or cash/total < max(.03,1.5/n):
            continue
        if not end.eligible() or end.change <= 0 or end.change <= bench[-1].change or end.px < end.hi*.975:
            continue
        if not all(x > 0 and x >= limit for x,limit in zip(amounts[k],top)):
            continue
        moves = [b.px/a.px-1 for a,b in zip(seq,seq[1:])]
        sector = [fmean(row[i+1].px/row[i].px-1 for row in sample.values()) for i in range(3)]
        if min(moves) < -.01 or any(x < y-.002 for x,y in zip(moves,sector) if y < 0):
            continue
        if sum(q.px >= q.vwap for q in seq[1:]) < 2:
            continue
        group['anchor'] = pulse_role(k, end, amount=round(cash,2), share=round(cash/total,6),
                                    ranks=[1+sum(a[i]>v for a in amounts.values()) for i,v in enumerate(amounts[k])])
        break
    group['note'] = '先动与跟随仅为时序关联。' if group['leader'] else '未观察到明确先动及跟随。'
    if not group['anchor']:
        group['note'] += '成交排名或承接条件不足。'
    return group


def pulse_window(data, key, at, quote):
    """Return the last 16 completed cumulative observations, never cross the midday break."""
    if not quote or pulse_session(at) == '' or not 0 <= (at-quote.ts).total_seconds() <= 90:
        raise ValueError('缺少同步行情。')
    if not isinstance(data, dict) or data.get('code') != key or not isinstance(data.get('klines'), list):
        raise ValueError('资金接口缺失或证券代码不符。')
    if not 16 <= len(data['klines']) <= 244:
        raise ValueError('分钟点数量不足或异常。')
    minute = at.replace(second=0, microsecond=0)
    end = minute - pulse_delta(minutes=1)
    start = end-pulse_delta(minutes=15)
    if pulse_session(start) != pulse_session(at) or start.strftime('%H:%M') in ('09:30','13:00'):
        raise ValueError('本时段尚无 16 个完整分钟点。')
    points = {}
    previous = None
    for row in data['klines']:
        if not isinstance(row, str):
            raise ValueError('分钟字段格式异常。')
        cols = row.split(',')
        if len(cols) != 6 or not re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d',cols[0]):
            raise ValueError('分钟字段格式异常。')
        try:
            ts = PulseTime.strptime(cols[0], '%Y-%m-%d %H:%M').replace(tzinfo=PULSE_ZONE)
            net, small, middle, large, huge = map(float,cols[1:])
        except (ValueError, OverflowError):
            raise ValueError('资金数值或时间无效。') from None
        if ts.date() != at.date() or ts > minute or previous and ts <= previous:
            raise ValueError('分钟点跨日、超前、重复或乱序。')
        previous = ts
        if ts == minute:
            continue
        if not pulse_session(ts):
            raise ValueError('分钟记录处于非交易时段。')
        if ts < start:
            continue
        if (not all(math.isfinite(v) and abs(v) <= quote.amount*1.02 for v in (net,small,middle,large,huge))
                or abs(large+huge-net) > max(10,abs(net)*.001)):
            raise ValueError('资金分项与合计或行情成交额不符。')
        points[ts] = round(net, 2)
    if len(points) != 16 or end not in points or start not in points:
        raise ValueError('分钟记录延迟或中间缺点。')
    if abs((end-quote.ts).total_seconds()) > 120:
        raise ValueError('分钟资金与价格时间不一致。')
    return points


def pulse_check(data, key, at, quote, prior=None):
    try:
        points = pulse_window(data, key, at, quote)
    except ValueError as exc:
        return dict(state='missing', label='待核实', note=str(exc)), None
    values = list(points.values())
    ticks = [round(y-x,2) for x,y in zip(values,values[1:])]
    bins = [round(values[i+5]-values[i],2) for i in (0,5,10)]
    inflows = [x for x in ticks if x > 0]
    share = max(inflows)/sum(inflows) if inflows else 0
    tail = round(values[-1]-values[-3],2)
    result = dict(end=max(points).strftime('%H:%M'), start=min(points).strftime('%H:%M'),
                  bins=bins, positive=len(inflows), share=round(share,4), tail=tail,
                  net=values[-1], floor=round(max(100_000, quote.amount*.0001),2))

    def verdict(state, label, note):
        return dict(result, state=state, label=label, note=note)

    if sum(map(abs,ticks)) > quote.amount*1.02:
        return verdict('missing','待核实','分钟净额变动超出日内成交金额。'), None
    confirmed_before = False
    progressed = True
    if prior:
        old = prior[0]
        overlap = old.keys() & points.keys()
        if max(points) <= max(old):
            return verdict('stale','待核实','时间未推进，不重复累计。'), prior
        if any(abs(old[t]-points[t]) > 10 for t in overlap):
            return verdict('revised','待核实','重叠分钟记录被修订，重新采样。'), None
        confirmed_before = len(overlap) >= 12 and prior[1]
        progressed = values[-1] > old[max(old)]
    if bins[-1] < 0 or tail < 0:
        return verdict('out','近期转出','末段或最后两分钟为负，撤下持续标记。'), (points, False)
    if any(v < result['floor'] for v in bins) or values[-1] <= 0:
        return verdict('mixed','未持续','三段增量未全部达标或日内累计非正。'), (points, False)
    if len(inflows) < 9 or share > .50:
        return verdict('burst','流入集中','正向分钟不足 9 个或单分钟占比超过一半。'), (points, False)
    if tail <= 0 or not progressed:
        return verdict('mixed','未持续','最近两分钟或本轮新增区间没有继续净流入。'), (points, False)
    if not confirmed_before:
        return verdict('pending','待第二次核对','本轮达标，需等新分钟及重叠数据复核。'), (points, True)
    if not quote.eligible():
        return verdict('weak','价格未确认','资金两轮达标，价格或交易状态未通过。'), (points, True)
    return verdict('sustained','估算持续流入','两轮均达标，价格守住开盘价和日内均价。'), (points, True)


def pulse_fresh(payload, at):
    if not payload or payload['day'] != at.date().isoformat():
        return False
    if payload['mode'] == 'recap':
        return at.strftime('%H:%M') >= '15:00'
    then = PulseTime.fromisoformat(payload['asof'])
    return bool(pulse_session(at) and pulse_session(then) == pulse_session(at)
                and 0 <= (at-then).total_seconds() <= PULSE_TTL)


class PulseDesk:
    def __init__(self, pool, fetch=pulse_minutes, themes=None):
        self.industries = {}
        for k, industry in pool.items():
            if industry:
                self.industries.setdefault(industry, set()).add(k)
        self.pool = set(pool)
        self.fetch = fetch
        self.themes = themes if themes is not None else PulseThemes()
        self.slot = None
        self.history = deque(maxlen=16)
        self.previous = {}
        self.archive = None

    def reset(self):
        self.history.clear()
        self.previous.clear()
        self.archive = None

    def run(self, at, quotes, ctx, topics, live=None, stop=False):
        day = at.date().isoformat()
        mode = pulse_session(at)
        if stop:
            self.reset()
            return None
        if at.strftime('%H:%M') >= '15:00':
            if self.archive and self.archive['day'] == day:
                return dict(self.archive, mode='recap')
            return None
        if not mode or self.slot != (day,mode):
            self.reset()
            self.slot = (day,mode)
        if not mode:
            return None
        if self.history and not 0 < (at-self.history[-1][0]).total_seconds() <= 240:
            self.reset()
        obs = pulse_quotes(quotes, at)
        fresh = self.pool.intersection(obs)
        payload = dict(asof=at.isoformat(timespec='seconds'), day=day, mode='live', groups=[], flows=[],
                       message='', cuts=[], verified=len(fresh), universe=len(self.pool))
        if '510300' not in obs or not self.pool or len(fresh) < .90*len(self.pool):
            self.reset()
            return dict(payload,message='同步行情覆盖不足 90% 或基准过期。')
        self.history.append((at,obs))
        cuts = pulse_cuts(self.history)
        payload['cuts'] = [t.strftime('%H:%M') for t,_ in cuts]
        if not cuts:
            payload['message'] = '正在积累四次独立行情，午后重新计时。'
        base = fmean(obs[k].change for k in fresh)
        baskets = self.themes.current(topics, at)
        groups = payload['groups']
        for g in [g for g in topics if g['free'] >= 2][:2]:
            name = g['name']
            board, members = baskets.get(name, ('', frozenset()))
            if not board or len(members.intersection(g.get('members', []))) < 2:
                groups.append(dict(name=name, kind='题材', total=0, n=0, leader=None, anchor=None,
                                   note='没有同名完整成分表或涨停成员交集不足两只。'))
            else:
                groups.append(pulse_group(name,'题材',members,cuts,base,board))
        for name in ctx.get('top',[])[:3]:
            groups.append(pulse_group(name,'行业',self.industries.get(name,set()),cuts,base))
        if not groups and cuts:
            payload['message'] = '暂无满足条件的强势行业或涨停题材。'
        targets = {}
        if live and live.get('code') in fresh and live.get('label') not in ('取消观察','暂停复核','暂停'):
            targets[live['code']] = ['昨日观察']
        for group in groups:
            for role,title in [('leader','龙头'),('anchor','中军')]:
                row = group[role]
                if row:
                    targets.setdefault(row['code'],[]).append(group['name']+' · '+title)
        # At most 2 topics and 3 industries, both roles plus yesterday's observation.
        def retrieve(key):
            try:
                return self.fetch(key)
            except Exception:
                return None
        pending = {}
        if targets:
            with ThreadPoolExecutor(max_workers=4) as tasks:
                for key, raw in zip(targets, tasks.map(retrieve, targets)):
                    result, state = pulse_check(raw,key,at,obs[key],self.previous.get(key))
                    if state:
                        pending[key] = state
                    payload['flows'].append(dict(code=key, name=obs[key].name, roles=targets[key], **result))
        self.previous = pending
        if '14:45' <= at.strftime('%H:%M') < '15:00':
            self.archive = payload
        return payload
