"""2026-12-26 · v0.12 · simulation controls for the v0.11 engine.
Tencent quote fields, verified Shanghai calendar, local paper state only.
This module is inlined by release.py and shares the versioned engine helpers.
"""
import copy
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path as StatePath
import sqlite3
from contextlib import closing

# Source: SSE 2027 closure notice, 2026-12-23, no. 4229.
FIRST_SESSION = '2026-12-25'
LAST_SESSION = '2027-12-31'
HOLIDAYS = ((1,1,3),(2,5,13),(4,3,5),(5,1,5),(6,9,9),(9,15,15),(10,1,7))


def opened(d):
    if d.weekday() >= 5 or not FIRST_SESSION <= d.isoformat() <= LAST_SESSION:
        return False
    return d.year != 2027 or not any(d.month == m and a <= d.day <= b for m,a,b in HOLIDAYS)


def sessions(start):
    if not start or not opened(dt.date.fromisoformat(start)):
        return []
    days = [start]
    for _ in range(4):
        following = nextday(days[-1])
        if not following:
            return []
        days.append(following)
    return days


def signal_days(flow):
    """Require positive money beyond the overlapping most recent day."""
    return bool(flow and flow['net'] > 0 and flow['net5'] > flow['net']
                and 3 <= flow.get('positive', 0) <= 5)


def limit_floor(code, name, prev, day):
    # Approximation only. Use integer cents for the lower limit and half-up rounding.
    pct = 20 if code.startswith(('30','68')) else (
        5 if 'ST' in name.upper() and day < '2026-07-06' else 10)
    return (round(prev*100)*(100-pct)+50)//100 / 100


def price_ok(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def opening_order(code, model, ref, name, previous, op, day):
    """No close, high, low, daily volume or intraday flow is available to this decision."""
    if not sessions(day):
        return None, '交易日历未覆盖五日，跳过。'
    if not all(price_ok(x) for x in (ref,previous,op)) or abs(previous-ref) > .001:
        return None, '开盘价无效或昨收不一致，跳过。'
    if not isinstance(name,str) or not safe(dict(name=name.strip(),code=code,price=ref)):
        return None, '标识异常或信号日价格超出范围，跳过。'
    qty, cap = size(ref)
    if not qty or op < ref*.97-1e-8 or op > cap+1e-8:
        return None, '跳空超出范围或预算不足，跳过。'
    return dict(day=day, name=name[:12], cost=fill_cost(op,qty,False), buy=op,
                qty=qty, age=0, last=ref, model=model, blocked=False), '按开盘价模拟，未验证排队成交。'


def targets(buy):
    return math.floor(buy*96+1e-7)/100, math.ceil(buy*105-1e-7)/100


def exit_estimate(p,q):
    stop,take = targets(p['buy'])
    if p['age'] == 1:
        return None, ''
    if p['blocked']:
        return q['op'], '受阻后重试'
    if q['op'] <= stop:
        return q['op'], '跳空止损'
    if q['op'] >= take:
        return take, '开盘止盈'
    if q['lo'] <= stop:
        return stop, '止损'
    if q['hi'] > take:
        return take, '止盈'
    if p['age'] >= 5:
        return q['price'], '五日到期'
    return None, ''


class Paper:
    def __init__(self):
        self.day = ''
        self.since = START
        self.pending = None
        self.open = {}
        self.closed = []
        self.peak = 15000.
        self.dd = 0.
        self.error = ''
        self.entry = None

    def stop_reason(self):
        if self.error:
            return self.error
        if any(p['blocked'] for p in self.open.values()):
            return '存在卖出受阻的模拟持仓，暂停新增，继续核对退出。'
        if self.dd >= .05:
            return '收盘回撤达到 5%'
        if len(self.closed) >= 3 and all(x['net'] < 0 for x in self.closed[-3:]):
            return '连续三笔模拟亏损'
        return ''

    def public(self, asof=None):
        pnl = [r['net'] for r in self.closed]
        positions = []
        for k,p in sorted(self.open.items(),key=lambda row:row[1]['day']):
            plan = sessions(p['day'])
            due = plan[-1] if plan else ''
            elapsed = sum(d <= (asof or self.day) for d in plan)
            stop,take = targets(p['buy'])
            positions.append(dict(code=k, name=p['name'], entry=p['day'], due=due,
                                  days=p['age'], remaining=max(0,5-elapsed), model=p['model'],
                                  qty=p['qty'], buy=p['buy'], last=p['last'], stop=stop, take=take,
                                  blocked=p['blocked'], overdue=bool(due and (asof or self.day)>due),
                                  frozen=bool(self.error)))
        return dict(eligible=False,n=len(pnl),wins=sum(x>0 for x in pnl),net=round(sum(pnl),2),
                    dd=self.dd,stop=self.stop_reason(),holding=len(positions),positions=positions,
                    last=self.closed[-6:][::-1],since=self.since,settled=self.day,entry=self.entry)

    def advance(self, day, prev, qs):
        if self.day == day:
            return
        if (not opened(dt.date.fromisoformat(day)) or nextday(prev) != day or
                self.day and (self.day >= day or self.day != prev and (self.pending or self.open))):
            self.error = '交易日不连续，暂停模拟，需核对缺失日期。'
            return
        # Work on a copy. A bad quote cannot age/sell some holdings and leave others unprocessed.
        trial = copy.deepcopy(self)
        trial.error = ''
        try:
            trial._settle(day,qs)
        except (ValueError,KeyError,TypeError,ArithmeticError):
            self.error = '持仓行情缺失、无效或昨收变化，保留上次结算并暂停新增。'
            return
        self.__dict__.update(trial.__dict__)

    def _settle(self,day,qs):
        self.entry = None
        if self.pending:
            code,ref,model = self.pending
            q = qs.get(code)
            order = None
            if self.stop_reason() or len(self.open) >= 3 or code in self.open:
                reason = '风控暂停、已持有或仓位已满，跳过。'
            elif not q or q.get('code') != code:
                reason = '缺少开盘记录，未假定成交。'
            else:
                order,reason = opening_order(code,model,ref,q.get('name'),q.get('prev'),q.get('op'),day)
            if order:
                self.open[code] = order
            self.entry = dict(day=day,code=code,recorded=bool(order),reason=reason)
        self.pending = None
        # A JSON round trip sorts keys. Keep simultaneous exits in the same order after a restart.
        for k,p in sorted(self.open.items(), key=lambda pair:(pair[1]['day'],pair[0])):
            q = qs[k]
            if (q['code'] != k or not isinstance(q['name'],str) or not q['name'].strip()
                    or not all(price_ok(q[f]) for f in ('price','prev','op','hi','lo'))
                    or abs(p['last']-q['prev']) > .001
                    or not q['lo'] <= min(q['op'],q['price']) <= max(q['op'],q['price']) <= q['hi']):
                raise ValueError('unconfirmed quote')
            p['age'] += 1
            p['last'] = q['price']
            out,reason = exit_estimate(p,q)
            if out is None:
                continue
            if out <= limit_floor(k,q['name'],q['prev'],day)+1e-7:
                p['blocked'] = True
                continue
            net = round(fill_cost(out,p['qty'],True)-p['cost'],2)
            self.closed.append(dict(code=k, entry=p['day'], exit=day, days=p['age'], net=net,
                                    reason=reason, model=p['model'], exit_price=out))
            del self.open[k]
        nav = 15000+sum(x['net'] for x in self.closed)+sum(
            p['qty']*p['last']-p['cost'] for p in self.open.values())
        self.peak = max(self.peak,nav)
        self.dd = max(self.dd,1-nav/self.peak)
        self.day = day


def book_digest(data):
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def book_json(data):
    return json.dumps(data,sort_keys=True,allow_nan=False,ensure_ascii=False,separators=(',',':'))


def check_book(doc, pool, signature):
    """Fail closed rather than invent a fresh balance when a checkpoint is incompatible."""
    def need(test):
        if not test:
            raise ValueError('invalid checkpoint')

    need(doc['version']==VERSION and doc['universe']==signature)
    state = doc['paper']
    need(state.keys()==vars(Paper()).keys())
    day = state['day']
    need(not day or opened(dt.date.fromisoformat(day)))
    need(bool(state['since']) and isinstance(state['since'],str) and isinstance(state['error'],str))
    need(0 <= state['dd'] <= 1 and 15000 <= state['peak'] < 1e10)
    need(isinstance(state['open'],dict) and len(state['open']) <= 3 and isinstance(state['closed'],list))
    for k,p in state['open'].items():
        need(k in pool and p['model'] in ('platform','low') and isinstance(p['name'],str))
        need(type(p['blocked']) is bool and type(p['qty']) is int and 0 < p['qty'] <= 1000 and p['qty'] % 100 == 0)
        need(all(price_ok(p[f]) for f in ('last','buy','cost')) and p['cost']<=3000)
        need(abs(p['cost']-fill_cost(p['buy'],p['qty'],False)) < .001)
        need(bool(sessions(p['day'])) and type(p['age']) is int and 1 <= p['age'] <= 370)
        cursor = p['day']
        for _ in range(1,p['age']):
            cursor = nextday(cursor)
        need(cursor == day and (p['age']<5 or p['blocked']))
    for trade in state['closed']:
        need(trade['code'] in pool and trade['entry'] < trade['exit'] <= day)
        need(math.isfinite(trade['net']) and trade['days'] >= 2 and bool(trade['reason']))
    complete,seed,pending = doc['complete'],doc['seed'],state['pending']
    if complete is None:
        need(seed is None and pending is None)
    else:
        status,reason,watch,scan = complete[1]
        need(seed['day']==complete[0]==day and bool(day) and isinstance(reason,str))
        need(status in ('empty','observe') and isinstance(scan,dict))
        need(seed['watch']==watch and isinstance(seed['groups'],list))
        if status=='observe':
            need(watch['code'] in pool and watch['model'] in ('platform','low'))
            need(price_ok(seed['close']) and 3 <= seed['close'] <= 29)
            need(list(pending)==[watch['code'],seed['close'],watch['model']])
            if seed['flow']:
                need(seed['flow']['day']==day and seed['flow']['code']==watch['code'])
        else:
            need(watch is None and pending is None)


class PaperStore:
    """Append one revision per changed settlement or handoff, never raw quote tapes."""
    def __init__(self,desk,path):
        self.path = StatePath(path).expanduser().absolute() if path else None
        self.rev = 0
        self.last = ''
        self.fault = ''
        self.restored = False
        self.signature = book_digest(book_json(desk.pool))
        if not self.path:
            return
        try:
            self.path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            # Only an absent file may start a new ledger. Never truncate or reset an existing file.
            try:
                descriptor = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                fresh = False
            else:
                os.close(descriptor)
                fresh = True
            with closing(self.connect()) as db, db:
                db.execute('BEGIN IMMEDIATE')
                if fresh:
                    db.execute('CREATE TABLE revisions (rev INTEGER PRIMARY KEY, recorded TEXT, payload TEXT, digest TEXT)')
                    self._insert(db,self._snapshot(desk))
                else:
                    if db.execute('PRAGMA quick_check').fetchone() != ('ok',):
                        raise ValueError('integrity')
                    self.rev,raw,digest = db.execute(
                        'SELECT rev,payload,digest FROM revisions ORDER BY rev DESC LIMIT 1').fetchone()
                    if book_digest(raw)!=digest:
                        raise ValueError('incomplete state')
                    doc = json.loads(raw)
                    check_book(doc,desk.pool,self.signature)
                    if book_json(doc)!=raw:
                        raise ValueError('noncanonical')
                    desk.paper.__dict__.update(doc['paper'])
                    desk.complete,desk.seed = doc['complete'],doc['seed']
                    self.last = raw
                    self.restored = True
        except Exception:
            self.fault = '模拟账本读取失败或版本不符，暂停模拟，原文件保留。'

    def connect(self):
        return sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=2)

    def _snapshot(self,desk):
        doc = dict(version=VERSION,universe=self.signature,paper=vars(desk.paper),
                   complete=desk.complete,seed=desk.seed)
        check_book(doc,desk.pool,self.signature)
        return book_json(doc)

    def _insert(self,db,raw):
        db.execute('INSERT INTO revisions VALUES(?,?,?,?)',
                   (self.rev+1,now().isoformat(),raw,book_digest(raw)))
        self.rev += 1
        self.last = raw

    def save(self,desk):
        if not self.path or self.fault:
            return
        try:
            raw = self._snapshot(desk)
            with closing(self.connect()) as db, db:
                db.execute('BEGIN IMMEDIATE')
                record = db.execute('SELECT rev,payload,digest FROM revisions ORDER BY rev DESC LIMIT 1').fetchone()
                if record != (self.rev,self.last,book_digest(self.last)):
                    raise ValueError('concurrent update or corrupt data')
                if raw != self.last:
                    self._insert(db,raw)
        except Exception:
            self.fault = '模拟账本写入失败或版本冲突，已暂停。请核对最近一次结算。'

    def public(self,desk,asof):
        if self.fault:
            # The UI must withhold balances and positions, including any uncommitted changes.
            return dict(eligible=False, unavailable=True, storage='故障', stop=self.fault,
                        n=None,wins=None,net=None,dd=None,holding=None,last=[],positions=[],since='')
        state = desk.paper.public(asof)
        return dict(state,storage=('已恢复' if self.restored else '本地存档') if self.path else '仅内存',
                    revision=self.rev)
