"""2026-12-24 v0.6. Synthetic contract tests, never used as price history."""
import datetime as dt
import unittest
from daily import advance_forward,metrics,daily_review,init_forward,size_plan,CN

def confirmed():
    return dict(code='600001',name='测试',sector='样例',day='2026-12-23',close=10,confirm_close=10,limit=9.9,score=82)

def start():
    a=confirmed()
    s=dict(day='2026-12-24',previous='2026-12-23',until='2026-12-25',confirmed=a,prior=a.copy(),
           industries=52,universe=2500,fresh=1)
    s['daily6']=advance_forward(dict(day=s['previous']),s,{},True)
    return dict(meta={'leader':s},holdings=dict(items=[],cash=15000,total_assets=15000,position_pct=0),
                regime=dict(allow_momentum=True),sentiment=dict(date=s['day']),
                trades=dict(open=0,total=0,closed=0,items=[]),ts='2026-12-24 17:00:00')

def ready(d):
    b=d['meta']['leader']['daily6']
    b.update(closed=[60,-30,50,40,-50]*4,net=280,stress=215,dd=.025)
    return d

def step(s,day='2026-12-25',o=10,h=10.2,l=9.8,c=10,y=10):
    nxt=dict(day=day,previous=s['day'],confirmed=None)
    q={'600001':dict(time=day.replace('-','')+'150100',name='测试',price=c,prev=y,open=o,high=h,low=l,volume=100)}
    nxt['daily6']=advance_forward(s,nxt,q,False)
    return nxt

def status(d):
    return daily_review(d,dt.datetime.fromisoformat(d['ts']).replace(tzinfo=CN))

class Decision(unittest.TestCase):
    def test_unverified(self):
        a=status(start())
        self.assertEqual(a['status'],'observe')
        self.assertIsNone(a['candidate'])
    def test_ready(self):
        p=status(ready(start()))['candidate']
        self.assertEqual((p['limit'],p['shares']),(9.9,300))
        self.assertLessEqual(p['loss'],150)
    def test_invalid_account(self):
        d=ready(start())
        for cash in [None,0,float('nan'),15001,50]:
            d['holdings']['cash']=cash
            self.assertIsNone(status(d)['candidate'])
    def test_position(self):
        d=ready(start());d['holdings']['items']=[{}]
        self.assertEqual(status(d)['status'],'pause')
    def test_stale(self):
        self.assertEqual(daily_review(ready(start()),dt.datetime(2026,12,24,17,13,tzinfo=CN))['status'],'wait')
    def test_expire(self):
        d=ready(start());d['ts']='2026-12-25 15:00:00'
        self.assertEqual(status(d)['status'],'wait')
    def test_live(self):
        d=ready(start());d['ts']='2026-12-25 10:00:00'
        self.assertIsNone(status(d)['candidate'])
        s=d['meta']['leader'];s['quote']=dict(time='20261225095900',price=9.95)
        self.assertEqual(status(d)['status'],'review')
        s['quote']['price']=9.30
        self.assertIsNone(status(d)['candidate'])
    def test_inputs(self):
        for key,val in [('name','ST测试'),('limit',9.98),('confirm_close',10.6),('code','688001')]:
            d=ready(start());d['meta']['leader']['confirmed'][key]=val
            self.assertIsNone(status(d)['candidate'])
    def test_risk(self):
        d=ready(start());d['regime']['allow_momentum']=False
        self.assertEqual(status(d)['status'],'pause')
    def test_metrics(self):
        for key,val in [('dd',.05),('stress',0),('net',10),('blocked',True),('closed',[1]*19)]:
            b=ready(start())['meta']['leader']['daily6'];b[key]=val
            self.assertFalse(metrics(b)['eligible'])
    def test_cash(self):
        self.assertIsNone(size_plan(31,15000,15000))
        for x in range(300,3001,13):
            p=size_plan(x/100,15000,3000)
            if p:self.assertTrue(p['shares']%100==0 and p['cost']<=3000 and p['loss']<=150)

class Exits(unittest.TestCase):
    def setUp(self):self.s=start()['meta']['leader']
    def test_touch(self):
        self.assertIsNone(step(self.s,l=9.9)['daily6']['position'])
    def test_stop_day1(self):
        s=step(self.s,l=9.45,c=9.6)
        self.assertTrue(s['daily6']['position']['pending'])
        b=step(s,'2026-12-28',9.4,10,9.4,9.7,9.6)['daily6']
        self.assertLess(b['net'],0);self.assertIsNone(b['position'])
        self.assertLess(b['stress'],b['net'])
    def test_ambiguous(self):
        b=step(step(self.s),'2026-12-28',10,10.8,9.3)['daily6']
        self.assertLess(b['net'],0)
    def test_fifth(self):
        s=step(self.s)
        for i in range(28,32):
            s=step(s,'2026-12-'+str(i))
            self.assertEqual(s['daily6']['position'] is None,i==31)
    def test_limit(self):
        b=step(step(self.s),'2026-12-28',9,9,9,9)['daily6']
        self.assertTrue(b['position']['pending'])
    def test_missing(self):
        b=step(step(self.s),'2026-12-28',y=10.2)['daily6']
        self.assertTrue(b['blocked'])
    def test_expired(self):
        self.assertIsNone(step(self.s,'2026-12-28')['daily6']['position'])
    def test_no_rewind(self):
        with self.assertRaises(ValueError):step(self.s,self.s['day'])
