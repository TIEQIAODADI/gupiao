"""Boundary fixtures never enter market results. Run after the real replay."""
import unittest
from types import SimpleNamespace
import numpy as np
import pandas as pd
from signals import Research, single, improvement, triggers, above_ma, old
from research import choose, REPORT, compare_previous


class Rules(unittest.TestCase):
    def test_q4_requires_both_filings(self):
        reports={6:dict(pub_date='2023-10-30',deducted_net_profit=8),
                 7:dict(pub_date='2024-04-26',deducted_net_profit=12)}
        self.assertEqual(single(reports,7),('2024-04-26',4))
        del reports[6]
        self.assertIsNone(single(reports,7))

    def test_turn_and_acceleration(self):
        q={8:('2024-04-20',14),4:('2023-04-28',10),7:('2024-04-25',8),3:('2023-04-18',10)}
        self.assertEqual(improvement(q,8,'2024-04-25'),(False,False,False))
        self.assertEqual(improvement(q,8,'2024-04-26'),(True,False,True))
        q[7]=('2024-04-25',12)
        self.assertEqual(improvement(q,8,'2024-04-26'),(False,True,True))
        q[7]=('2024-04-25',15)
        self.assertEqual(improvement(q,8,'2024-04-26'),(False,True,False))
        q[4]=('2023-04-28',-10)
        self.assertFalse(improvement(q,8,'2024-04-26')[2])

    def test_two_declines_require_adjacency(self):
        q={3:('2023-04-18',10),4:('2023-04-28',10),7:('2024-04-25',9)}
        self.assertFalse(triggers(q)[-1][-1])
        q[8]=('2024-04-26',8)
        self.assertEqual(triggers(q)[-1][-1],'two_declines')
        q[8]=('2024-04-26',-1)
        self.assertEqual(triggers(q)[-1][-1],'loss')

    def test_review_after_publication(self):
        m=SimpleNamespace(days=np.array(['2025-06-03','2025-06-04','2025-06-05',
            '2025-06-06','2025-06-09','2025-06-10','2025-06-11']))
        m.risk_events=lambda code:[('2025-06-05',5,'loss')]
        fn=Research.early_exit.__wrapped__
        self.assertEqual(fn(m,'600000.SH',0,6)[0],4)
        self.assertEqual(fn(m,'600000.SH',0,3)[2],'annual')
        m.risk_events=lambda code:[('2025-06-05',5,'loss'),('2025-06-10',6,'')]
        self.assertEqual(fn(m,'600000.SH',0,6)[0],4)

    def test_no_future_ma(self):
        prices=np.arange(1.,251.)
        self.assertFalse(above_ma(prices,218))
        self.assertTrue(above_ma(prices,219))
        prices[220:]=0
        self.assertTrue(above_ma(prices,219))
        prices[0]=np.nan
        self.assertFalse(above_ma(prices,219))

    def test_market_slots_preserve_budget(self):
        rows=pd.DataFrame([dict(key=str(600000+k),sector=str(k),px=10,score=5-k,
                                value=True,history=True) for k in range(5)])
        m=SimpleNamespace(idx=np.arange(210.,0,-1),days=['2025-06-03']*210,
                          june={2025:209},frames={2025:rows})
        for rule,n in [('value',5),('rank_guard',2),('history_guard',2),('value_three',3)]:
            picks,_=choose(m,rule,2025,15000,15000,{},5,'')
            self.assertEqual(len(picks),n)
            self.assertTrue(all(100<=qty<=200 for _,qty in picks))

    def test_auction_halts_and_bands(self):
        for p,buy,sell in [(np.nan,False,False),(9,False,False),(10,True,True),(11,False,True)]:
            bar=dict(open=p,down_limit=9,up_limit=11)
            self.assertEqual(old.tradable(bar,True),buy)
            self.assertEqual(old.tradable(bar,False),sell)


class Outputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=pd.read_csv(REPORT/'results.csv')
        cls.t=pd.read_csv(REPORT/'trades.csv')

    def test_controls(self):
        compare_previous(self.r)
        self.assertFalse(self.r.duplicated(['month','model','period','bp','initial']).any())

    def test_trading_days(self):
        t=self.t
        self.assertTrue(((t.signal<t.entry)&(t.entry<t.exit)&(t.exit>=t.due)).all())
        fast=t[t.reason!='annual']
        self.assertTrue((fast.release<fast.due).all())
        self.assertTrue(t.code.str.startswith(old.PREFIX).all())
        self.assertFalse(t.duplicated(['period','model','year','sector']).any())
        self.assertGreater(t.delay.max(),0)

    def test_annual_and_trades(self):
        years=pd.read_csv(REPORT/'annual.csv')
        principal=self.r.query('month==6 and bp==5 and initial==15000').set_index(['period','model'])
        for k,rows in years.groupby(['period','model']):
            s=principal.loc[k]
            t=self.t[(self.t.period==k[0])&(self.t.model==k[1])]
            self.assertEqual(len(t),s.n)
            self.assertEqual((t.net>0).sum(),s.wins)
            self.assertAlmostEqual(t.net.sum()/150,s.return_pct,places=4)
            self.assertAlmostEqual(((1+rows.return_pct/100).prod()-1)*100,s.return_pct,places=3)
            self.assertEqual(t.delay.sum(),s.blocked_days)

    def test_rolling_ties_to_later_window(self):
        x=pd.read_csv(REPORT/'rolling.csv')
        self.assertEqual(len(x),40)
        for r in x[x.start==2021].itertuples():
            match=self.r[(self.r.model==r.model)&(self.r.month==6)&(self.r.bp==5)&
                         (self.r.initial==15000)&(self.r.period=='later')].iloc[0]
            self.assertEqual(match.dd_pct,r.dd_pct)
            self.assertEqual(match.cagr_pct,r.cagr_pct)

    def test_slippage_reconciliation(self):
        for r in pd.read_csv(REPORT/'slippage.csv').itertuples():
            self.assertLess(r.fixed_net,r.original_net)
            match=self.r[(self.r.model==r.model)&(self.r.month==6)&(self.r.bp==10)&
                         (self.r.initial==15000)&(self.r.period=='later')].iloc[0]
            self.assertAlmostEqual(r.reselected_net/150,match.return_pct,places=4)

    def test_same_close_cannot_leak(self):
        m=SimpleNamespace(raw={'stock':{7:dict(pub_date='2025-05-02',net_profit=31)}})
        self.assertTrue(np.isnan(Research.annual(m,'stock',1,'2025-05-02')))
        self.assertEqual(Research.annual(m,'stock',1,'2025-05-03'),31)

    def test_omit_one(self):
        e=pd.read_csv(REPORT/'exclusions.csv')
        for model,rows in e.groupby('model'):
            t=self.t[(self.t.period=='later')&(self.t.model==model)]
            self.assertEqual(set(rows.excluded),set(t.code))
            self.assertEqual(rows[rows.top].excluded.item(),t.groupby('code').net.sum().idxmax())


if __name__=='__main__':unittest.main()
