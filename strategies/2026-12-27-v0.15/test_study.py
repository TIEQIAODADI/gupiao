"""v0.15 offline checks. Generated boundary cases never enter research results."""
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
import study as s

FOLDER=Path(__file__).resolve().parent/'report'


class Rules(unittest.TestCase):
    def test_classification_dates(self):
        a=pd.DataFrame([dict(start='2024-01-01',end='2024-12-31')])
        self.assertEqual(len(s.active(a,'2024-01-01')),1)
        self.assertTrue(s.active(a,'2025-01-01').empty)

    def test_limit_and_halt(self):
        for px,buy,sell in [(np.nan,False,False),(9,False,False),(10,True,True),(11,False,True)]:
            bar=dict(open=px,up_limit=11,down_limit=9)
            self.assertEqual(s.tradable(bar,True),buy)
            self.assertEqual(s.tradable(bar,False),sell)

    def test_budget(self):
        for px in [5.55,27.05,150,500]:
            n=s.lots(3000,px,'2025-06-01',5)
            self.assertEqual(n%100,0)
            if n:
                v=round(px*110+1e-7)/100*1.0005*n
                self.assertLessEqual(v+s.cost(v,'2025-06-01'),3000)
        self.assertEqual(s.lots(3000,50,'2025-06-01',5),0)

    def test_stamp(self):
        self.assertAlmostEqual(s.cost(10000,'2023-08-25',True)-s.cost(10000,'2023-08-28',True),5)

    def test_no_credit_for_unprofitable_base(self):
        a=pd.DataFrame([dict(key=str(600000+i)+'.SH',sector='样本',multiple=10+i,
            roe=.2,roe_old=.13,revenue=100-i,revenue_old=70,net_profit=50,
            net_profit_old=40,deducted_net_profit=35,deducted_net_profit_old=25,
            deducted_net_profit_q=20,deducted_net_profit_q_old=15,ocf_ps=1) for i in range(10)])
        a.loc[0,'deducted_net_profit_old']=-1
        a.loc[1,'key']='300001.SZ'
        q=s.screen(a)
        self.assertEqual(q.index.tolist(),[0,2])
        self.assertEqual(q.both.tolist(),[False,True])

    def test_drawdown(self):
        self.assertAlmostEqual(s.drawdown(np.array([100,200,120,199,201])),.4)


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=pd.read_csv(FOLDER/'results.csv')
        cls.t=pd.read_csv(FOLDER/'trades.csv')
        cls.annual=pd.read_csv(FOLDER/'annual.csv')

    def test_scenarios(self):
        self.assertEqual(len(self.report),288)
        self.assertFalse(self.report.duplicated(['period','model','slots','cap_pct','initial','bp']).any())

    def test_dates(self):
        t=self.t
        self.assertTrue(((t.annual_pub<t.signal)&(t.q1_pub<t.signal)&(t.signal<t.entry)&(t.entry<t.exit)).all())
        self.assertTrue(t.code.str.startswith(s.PREFIX).all())
        self.assertTrue((t.delay>0).any())

    def test_portfolio(self):
        keys=['period','model','slots','cap_pct']
        for idx,row in self.report.query('initial==15000 and bp==5').set_index(keys).iterrows():
            trades=self.t
            periods=self.annual
            for key,x in zip(keys,idx):
                trades=trades[trades[key]==x]
                periods=periods[periods[key]==x]
            self.assertFalse(trades.duplicated(['year','industry']).any())
            self.assertEqual(len(trades),row.n)
            self.assertEqual((trades.net>0).sum(),row.wins)
            self.assertAlmostEqual(trades.net.sum()/150,row.return_pct,places=4)
            self.assertAlmostEqual(((1+periods.return_pct/100).prod()-1)*100,row.return_pct,places=3)

    def test_attribution(self):
        t=self.t.dropna(subset=['double_hit'])
        self.assertTrue((t.double_hit==((t.eps_pct>0)&(t.pe_pct>0))).all())
        np.testing.assert_allclose((1+t.eps_pct/100)*(1+t.pe_pct/100),t.sell/t.buy,rtol=1e-5)

    def test_removal(self):
        t=self.t.query("period=='later' and model=='both' and slots==5")
        row=pd.read_csv(FOLDER/'stress.csv').iloc[0]
        self.assertEqual(t.groupby('code').net.sum().idxmax(),row.excluded)

if __name__=='__main__':unittest.main()
