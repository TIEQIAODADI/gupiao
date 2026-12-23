"""2026-12-24 v0.3 | synthetic unit fixtures, no market data."""
import unittest
from desk import Bar, reason, signal, fee, run, report

def bar(v):
    return Bar(v,v,v,v,v,100)

class Tests(unittest.TestCase):
    def test_close(self):
        self.assertFalse(reason([bar(10),Bar(10,10.4,9.4,10,10,1)]))
        self.assertTrue(reason([bar(10),Bar(10,11,9.4,10,10,1)]))
    def test_gap(self):
        self.assertTrue(reason([bar(10),Bar(10,10.5,10,10.5,10.5,1)]))
    def test_flat(self):
        self.assertTrue(reason([bar(10)]*2))
    def test_baseline(self):
        x=[bar(11)]*4+[bar(10),Bar(10,11,10,10.1,10.1,1)]
        self.assertTrue(signal(x,'combined',False))
        self.assertIsNone(signal(x,'quality',False))
    def test_cash(self):
        with self.assertRaises(ValueError):
            report([],{},100,51)
    def test_fees(self):
        self.assertAlmostEqual(fee(5000,True),7.55)
    def test_limit(self):
        x=[bar(11)]*4+[bar(10),Bar(10,10.1,10,10.1,10.1,1)]+list(map(bar,[10,10,9,8.1,7.29]))
        with self.assertRaisesRegex(ValueError,'five days'):
            run(list(range(11)),{'x':x},0,11,'quality',10000,4000)
