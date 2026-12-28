"""2026-12-28 v0.19 • 人工边界样本仅用于逻辑测试，不计入收益。"""
import unittest
from backtest import *
class Cases(unittest.TestCase):
    def test_daily_first(self):
        b=[RPBar(str(i),10,10.1,9.95,10,10,0) for i in range(22)]
        b += [RPBar('d',10.1,10.6,10.1,10.5,20,0),RPBar('t',10.4,10.5,10.08,10.2,10,0)]
        self.assertTrue(rp_daily(b))
        self.assertFalse(rp_daily(b+[b[-1]]))
        b[-1]=b[-1]._replace(v=19)
        self.assertFalse(rp_daily(b))
    def test_minute(self):
        b=[RPBar('2026-12-28 '+t,10,10.12,10,10.08,20,201) for t in RP_ENDS[:6]]
        b+=[RPBar('2026-12-28 '+RP_ENDS[6],10.08,10.09,10.04,10.06,10,100.6),
            RPBar('2026-12-28 '+RP_ENDS[7],10.07,10.13,10.06,10.12,20,202)]
        self.assertIsNone(rp_minute(b[:-1]))
        self.assertEqual(rp_minute(b)['idx'],7)
        with self.assertRaises(ValueError):rp_minute(b[1:])
        with self.assertRaises(ValueError):rp_minute(b+[b[-1]])
        self.assertIsNone(rp_minute(b[:-1]+[b[-1]._replace(v=10)]))
    def test_bad(self):
        with self.assertRaises(ValueError):
            rp_parse([dict(day='2026-12-28 09:35:00',open=10,close=10,high=11,low=9,volume=3,amount=100)],True)
        self.assertFalse(rp_entry_ok(10.1,10))
        self.assertFalse(rp_entry_ok(9.5,10))
    def test_exit(self):
        b=RPBar('x',10,11,9.4,10,1,10)
        self.assertEqual(resolve(b,10,2,10,False)[1],'止损')
        self.assertIsNone(resolve(None,10,5,10,False))
        self.assertIsNone(resolve(b._replace(o=9,l=9),10,5,10,False))
        self.assertEqual(resolve(b,10,6,10,True)[1],'延卖')
    def test_t1(self):
        import backtest as bt
        bt.cal=['a','b','c','d','e','f']
        bt.pos={'b':1}
        bt.tape={'k':{i:RPBar(i,10,11,9.4,10,1,10) for i in bt.cal}}
        bt.signals={'m':defaultdict(list,b=[('a','k',10,10)])}
        r,tr=run('x','m',bt.cal[1:],5)
        self.assertEqual(tr[0][6],'c')
        self.assertLess(r[9],0)
if __name__=='__main__':unittest.main()
