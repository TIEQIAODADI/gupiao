"""v0.18 · 2026-12-27. Synthetic local unit tests, no market observations or broker calls."""
import datetime as dt
import importlib.util
import os
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch
import release

short = Path(os.environ.get('SHORT_ROOT', release.HERE.parent/'2026-12-27-v0.14'))
spec = importlib.util.spec_from_file_location('short14', short/'release.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
E = types.ModuleType('engine18')
exec(release.service(base.engine()[1]), vars(E))
AT = dt.datetime(2026,12,28,10,15,30,tzinfo=E.SH)
DAY, PRIOR, K = '2026-12-28', '2026-12-25', '600001'
delta = dt.timedelta


def one(at=AT, prior=None, weak=False, key=K, **changes):
    quote = dict(ts=at, name='测试', px=9.9 if weak else 10.1, prev=10., op=10.,
                 hi=10.2, lo=9.8, amount=1e8+(at-AT).total_seconds()*10000, vwap=10.)
    quote.update(changes)
    rows = []
    for i in range(16,0,-1):
        stamp = at-delta(minutes=i)
        net = (stamp.hour*60+stamp.minute)*50000
        rows.append(f'{stamp:%Y-%m-%d %H:%M},{net},{-net},0,{net},0')
    return E.paired_flow(dict(klines=rows,code=key),K,at,E.PulseQuote(**quote),prior)


def tape(at, delay=0):
    watch = dict(code=K,name='测试',model='low',sector='测试行业')
    seed = dict(day=PRIOR,close=10,watch=watch,groups=[],
                flow=dict(day=PRIOR,code=K,net=1,net5=2,positive=3))
    q = dict(code=K,name='测试',price=10.1,d=.01,prev=10.,op=10.,lo=9.8,hi=10.2,
             amount=100e6,volume=100000,stamp=(at-delta(seconds=delay)).strftime('%Y%m%d%H%M%S'))
    qs = {K:q,'510300':dict(q,code='510300',d=0)}
    return seed, qs


def review(at, seed, qs):
    return E.timed_review(seed,qs,dict(breadth=.55),DAY,PRIOR,
                          at.strftime('%H:%M'),False,at.strftime('%Y%m%d%H%M%S'))


def snapshot(at=AT, lag=0, minutes=True):
    seed, qs = tape(at)
    desk = E.Desk({K:'测试行业'})
    desk.seed = seed
    qs['510300']['stamp']=(at-delta(seconds=lag)).strftime('%Y%m%d%H%M%S')
    live = review(at,seed,qs)
    tick = dict(day=DAY,asof=at.isoformat(),mode='live')
    state = one(at-delta(minutes=2))[1] if minutes else None
    flow = dict(one(at,state)[0],code=K,name='测试')
    pulse = dict(tick,flows=[flow],groups=[],guards=[])
    layer = dict(lens=dict(tick,phase='分歧',closed=False),pulse=pulse,live=live)
    with patch.object(E,'now',return_value=at):
        desk.publish(at,'wait','等待',DAY,stage='盘中',analysis=layer)
    return desk


def read(desk, at, light=False):
    with patch.object(E,'now',return_value=at):
        return desk.get(light)


class Tests(unittest.TestCase):
    def test_weak_then_strong(self):
        a, prior = one(weak=True)
        self.assertEqual(a['state'],'weak')
        b, prior = one(AT+delta(minutes=1),prior)
        self.assertEqual((b['state'],b['rounds']),('pending',1))
        c, _ = one(AT+delta(minutes=2),prior)
        self.assertEqual((c['state'],c['rounds']),('sustained',2))

    def test_degrade_then_restart(self):
        prior = one()[1]
        b, prior = one(AT+delta(minutes=1),prior,weak=True)
        self.assertEqual((b['state'],b['rounds']),('weak',0))
        self.assertEqual(one(AT+delta(minutes=2),prior)[0]['state'],'pending')

    def test_unchanged_quote(self):
        for change in [dict(ts=AT),dict(amount=1e8),dict(amount=9e7)]:
            b, state = one(AT+delta(minutes=1),one()[1],**change)
            self.assertEqual(b['state'],'stale')
            self.assertIsNone(state)

    def test_changed_identity(self):
        for change in [dict(name='更名'),dict(prev=9),dict(op=9)]:
            b, state = one(AT+delta(minutes=1),one()[1],**change)
            self.assertEqual(b['state'],'revised')
            self.assertIsNone(state)
        self.assertIsNone(one(key='600002')[1])

    def test_missing_or_revised(self):
        prior=one()[1]
        self.assertIsNone(one(AT,prior)[1])
        prior[0][max(prior[0])] += 1000
        self.assertIsNone(one(AT+delta(minutes=1),prior)[1])

    def test_price_age_in_seconds(self):
        for seconds,ok in [(-1,False),(179,True),(180,False),(196,False)]:
            self.assertEqual(bool(review(AT,*tape(AT,seconds)).get('code')),ok)
        seed, quotes=tape(AT)
        quotes[K]['name']='更名'
        self.assertEqual(review(AT,seed,quotes)['label'],'暂停复核')

    def test_real_pulse_path(self):
        desk=E.PulseDesk({K:''})
        for i in range(2):
            at=AT+delta(minutes=i)
            _, qs=tape(at)
            qs[K].update(amount=1e8+i*1e6,volume=100000+i*1000)
            # Rebuild the provider-shaped packet independently.
            rows=[]
            for t,v in one(at)[1][0].items():
                rows.append(f'{t:%Y-%m-%d %H:%M},{v},{-v},0,{v},0')
            desk.fetch=lambda k:dict(code=k,klines=rows)
            out=desk.run(at,qs,{},[],dict(code=K))
            self.assertEqual(out['flows'][0]['rounds'],i+1)
            self.assertEqual(out['oldest_quote'],at.isoformat())

    def test_single_observation(self):
        d=read(snapshot(minutes=False),AT)['daily']
        self.assertEqual(d['quality']['label'],'仅记录')
        self.assertFalse(d['quality']['minute'])

    def test_bind_price_to_flow(self):
        desk=snapshot()
        d=desk.last['daily']
        d['review']['price_time']=(AT-delta(seconds=1)).isoformat()
        self.assertFalse(E.review_quality(d,desk.seed,AT)['minute'])

    def test_first_expiry_no_cache_mutation(self):
        desk=snapshot(lag=75)
        for light in [False,True]:
            active=read(desk,AT+delta(seconds=104),light)['daily']
            self.assertEqual(active['quality']['label'],'可人工复核')
            expired=read(desk,AT+delta(seconds=105),light)
            self.assertIsNone(expired['daily']['quality'])
            self.assertIsNone(expired.get('analysis'))
            self.assertEqual(active['paper'],expired['daily']['paper'])
            self.assertIsNotNone(desk.last['daily']['quality'])

    def test_phase_edges(self):
        for h,m in [(11,30),(14,44),(14,59)]:
            at=AT.replace(hour=h,minute=m)
            desk=snapshot(at)
            d=read(desk,at)['daily']
            self.assertEqual(d['quality']['label'],'尾盘复核' if m==59 else '可人工复核')
            for light in [False,True]:
                expired=read(desk,at+delta(seconds=30),light)['daily']
                self.assertIsNone(expired['review'])
                self.assertIsNone(expired['quality'])
                self.assertIsNone(expired['pulse'])

    def test_staging_rejects_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'server.py').write_text('unknown')
            with self.assertRaises(ValueError):
                release.stage(root,root/'build')
            self.assertFalse((root/'build').exists())

    def test_no_execution_change(self):
        original = base.engine()[1]
        for part,end in [('def fee(', 'def heat('),('def select(', 'def fee(')]:
            self.assertIn(original[original.index(part):original.index(end)],release.service(original))
        self.assertIsNone(read(snapshot(),AT)['daily']['candidate'])


if __name__ == '__main__':
    unittest.main()
