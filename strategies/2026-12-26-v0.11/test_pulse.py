"""2026-12-26 · v0.11 · deterministic synthetic fixtures only, no market claims."""
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import patch
import assemble
import pulse as p

T = datetime(2026,12,28,10,10,20,tzinfo=p.PULSE_ZONE)
A, B = '600000','600001'
POOL = {str(600000+i):'组甲' if i<10 else '组乙' for i in range(40)}
NAMES = set(list(POOL)[:10])
CTX = {'top':['组甲']}


def tape(at, step, follow=True):
    def one(k,px,cash):
        return dict(code=k, name='合成'+k, stamp=at.strftime('%Y%m%d%H%M%S'), price=px, prev=10,
                    op=10, hi=max(10,px)+.01, lo=min(10,px)-.01, amount=cash, volume=cash/1000, d=px/10-1)
    data = {k:one(k,9.95,100e6+step*1e6) for k in POOL}
    for k in NAMES:
        px = [10.08,10.1,10.2,10.27][step] if follow else 10.27
        data[k] = one(k,px,100e6+step*4e6)
    data[A] = one(A,[10.10,10.43,10.5,10.6][step],200e6+step*12e6)
    data[B] = one(B,[10.1,10.12,10.17,10.3][step] if follow else 10.3,300e6+step*40e6)
    data['510300'] = one('510300',10,800e6+step*20e6)
    return data


def cuts(at=T, follow=True):
    frames = []
    for step in range(4):
        now = at-timedelta(minutes=(3-step)*5)
        frames.append((now,p.pulse_quotes(tape(now,step,follow),now)))
    return frames


def flow(at=T, key=A, moves=None):
    times = [at-timedelta(minutes=i) for i in range(16,0,-1)]
    base = (times[0].hour*60 + times[0].minute)*50_000
    values = [base]
    for move in (moves or [50_000]*15):
        values.append(values[-1]+move)
    rows = [f'{time:%Y-%m-%d %H:%M},{v},{-v},0,{v},0' for time,v in zip(times,values)]
    return dict(code=key, klines=rows)


def check(at=T, raw=None, prior=None, q=None):
    if q is None:
        q = p.pulse_quotes(tape(at,3),at).get(A)
    return p.pulse_check(raw if raw is not None else flow(at),A,at,q,prior)


class EmptyThemes:
    def current(self,*args):
        return {}


def sequence(desk, end=T, topics=None):
    for i in range(7):
        at = end-timedelta(seconds=(6-i)*150)
        desk.fetch = lambda k:flow(at,k)
        result = desk.run(at,tape(at,i//2),CTX,topics or [],dict(code=A))
    return result


class Core(unittest.TestCase):
    def group(self,frames):
        return p.pulse_group('组甲','行业',NAMES,frames,0)

    def test_lead_and_anchor(self):
        g=self.group(cuts())
        self.assertEqual(g['leader']['code'], A)
        self.assertEqual(g['leader']['followers'],9)
        self.assertEqual(g['leader']['peers'],9)
        self.assertEqual(g['anchor']['code'], B)
        self.assertEqual(g['anchor']['ranks'], [1,1,1])

    def test_leader_without_followers(self):
        g=self.group(cuts(follow=False))
        self.assertIsNone(g['leader'])
        self.assertEqual(g['following'],0)

    def test_late_strength_alone(self):
        f=cuts()
        q=f[1][1][A]
        from dataclasses import replace
        f[1][1][A]=replace(q,px=10.11)
        self.assertIsNone(self.group(f)['leader'])

    def test_no_locked_or_risk_candidates(self):
        from dataclasses import replace
        f=cuts()
        f[-1][1][A]=replace(f[-1][1][A],hi=10.6,lo=10.6)
        self.assertIsNone(self.group(f)['leader'])
        f=cuts()
        for _,chunk in f:
            chunk[B]=replace(chunk[B],name='ST测试')
        self.assertIsNone(self.group(f)['anchor'])

    def test_large_turnover_falling(self):
        from dataclasses import replace
        f=cuts()
        f[-1][1][B]=replace(f[-1][1][B],px=9.8)
        self.assertIsNone(self.group(f)['anchor'])

    def test_one_interval_not_three(self):
        from dataclasses import replace
        f=cuts()
        f[1][1][B]=replace(f[1][1][B],amount=300e6)
        self.assertIsNone(self.group(f)['anchor'])

    def test_missing_member_or_benchmark(self):
        f=cuts()
        f[1][1].pop('510300')
        self.assertIsNone(self.group(f)['leader'])
        f=cuts()
        f[2][1].pop(B)
        self.assertEqual(self.group(f)['n'],9)
        self.assertIsNone(self.group(f)['leader'])

    def test_coverage_and_weak_group(self):
        g=p.pulse_group('题材','题材',NAMES|{'000001','000002','000003'},cuts(),0)
        self.assertIsNone(g['leader'])
        self.assertIsNone(p.pulse_group('组甲','行业',NAMES,cuts(),.04)['anchor'])

    def test_quote_reject(self):
        for edit in [dict(amount=float('nan')),dict(volume=0),dict(code=B),
                     dict(stamp='20261228100700'),dict(stamp='20261228101100'),dict(volume=100)]:
            q=dict(tape(T,3)[A],**edit)
            self.assertNotIn(A,p.pulse_quotes({A:q},T))

    def test_missing_theme_is_not_industry(self):
        topic=dict(name='组甲',free=2,members=[A,B])
        result=sequence(p.PulseDesk(POOL,themes=EmptyThemes()),topics=[topic])
        self.assertIsNone(result['groups'][0]['leader'])
        self.assertEqual(result['groups'][1]['leader']['code'],A)

    def test_board_pages_and_duplicates(self):
        def good(path,params):
            if params['fs'].startswith('m:'):
                return dict(total=500,diff=[dict(f12='BK1001',f14='组甲')])
            return dict(total=10,diff=[dict(f12=k,f14=k) for k in NAMES])
        self.assertEqual(p.pulse_baskets(['组甲'],good)['组甲'][1],NAMES)
        self.assertFalse(p.pulse_baskets(['组甲 '],good))
        with self.assertRaises(ValueError):
            p.pulse_list('b:BK1001',get=lambda *args:dict(total=11,diff=[dict(f12=A,f14='甲')]))
        with self.assertRaises(ValueError):
            p.pulse_list('b:BK1001',get=lambda *args:dict(total=501,diff=[]))

    def test_role_overlap_is_not_two_confirmations(self):
        from dataclasses import replace
        frames=cuts()
        for step,(_,qs) in enumerate(frames):
            qs[A]=replace(qs[A],amount=200e6+step*65e6)
        g=self.group(frames)
        self.assertEqual(g['leader']['code'],A)
        self.assertEqual(g['anchor']['code'],A)

    def test_not_enough_topic_overlap(self):
        data=EmptyThemes()
        data.current=lambda *args:{'外部':('BK1001',NAMES)}
        topic=dict(name='外部',free=2,members=[A,'000002'])
        result=sequence(p.PulseDesk(POOL,themes=data),topics=[topic])
        self.assertEqual(result['groups'][0]['total'],0)

    def test_deduplicate_targets(self):
        baskets=EmptyThemes()
        baskets.current=lambda *args:{'题材':('BK1001',NAMES)}
        topic=dict(name='题材',free=2,members=[A,B])
        result=sequence(p.PulseDesk(POOL,themes=baskets),topics=[topic])
        self.assertEqual([x['kind'] for x in result['groups']],['题材','行业'])
        self.assertEqual(len(result['flows']),2)
        self.assertEqual(len(result['flows'][0]['roles']),3)
        self.assertEqual(result['flows'][0]['state'],'sustained')

    def test_archive_and_gates(self):
        desk=p.PulseDesk(POOL,themes=EmptyThemes())
        tail=T.replace(hour=14,minute=55)
        sequence(desk,tail)
        close=tail.replace(hour=15,minute=45)
        record=desk.run(close,{},CTX,[])
        self.assertEqual(record['mode'],'recap')
        self.assertTrue(p.pulse_fresh(record,close))
        self.assertFalse(p.pulse_fresh(record,close+timedelta(days=1)))
        self.assertIsNone(desk.run(close,{},CTX,[],stop=True))

    def test_cross_session_reset(self):
        desk=p.PulseDesk(POOL,themes=EmptyThemes())
        result=sequence(desk)
        self.assertTrue(p.pulse_fresh(result,T+timedelta(seconds=180)))
        self.assertFalse(p.pulse_fresh(result,T+timedelta(seconds=181)))
        noon=T.replace(hour=12)
        self.assertIsNone(desk.run(noon,{},CTX,[]))
        late=T.replace(hour=13)
        self.assertEqual(desk.run(late,tape(late,3),CTX,[])['cuts'],[])
        self.assertFalse(desk.previous)

    def test_no_flow_feed(self):
        desk=p.PulseDesk(POOL,themes=EmptyThemes())
        sequence(desk)
        desk.fetch=lambda k: (_ for _ in ()).throw(TimeoutError())
        at=T+timedelta(minutes=2)
        r=desk.run(at,tape(at,3),CTX,[],dict(code=A))
        self.assertTrue(r['flows'])
        self.assertTrue(all(x['state']=='missing' for x in r['flows']))
        self.assertFalse(desk.previous)


class Minutes(unittest.TestCase):
    def test_two_rounds(self):
        a,old=check()
        self.assertEqual(a['state'],'pending')
        self.assertEqual(a['bins'],[250000]*3)
        b,_=check(T+timedelta(minutes=2),prior=old)
        self.assertEqual(b['state'],'sustained')

    def test_duplicate_or_revision(self):
        old=check()[1]
        self.assertEqual(check(prior=old)[0]['state'],'stale')
        at=T+timedelta(minutes=1)
        self.assertEqual(check(at,flow(at,moves=[60_000]*15),old)[0]['state'],'revised')

    def test_reversal(self):
        for moves in [[60000]*10+[-50000]*5,[80000]*13+[-10000,-5000]]:
            self.assertEqual(check(raw=flow(moves=moves))[0]['state'],'out')

    def test_spike_and_small(self):
        self.assertEqual(check(raw=flow(moves=[2e6]+[50000]*14))[0]['state'],'burst')
        self.assertEqual(check(raw=flow(moves=[500]*15))[0]['state'],'mixed')
        self.assertEqual(check(raw=flow(moves=[0,0,0,1e5,1e5]*3))[0]['state'],'burst')

    def test_stale_and_malformed(self):
        data=flow()
        rows=data['klines']
        for sample in [rows[::-1],rows[:-1],rows[:4]+rows[3:],rows[:3]+rows[4:],
                       [rows[0].replace('2026','2025')]+rows[1:],
                       [rows[0].split(',')[0]+',NaN,0,0,0,0']+rows[1:],
                       [rows[0].split(',')[0]+',1000,0,0,1,0']+rows[1:],
                       flow(T-timedelta(minutes=1))['klines'],flow(T+timedelta(minutes=2))['klines']]:
            self.assertEqual(check(raw=dict(data,klines=sample))[0]['state'],'missing')
        self.assertEqual(check(raw=flow(key=B))[0]['state'],'missing')

    def test_earliest_and_lunch(self):
        for hour,minute in [(9,46),(13,16),(12,0),(15,0)]:
            self.assertEqual(check(T.replace(hour=hour,minute=minute))[0]['state'],'missing')
        for hour,minute in [(9,47),(13,17)]:
            self.assertEqual(check(T.replace(hour=hour,minute=minute))[0]['state'],'pending')

    def test_no_unfinished_minute(self):
        data=flow()
        data['klines'].append(f'{T:%Y-%m-%d %H:%M},-1000,0,0,-1000,0')
        self.assertEqual(check(raw=data)[0]['state'],'pending')

    def test_frozen_latest_money(self):
        self.assertEqual(check(raw=flow(moves=[50000]*13+[0,0]))[0]['state'],'mixed')
        self.assertEqual(check(raw=flow(moves=[50000]*13+[10000,-30000]))[0]['state'],'out')

    def test_partial_overlap_cannot_confirm(self):
        old=check()[1]
        self.assertEqual(check(T+timedelta(minutes=5),prior=old)[0]['state'],'pending')

    def test_reset_on_missing_data(self):
        desk=p.PulseDesk(POOL,themes=EmptyThemes())
        sequence(desk)
        self.assertTrue(desk.previous)
        item=desk.run(T+timedelta(seconds=95),tape(T,3),CTX,[],dict(code=A))
        self.assertFalse(desk.previous)
        self.assertFalse(item['flows'])
        self.assertFalse(item['groups'])

    def test_price_divergence(self):
        from dataclasses import replace
        at=T+timedelta(minutes=2)
        q=replace(p.pulse_quotes(tape(at,3),at)[A],px=9.9)
        self.assertEqual(check(at,prior=check()[1],q=q)[0]['state'],'weak')


class Integration(unittest.TestCase):
    def setUp(self):
        self.e=types.ModuleType('combined')
        exec(assemble.engine()[1],self.e.__dict__)

    def test_build_and_version_guard(self):
        with TemporaryDirectory() as d:
            d=Path(d)
            server=d/'server.py'
            server.write_text('pass\n')
            with self.assertRaises(ValueError):
                assemble.stage(d/'failed',d)
            self.assertFalse((d/'failed').exists())
            server.write_text('# test\n'+assemble.engine()[0])
            assemble.stage(d/'stage',d)
            self.assertIn('2026-12-26.11',(d/'stage/server.py').read_text())
            self.assertIn('2026-12-26.11',(d/'stage/index.html').read_text())
            self.assertNotIn('PulseDesk',server.read_text())

    def test_full_cycle_no_trade_and_ttl(self):
        e=self.e
        desk=e.Desk(POOL)
        desk.pulse.themes=EmptyThemes()
        days=[((T-timedelta(days=59-i)).date().isoformat(),) for i in range(60)]
        for i in range(7):
            at=T-timedelta(seconds=(6-i)*150)
            desk.pulse.fetch=lambda key:flow(at,key)
            with patch.object(e,'now',return_value=at),patch.object(e,'bars',return_value=days),\
                 patch.object(e,'quotes',return_value=tape(at,i//2)),patch.object(e,'themes',return_value=e.recap()):
                desk.run()
                daily=desk.get(True)['daily']
                self.assertIsNone(daily['candidate'])
                self.assertIsNone(daily['watch'])
                self.assertFalse(daily['paper']['eligible'])
                self.assertFalse(desk.paper.pending)
        self.assertEqual(daily['pulse']['groups'][0]['leader']['code'],A)
        self.assertEqual(len(daily['pulse']['flows']),2)
        with patch.object(e,'now',return_value=T+timedelta(seconds=181)):
            self.assertIsNone(desk.get()['analysis']['pulse'])
            self.assertIsNone(desk.get(True)['daily']['pulse'])
        with patch.object(e,'now',return_value=T+timedelta(minutes=13)):
            self.assertIsNone(desk.get()['analysis'])
            self.assertIsNone(desk.get(True)['daily']['pulse'])


if __name__ == '__main__':
    unittest.main()
