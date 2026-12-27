"""2026-12-27 v0.13 · offline regression and independent arithmetic on frozen study outputs."""
import csv
import datetime as dt
import json
import math
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import release

sys.path.insert(0,str(release.v12.BASE))
import test_pulse as sample
sys.path.pop(0)
old,source=release.engine()
ns=types.ModuleType('engine13')
exec(source,ns.__dict__)
A,B=sample.A,sample.B
DAY=['2026-12-25','2026-12-28','2026-12-29','2026-12-30','2026-12-31']
T=sample.T
GOOD=dict(breadth=.60,rate=.20,premium=.01)
BAD=dict(breadth=.29,rate=.40,premium=-.01)
NEUTRAL=dict(breadth=.45,rate=.30,premium=0)
TOPIC=dict(name='合成主题',members=[A,B,'600002'],n=3,free=3,ladder=[2,1,0],height=2,names=['合成样例'])
FLOW=dict(code='BK1234',name=TOPIC['name'],net=100,net5=200,positive=3,day=DAY[2])


def day_at(i):
    return dt.datetime.fromisoformat(DAY[i]+'T16:00:00+08:00')


def prior(i,state=GOOD):
    return dict(state,day=DAY[i],themes=[dict(name=TOPIC['name'],members=[A,B],free=2)])


def setup_lens():
    desk=ns.Desk(sample.POOL)
    desk.closes=[prior(0),prior(1)]
    desk.paper.day=DAY[2]
    quotes=sample.tape(day_at(2),3)
    ctx=ns.context(desk.pool,quotes)
    ctx.update(ns.heat(desk.pool,quotes,[]))
    ctx.update(GOOD)
    ctx.update(rise=24,fall=16,flat=0)
    feed=dict(topics=[TOPIC],prior=[],_received=day_at(2))
    desk.pulse.themes=types.SimpleNamespace(current=lambda *a:{TOPIC['name']:('BK1234',set([A,B]))})
    with patch.object(ns,'money_feed',return_value=FLOW):
        lens=ns.market_lens(desk,DAY[:3],quotes,ctx,feed,day_at(2),True)
    desk.publish(day_at(2),'empty','合成',DAY[2],ctx,[TOPIC],[dict(code='510300',name='沪深300',d=0)],
                 stage='收盘',analysis=dict(lens=lens))
    return desk


def settle(desk,i):
    at=day_at(i)
    days=[at.date()]
    while len(days)<60:
        d=days[0]-dt.timedelta(days=1)
        if d.weekday()==6:d-=dt.timedelta(days=2)
        days.insert(0,d)
    cal=[(d.isoformat(),10,10,10.1,9.9,1e6) for d in days]
    quotes=sample.tape(at,3)
    quotes['510300'].update(price=10)
    for k in desk.paper.open:
        quotes[k].update(prev=10,price=10,op=10,lo=9.9,hi=10.1)
    desk.topic={DAY[i]:dict(ns.recap(),_received=at)}
    def heat(*a):return dict(limit=12,broken=8,rate=.40,premium=-.01)
    desk.feedlock.acquire()
    try:
        with patch.multiple(ns,now=lambda:at,quotes=lambda *a:quotes,heat=heat,bars=lambda *a:cal,
                            money_feed=lambda *a:None,select=lambda *a:([],0,0,'low')):
            assert desk.run()==300
            return desk.get(True)
    finally:
        desk.feedlock.release()


class Market(unittest.TestCase):
    def test_phases(self):
        for current,prev,expected in [(GOOD,GOOD,'主升'),(GOOD,NEUTRAL,'启动'),(BAD,BAD,'退潮'),
                                      (BAD,GOOD,'分歧'),(NEUTRAL,BAD,'分歧'),(BAD,None,'待核实')]:
            self.assertEqual(ns.classify_market(current,prev)[0],expected)

    def test_incomplete_records_not_counted(self):
        for key in ('premium','rate'):
            self.assertEqual(ns.classify_market(dict(BAD,**{key:None}),BAD)[0],'待核实')
        self.assertNotEqual(ns.classify_market(dict(NEUTRAL,breadth=.20),BAD)[0],'退潮')

    def test_expired_feed(self):
        desk=ns.Desk(sample.POOL)
        desk.closes=[prior(0)]
        old=dict(topics=[TOPIC],_received=day_at(1)-dt.timedelta(minutes=4))
        lens=ns.market_lens(desk,DAY[:2],{'510300':{'d':0}},BAD,old,day_at(1),True)
        self.assertEqual(lens['topics'],[])
        self.assertEqual(lens['phase'],'待核实')

    def test_no_noncontiguous_history(self):
        desk=ns.Desk(sample.POOL)
        desk.closes=[prior(0)]
        lens=ns.market_lens(desk,DAY[:3],{},BAD,{},day_at(2),True)
        self.assertIsNone(lens['prior'])
        self.assertEqual(len(lens['trace']),1)

    def test_verified_mainline(self):
        lens=setup_lens().last['analysis']['lens']
        t=lens['topics'][0]
        self.assertEqual((t['days'],t['label'],t['new']),(3,'主线候选',1))
        self.assertEqual(t['flow']['code'],'BK1234')

    def test_insufficient_theme_evidence(self):
        tape=sample.tape(T,3)
        history=[prior(0),prior(1)]
        for group,records,quotes,flow in [(TOPIC,history,tape,None),(TOPIC,history[:1],tape,FLOW),
                (TOPIC,history,tape,dict(FLOW,net5=90)),(dict(TOPIC,ladder=[3,0,0]),history,tape,FLOW),
                (dict(TOPIC,members=[A,B]),history,tape,FLOW),(TOPIC,history,{},FLOW)]:
            self.assertNotEqual(ns.topic_check(group,records,quotes,0,flow)['label'],'主线候选')

    def test_board_code_and_identity(self):
        desk=ns.Desk(sample.POOL)
        for members,name in [({A,B},'不匹配'),({A},TOPIC['name'])]:
            desk.pulse.themes=types.SimpleNamespace(current=lambda *a:{TOPIC['name']:('BK1234',members)})
            with patch.object(ns,'money_feed',return_value=dict(FLOW,name=name)):
                self.assertFalse(ns.verified_funds(desk,[TOPIC],DAY[:3],T))

    def test_locked_signal_and_settlement_before_gate(self):
        desk=ns.Desk(sample.POOL)
        desk.paper.pending=(A,10,'low')
        desk.paper.advance(DAY[1],DAY[0],{A:dict(code=A,op=10,name='样例',price=10,hi=10.1,lo=9.9,prev=10)})
        desk.closes=[prior(1,BAD)]
        data=settle(desk,2)['daily']
        self.assertEqual(data['status'],'empty')
        self.assertTrue(data['lens']['gated'])
        self.assertIsNone(data['candidate'])
        self.assertIsNone(desk.paper.pending)
        self.assertEqual(desk.paper.open[A]['age'],2)
        self.assertTrue(settle(desk,2)['daily']['lens']['gated'])
        self.assertEqual(desk.paper.open[A]['age'],2)

    def test_v12_restore_and_new_window(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'book'
            legacy=types.ModuleType('legacy')
            exec(old[-1],legacy.__dict__)
            d=legacy.Desk(sample.POOL,path)
            d.paper.advance(DAY[0],'2026-12-24',{})
            d.paper.peak=15100
            d.store.save(d)
            new=ns.Desk(sample.POOL,path)
            self.assertEqual(new.paper.peak,15100)
            self.assertTrue(new.store.restored)
            self.assertFalse(settle(new,1)['daily']['lens']['gated'])
            again=ns.Desk(sample.POOL,path)
            self.assertEqual(again.closes[-1]['day'],DAY[1])
            data=settle(again,2)['daily']
            self.assertTrue(data['lens']['gated'])
            self.assertTrue(legacy.Desk(sample.POOL,path).store.restored)

    def test_bad_history_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            d=ns.Desk(sample.POOL,Path(folder)/'book')
            d.closes=[prior(2)]
            d.store.save(d)
            self.assertTrue(d.store.fault)

    def test_private_service_builds(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            for i,base in enumerate(old):
                (root/'server.py').write_text(base)
                out=root/str(i)
                release.stage(out,root)
                self.assertIn(release.bind(source),(out/'server.py').read_text())
                self.assertIn('20261227v13',(out/'index.html').read_text())
            (root/'server.py').write_text('unrecognized')
            with self.assertRaises(ValueError):release.stage(root/'bad',root)


def alert_snapshot(at=T):
    obs=ns.pulse_quotes(sample.tape(at,3),at)
    q=obs[A]
    obs[A]=ns.PulseQuote(at,q.name,10.02,10,10,10.6,10,q.amount,10.1)
    return obs,dict(groups=[],flows=[dict(code=A,state='out',end=(at-dt.timedelta(minutes=1)).strftime('%H:%M'))])


class Guard(unittest.TestCase):
    def setUp(self):
        self.state={}
        self.group=dict(name='行业',leader=dict(code=A,name='合成甲'),anchor=dict(code=B))
        ns.follow_leaders(self.state,[self.group],{},sample.tape(T,3),T)

    def check(self,at,missing=False):
        obs,payload=alert_snapshot(at)
        if missing:payload['flows'][0]['state']='missing'
        ns.evaluate_leaders(self.state,payload,[],obs)
        return payload['guards'][0]

    def test_kept_after_dropping_out(self):
        targets={}
        ns.follow_leaders(self.state,[],targets,sample.tape(T,3),T+dt.timedelta(minutes=15))
        self.assertIn(A,targets)
        ns.follow_leaders(self.state,[],{},sample.tape(T,3),T+dt.timedelta(minutes=31))
        self.assertFalse(self.state)

    def test_persistent_warning(self):
        self.assertEqual(self.check(T)['label'],'转弱观察')
        self.assertEqual(self.check(T)['label'],'转弱观察')
        self.assertEqual(self.check(T+dt.timedelta(seconds=90))['label'],'失效预警')

    def test_missing_breaks_confirmation(self):
        self.check(T)
        self.check(T+dt.timedelta(seconds=90),True)
        self.assertNotEqual(self.check(T+dt.timedelta(seconds=180))['label'],'失效预警')

    def test_timespan_limit(self):
        self.check(T)
        self.assertNotEqual(self.check(T+dt.timedelta(seconds=241))['label'],'失效预警')

    def test_no_self_confirmation(self):
        state={}
        ns.follow_leaders(state,[dict(self.group,anchor=dict(code=A))],{},sample.tape(T,3),T)
        self.assertIsNone(state[A]['anchor'])

    def test_turnover_stall_and_anchor(self):
        from dataclasses import replace
        cuts=sample.cuts()
        q=cuts[-1][1][A]
        prev=cuts[-2][1][A]
        cuts[-1][1][A]=replace(q,px=prev.px,amount=prev.amount+50000000)
        anchor=cuts[-1][1][B]
        cuts[-1][1][B]=replace(anchor,px=9.7,lo=9.65)
        payload={'flows':[dict(code=A,state='mixed',end='10:09')],'groups':[]}
        ns.evaluate_leaders(self.state,payload,cuts,cuts[-1][1])
        self.assertEqual(set(payload['guards'][0]['flags']),{'中军失守开盘价和均价','高位放量滞涨'})

    def test_repeated_risk_removes_leader(self):
        self.check(T)
        obs,payload=alert_snapshot(T+dt.timedelta(seconds=90))
        payload['groups']=[self.group]
        ns.evaluate_leaders(self.state,payload,[],obs)
        self.assertIsNone(self.group['leader'])

    def test_midday_and_expiry_clear_monitor(self):
        d=ns.Desk(sample.POOL)
        at=T.replace(hour=11,minute=29)
        lens=dict(asof=at.isoformat(),day=DAY[1],closed=False)
        d.publish(at,'wait','测试',DAY[1],stage='盘中',analysis=dict(lens=lens))
        with patch.object(ns,'now',return_value=at+dt.timedelta(minutes=2)):
            self.assertIsNone(d.get(True)['daily']['lens'])
            self.assertIsNone(d.get()['analysis']['lens'])

    def test_full_live_and_reset(self):
        pd=ns.PulseDesk(sample.POOL,themes=sample.EmptyThemes())
        row=sample.sequence(pd)
        self.assertTrue(row['guards'])
        self.assertEqual(row['groups'][0]['leader']['code'],A)
        self.assertEqual(row['groups'][0]['anchor']['code'],B)
        pd.reset()
        self.assertFalse(pd.tracked)


class Historic(unittest.TestCase):
    def test_independent_accounting(self):
        records=list(csv.DictReader(release.read('timing.csv').splitlines()))
        for r in json.loads(release.read('timing.json'))['rows']:
            rows=[t for t in records if int(t['bp'])==r['bp'] and (r['group']=='all' or t['model']==r['group'])]
            self.assertEqual(len(rows),2*r['total'])
            for t in rows:
                if not t['reason']:
                    self.assertTrue(t['signal']<t['buy_day']<t['exit_day'])
                    rate=int(t['bp'])/10000
                    cost=100*float(t['buy'])*(1+rate)
                    proceeds=100*float(t['exit_price'])*(1-rate)
                    self.assertAlmostEqual(float(t['net']),round(proceeds*.99949-5-cost*1.00001-5,2),places=2)
            pairs=[(x,y) for x,y in zip(rows[::2],rows[1::2]) if not x['reason'] and not y['reason']]
            self.assertEqual(len(pairs),r['paired'])
            delta=[float(x['net'])-float(y['net']) for x,y in pairs]
            self.assertAlmostEqual(math.fsum(delta),r['delta'])
            self.assertAlmostEqual(math.fsum(delta)-max(delta),r['noTopDelta'])
            for idx,field in enumerate(['pairedLate','pairedEarly']):
                self.assertAlmostEqual(math.fsum(float(z[idx]['net']) for z in pairs),r[field]['net'])


if __name__=='__main__':unittest.main()
