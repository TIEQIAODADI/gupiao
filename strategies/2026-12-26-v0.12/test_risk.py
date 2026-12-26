"""v0.12 · 2026-12-26 · deterministic fixtures only. No live data or performance claims."""
from pathlib import Path
from tempfile import TemporaryDirectory
import datetime as dt
import os
import sqlite3
import types
import unittest
from unittest.mock import patch

import release

versions, source = release.engine()
ns = types.ModuleType('desk_v12')
exec(source, ns.__dict__)
A,B='600001','000002'
D=['2026-12-25','2026-12-28','2026-12-29','2026-12-30','2026-12-31','2027-01-04','2027-01-05']
POOL={A:'行业'}
WATCH=dict(code=A,name='合成甲',model='low',sector='行业',reason='合成条件')


def row(k=A,**over):
    q=dict(code=k,name='合成甲',prev=10,price=10,op=10,lo=9.9,hi=10.1,
           volume=10000,amount=10000000,d=0,stamp='20261228100000')
    return dict(q,**over)


def held(n=1):
    p=ns.Paper()
    p.pending=(A,10,'low')
    for i in range(1,n+1):
        p.advance(D[i],D[i-1],{A:row()})
    return p


def stamp(day,hour=16):
    return dt.datetime.fromisoformat(day).replace(hour=hour,tzinfo=ns.SH)


def run_close(desk,i,signal=False):
    day=D[i]
    dates=[day]
    while len(dates)<60:
        before=dt.date.fromisoformat(dates[0])-dt.timedelta(days=1)
        if before.weekday()==6:
            before-=dt.timedelta(days=2)
        dates.insert(0,before.isoformat())
    tape=[(d,10,10,10.1,9.9,1000000) for d in dates]
    pick=([dict(WATCH)],1,1,'low') if signal else ([],0,0,'low')
    quotes={k:row(k,stamp=ns.fmt(day)+'150000') for k in (A,'510300')}
    with patch.multiple(ns,now=lambda:stamp(day),bars=lambda k:tape,quotes=lambda *a:quotes,
                        themes=lambda *a:ns.recap(),select=lambda *a:pick,money_feed=lambda *a:None):
        assert desk.run()==300
        return desk.get()


class Plan(unittest.TestCase):
    def test_june_reopening(self):
        self.assertEqual(ns.sessions('2027-06-07'),
                         ['2027-06-07','2027-06-08','2027-06-10','2027-06-11','2027-06-14'])
        self.assertFalse(ns.sessions('2027-06-09'))

    def test_calendar_matches_every_ui_date(self):
        table=release.calendar()
        for i,day in enumerate(table):
            self.assertEqual(ns.sessions(day),table[i:i+5] if i+4<len(table) else [])
        self.assertEqual(ns.sessions(D[1]),D[1:6])
        self.assertFalse(ns.sessions('2028-01-03'))

    def test_reference_price_is_independent_of_close(self):
        prices=[]
        for close in (28.9,29.1):
            p=ns.Paper()
            p.pending=(A,28.9,'low')
            p.advance(D[1],D[0],{A:row(prev=28.9,op=28.9,price=close,lo=28.5,hi=29.3)})
            prices.append(p.open[A]['cost'])
            self.assertEqual(p.open[A]['qty'],100)
        self.assertEqual(prices[0],prices[1])

    def test_opening_limits(self):
        for ref,name,prev,op in [(29.01,'甲',29.01,29),(10,'*ST甲',10,10),
                                (10,'甲',10,0),(10,'甲',10,9.69),(10,'甲',10,10.11),
                                (10,'甲',9.99,10),(10,'甲',10,float('nan'))]:
            self.assertIsNone(ns.opening_order(A,'low',ref,name,prev,op,D[1])[0])
        for op in (9.7,10.1):
            order=ns.opening_order(A,'low',10,'甲',10,op,D[1])[0]
            self.assertEqual(order['qty'],200)
            self.assertLessEqual(order['cost'],3000)
        self.assertIsNone(ns.opening_order(A,'low',10,'甲',10,10,'2027-12-30')[0])

    def test_no_quote_no_entry(self):
        p=ns.Paper()
        p.pending=(A,10,'low')
        p.advance(D[1],D[0],{})
        self.assertFalse(p.open or p.entry['recorded'] or p.pending)

    def test_t_plus_one_stop_before_take_and_idempotence(self):
        p=ns.Paper()
        p.pending=(A,10,'low')
        both={A:row(lo=9.5,hi=10.6)}
        p.advance(D[1],D[0],both)
        p.advance(D[1],D[0],both)
        self.assertEqual(p.open[A]['age'],1)
        p.advance(D[2],D[1],both)
        p.advance(D[2],D[1],both)
        self.assertEqual(len(p.closed),1)
        self.assertEqual(p.closed[0]['reason'],'止损')
        self.assertEqual(p.closed[0]['net'],round(ns.fill_cost(9.6,200,True)-ns.fill_cost(10,200,False),2))

    def test_gap_stop_and_profit(self):
        for quote,px in [(row(op=9.4,lo=9.3),9.4),(row(op=10.7,hi=10.8),10.5),(row(hi=10.6),10.5)]:
            p=held()
            p.advance(D[2],D[1],{A:quote})
            self.assertEqual(p.closed[0]['exit_price'],px)

    def test_normal_day_five(self):
        p=held(4)
        pos=p.public(D[4])['positions'][0]
        self.assertEqual((pos['due'],pos['remaining']),(D[5],1))
        p.advance(D[5],D[4],{A:row()})
        self.assertEqual(p.closed[0]['reason'],'五日到期')
        self.assertEqual(p.closed[0]['days'],5)

    def test_blocked_retry_without_inventing_sale(self):
        p=held(4)
        p.advance(D[5],D[4],{A:row(op=9,lo=9,hi=9,price=9)})
        self.assertTrue(p.stop_reason() and not p.closed and p.open[A]['blocked'])
        self.assertTrue(p.public(D[6])['positions'][0]['overdue'])
        p.pending=(B,10,'low')
        p.advance(D[6],D[5],{A:row(prev=9,op=9.1,price=9.1,lo=9,hi=9.2),B:row(B)})
        self.assertEqual(p.closed[0]['days'],6)
        self.assertFalse(p.entry['recorded'] or p.open)
        self.assertEqual(p.closed[0]['reason'],'受阻后重试')

    def test_floor_regimes(self):
        self.assertEqual(ns.limit_floor(A,'*ST甲',10,'2026-07-03'),9.5)
        self.assertEqual(ns.limit_floor(A,'*ST甲',10,D[0]),9)
        self.assertEqual(ns.limit_floor('300001','ST乙',10,D[0]),8)
        self.assertEqual(ns.limit_floor(A,'甲',10.05,D[0]),9.05)

    def test_partial_quote_batch_rollback_and_retry(self):
        p=held()
        p.pending=(B,10,'low')
        p.advance(D[2],D[1],{A:row(),B:row(B)})
        for second in (None,row(B,prev=9.99),row(B,hi=9.8),row(B,price=float('nan'))):
            quotes={A:row(hi=10.6)}
            if second:quotes[B]=second
            p.advance(D[3],D[2],quotes)
            self.assertTrue(p.error)
            self.assertEqual((len(p.open),p.open[A]['age'],len(p.closed),p.day),(2,2,0,D[2]))
        p.advance(D[3],D[2],{A:row(hi=10.6),B:row(B)})
        self.assertFalse(p.error)
        self.assertEqual((len(p.open),p.open[B]['age'],len(p.closed)),(1,2,1))

    def test_session_gap_requires_review(self):
        p=held()
        p.advance(D[3],D[2],{A:row()})
        self.assertTrue(p.error and p.day==D[1] and p.public(D[6])['positions'][0]['frozen'])

    def test_loss_and_drawdown_guards(self):
        p=ns.Paper()
        p.dd=.05
        self.assertTrue(p.stop_reason())
        p.dd=.0499
        self.assertFalse(p.stop_reason())
        p.closed=[dict(net=-1)]*3
        self.assertTrue(p.stop_reason())


class Flow(unittest.TestCase):
    def test_prior_days_and_positive_count(self):
        for five,positive,ok in [(80,3,False),(100,4,False),(110,2,False),(110,3,True)]:
            flow=dict(day=D[0],code=A,net=100,net5=five,positive=positive)
            self.assertEqual(ns.decision(WATCH,flow)['label']=='重点复核',ok)
            seed=dict(day=D[0],watch=WATCH,close=10,flow=flow,groups=[])
            live=ns.review_watch(seed,{A:row(d=.01,price=10.1),'510300':row('510300')},
                                 dict(breadth=.6),D[1],D[0],'10:00',False)
            self.assertEqual(live['label'],'延续观察' if ok else '价格修复')

    def test_future_timestamps(self):
        seed=dict(day=D[0],watch=WATCH,groups=[],close=10)
        for time in ('100100','100001','095600'):
            quotes={A:row(stamp='20261228'+time),'510300':row('510300')}
            review=ns.review_watch(seed,quotes,{},D[1],D[0],'10:00',False,'20261228100000')
            self.assertEqual(review['label'],'暂停复核')


class Persistence(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'private'/'positions.db'

    def test_full_day_handoff_and_atomic_restore(self):
        desk=ns.Desk(POOL,self.path)
        self.assertEqual(self.path.stat().st_mode&0o777,0o600)
        data=run_close(desk,0,True)
        self.assertEqual(data['daily']['status'],'observe',data['daily'])
        self.assertIsNone(data['daily']['candidate'])
        self.assertFalse(data['daily']['paper']['eligible'])
        rev=desk.store.rev
        restored=ns.Desk(POOL,self.path)
        self.assertTrue(restored.store.restored)
        self.assertEqual(restored.seed['watch']['code'],A)
        run_close(restored,0,False)
        self.assertEqual(restored.store.rev,rev)
        run_close(restored,1,False)
        reopened=ns.Desk(POOL,self.path)
        self.assertTrue(reopened.store.restored)
        self.assertEqual(reopened.paper.open[A]['age'],1)
        self.assertFalse(reopened.paper.pending)
        self.assertEqual(reopened.paper.dd,restored.paper.dd)
        self.assertEqual(reopened.paper.peak,restored.paper.peak)

    def test_blocked_position_restores_and_suppresses_observation(self):
        desk=ns.Desk(POOL,self.path)
        desk.paper=held(4)
        desk.paper.advance(D[5],D[4],{A:row(op=9,price=9,lo=9,hi=9)})
        desk.store.save(desk)
        again=ns.Desk(POOL,self.path)
        self.assertTrue(again.paper.open[A]['blocked'])
        again.publish(stamp(D[6],10),'wait','test',pick=WATCH,stage='盘中',analysis={'pulse':{}})
        self.assertEqual(again.last['daily']['status'],'pause')
        self.assertFalse(again.last['analysis'] or again.last['daily']['watch'])

    def test_same_day_exit_order_is_stable_on_restart(self):
        desk=ns.Desk({A:'行业',B:'行业'},self.path)
        desk.paper=held()
        desk.paper.pending=(B,10,'low')
        desk.paper.advance(D[2],D[1],{A:row(),B:row(B)})
        desk.store.save(desk)
        restored=ns.Desk(desk.pool,self.path)
        for instance in (desk,restored):
            instance.paper.advance(D[3],D[2],{A:row(hi=10.6),B:row(B,lo=9.5)})
            self.assertEqual([t['code'] for t in instance.paper.closed],[A,B])
        self.assertEqual(desk.paper.closed,restored.paper.closed)

    def test_stale_writer_rejected(self):
        writer=ns.Desk(POOL,self.path)
        stale=ns.Desk(POOL,self.path)
        writer.paper=held()
        writer.store.save(writer)
        stale.store.save(stale)
        self.assertTrue(stale.store.fault)
        self.assertIn(A,ns.Desk(POOL,self.path).paper.open)

    def test_inconsistent_pending_rejected(self):
        desk=ns.Desk(POOL,self.path)
        desk.paper.pending=(A,10,'low')
        desk.store.save(desk)
        self.assertTrue(desk.store.fault)
        self.assertFalse(ns.Desk(POOL,self.path).paper.pending)

    def test_wrong_pool(self):
        ns.Desk(POOL,self.path)
        self.assertTrue(ns.Desk({B:'其他'},self.path).store.fault)

    def test_corrupt_or_empty_file_not_reinitialized(self):
        self.path.parent.mkdir()
        for raw in (b'',b'corrupted'):
            self.path.write_bytes(raw)
            desk=ns.Desk(POOL,self.path)
            self.assertTrue(desk.store.fault)
            desk.run()
            self.assertTrue(desk.last['daily']['paper']['unavailable'])
            self.assertIsNone(desk.last['daily']['paper']['net'])
            self.assertEqual(self.path.read_bytes(),raw)

    def test_checksum_mismatch(self):
        ns.Desk(POOL,self.path)
        db=sqlite3.connect(self.path)
        with db:
            db.execute("UPDATE revisions SET payload='{}'")
        db.close()
        self.assertTrue(ns.Desk(POOL,self.path).store.fault)

    def test_private_stage_and_version_guard(self):
        root=self.path.parent.parent
        for i,base in enumerate(versions):
            old=root/'server.py'
            old.write_text(base)
            new=root/str(i)
            release.stage(new,root)
            self.assertEqual(old.read_text(),base)
            self.assertEqual((new/'index.html').read_text(),release.page())
            mod=types.ModuleType('private')
            with patch.dict(os.environ,TRADINGDESK_PAPER_FILE=str(self.path)):
                exec((new/'server.py').read_text(),mod.__dict__)
                desk=mod.Desk(POOL)
                self.assertEqual(desk.store.path,self.path)
                self.assertFalse(desk.store.fault)
        old.write_text('unknown version')
        with self.assertRaises(ValueError):
            release.stage(root/'other',root)
        self.assertFalse((root/'other').exists())


if __name__=='__main__':
    unittest.main()
