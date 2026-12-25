# v0.8 2026-12-25. Synthetic tests, no broker or production data.
import unittest
from unittest.mock import patch
import engine as e
def quote(k='600001',price=10,prev=10,op=10):
    return dict(code=k,name='测试',prev=prev,op=op,price=price,lo=min(op,price),hi=max(op,price),d=price/prev-1,amount=90000000)
def enter():
    p=e.Paper();p.pending=('600001',10,'low')
    p.advance('2026-12-25','2026-12-24',{'600001':quote()})
    return p
class Rules(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(e.nextday('2026-12-25'),'2026-12-28')
        self.assertEqual(e.nextday('2026-12-31'),'2027-01-04')
        self.assertEqual(e.nextday('2027-02-04'),'2027-02-15')
    def test_budget(self):
        for cents in range(300,2901):
            n,limit=e.size(cents/100)
            self.assertLessEqual(e.fill_cost(limit,n,False),3000)
            self.assertEqual(n%100,0)
            self.assertLessEqual(n*limit*.042+13,150)
    def test_no_data(self):
        self.assertIsNone(e.context({'600001':'group'},{}))
        self.assertFalse(e.safe(dict(quote(),name='ST样例')))
    def test_missing(self):
        p=enter();p.advance('2026-12-28','2026-12-25',{})
        self.assertTrue(p.public()['stop'])
    def test_jump(self):
        p=e.Paper();p.pending=('600001',10,'low')
        p.advance('2026-12-25','2026-12-24',{'600001':quote(op=10.2)})
        self.assertFalse(p.open)
    def test_t1_and_idempotent(self):
        p=enter();p.advance('2026-12-25','2026-12-24',{'600001':quote(price=11)})
        self.assertEqual(p.open['600001']['age'],1);self.assertFalse(p.closed)
    def test_stop_first(self):
        p=enter();p.advance('2026-12-28','2026-12-25',{'600001':dict(quote(),lo=9.5,hi=11)})
        self.assertLess(p.public()['net'],0)
    def test_block(self):
        p=enter();p.advance('2026-12-28','2026-12-25',{'600001':quote(op=9,price=9)})
        self.assertFalse(p.closed)
        p.advance('2026-12-29','2026-12-28',{'600001':quote(op=9.1,price=9.25,prev=9)})
        self.assertEqual(p.closed[0]['days'],3)
    def test_expiry(self):
        p=enter();prev='2026-12-25'
        for _ in range(4):
            day=e.nextday(prev);p.advance(day,prev,{'600001':quote()});prev=day
        self.assertEqual(p.closed[0]['days'],5)
    def test_halt(self):
        p=enter();p.closed=[dict(net=-1)]*3;self.assertTrue(p.public()['stop'])
        p.closed=[];p.dd=.05;self.assertTrue(p.public()['stop'])
    def test_expired(self):
        p=e.Desk({});p.publish(e.now()-e.dt.timedelta(minutes=13),'observe','ok',pick={'code':'000001'})
        self.assertIsNone(p.get()['daily']['watch']);self.assertEqual(p.get()['daily']['status'],'pause')
    def test_observation(self):
        dates=[str(i) for i in range(60)]
        b=[(str(i),9+i*.02,9+i*.02,12,8,1000000) for i in range(60)]
        b[-1]=('59',10,10.1,10.3,9.8,1000000)
        q=quote(price=10.1,prev=10.16)
        self.assertEqual(e.assess(q,b,dates,'low')['model'],'low')
        self.assertIsNone(e.assess(q,b[:-1],dates,'low'))
    def test_partial(self):
        p=e.Desk({'600001':'x'});t=e.dt.datetime(2026,12,25,18,tzinfo=e.SH)
        with patch.object(e,'now',return_value=t),patch.object(e,'bars',return_value=[]):
            p.run();self.assertEqual(p.get(True)['daily']['status'],'pause')
            self.assertNotIn('market',p.get(True));self.assertIsNone(p.get(True)['daily']['candidate'])
if __name__=='__main__':unittest.main()
