"""Deterministic rule boundaries and reconciliation of the published research."""
import unittest
import numpy as np
import pandas as pd
from types import SimpleNamespace
from features import Panel,Pick,market,allocation,old,cross,low_volume_signal,retested,fiscal,ROOT
from replay import plan,deadline,verify

class Checks(unittest.TestCase):
    def test_fiscal(self):
        self.assertEqual(fiscal(2025,3),2023)
        self.assertEqual(fiscal(2025,5),2024)
        self.assertEqual(fiscal(2025,12),2024)

    def test_calendar(self):
        # Quarter steps must advance into March of the next year.
        obj=SimpleNamespace(first=lambda y,m:(y,m))
        got=Panel.dates_for(obj,2020,6,2021,3)
        self.assertEqual(got,[(2020,6),(2020,9),(2020,12),(2021,3),(2021,6)])
        with self.assertRaises(ValueError):Panel.dates_for(obj,2021,6,2026,24)

    def test_no_future_prices(self):
        index=np.arange(1.,300.)
        self.assertEqual(market(index,220),'bull')
        index[221:]=np.nan
        self.assertEqual(market(index,220),'bull')
        self.assertEqual(market(np.arange(300.,0,-1),220),'bear')
        with self.assertRaises(ValueError):market(index,254)

    def test_weekly(self):
        self.assertTrue(cross(np.array([10.]*19+[9.,11.])))
        self.assertFalse(cross(np.array([10.]*19+[12.,13.])))
        self.assertFalse(cross(np.array([10.]*19+[np.nan,12.])))

    def test_volume(self):
        v=np.array([100.]*20+[150.])
        self.assertTrue(low_volume_signal(np.array([10.]*20+[10.5]),v))
        self.assertFalse(low_volume_signal(np.array([10.]*20+[11.5]),v))
        self.assertFalse(low_volume_signal(np.array([10.]*20+[10.5]),v*.0))

    def test_retest(self):
        self.assertTrue(retested(np.array([10.]*68+[10.5,10.2])))
        self.assertFalse(retested(np.array([10.]*68+[10.5,9.8])))
        self.assertFalse(retested(np.array([10.]*69+[10.5])))

    def test_size(self):
        self.assertEqual(allocation('volatility',.1),.2)
        self.assertEqual(allocation('volatility',.4),.1)
        self.assertEqual(allocation('volatility',np.nan),0)
        self.assertEqual(allocation('cash',np.nan),.12)
        self.assertEqual(old.lots(1500,30,'2022-01-01',5),0)

    def test_plan(self):
        picks=[Pick(str(i),str(i//2),6.,12.,.2,i==1,False,False) for i in range(14)]
        m=SimpleNamespace(days=['2022-06-01'],picks=lambda i:picks)
        for state,n in [('bear',2),('bull',5),('mixed',3)]:
            ans=plan(m,'blend',0,15000,15000,{},state,5,None)
            self.assertEqual(len({p.sector for p,qty,b in ans}),n)
            self.assertEqual(ans[0][0].code,'1')
            self.assertTrue(all(qty%100==0 and b<=3000 for p,qty,b in ans))

    def test_stops(self):
        tape={'open':[10]*6,'close':[10,10,12,10,13,10],'factor':[1]*6,'total_mv':[1]*6}
        m=SimpleNamespace(series=lambda k,name:tape[name],annual_profit=lambda k:[10000]*6,
                          early_exit=lambda *args:(5,None,None,None))
        fn=Panel.exit_dates.__wrapped__
        self.assertEqual(fn(m,'test',0,5,10)['trailing'],4)
        tape['close'][4]=200
        self.assertEqual(fn(m,'test',0,5,10)['trailing'],4)
        tape['close'][1]=8
        self.assertEqual(fn(m,'test',0,5,10)['trailing'],2)
        tape['total_mv'][2]=15
        self.assertEqual(fn(m,'test',0,5,10)['valuation'],3)

    def test_limit(self):
        for px,buy,sell in [(np.nan,False,False),(9,False,False),(11,False,True),(10,True,True)]:
            b=dict(open=px,down_limit=9,up_limit=11)
            self.assertEqual(old.tradable(b,True),buy)
            self.assertEqual(old.tradable(b,False),sell)

class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s,cls.t,cls.a,cls.e,cls.r=[pd.read_csv(ROOT/'report'/(key+'.csv'))
              for key in ['results','trades','annual','exclusions','rolling']]

    def test_controls(self):
        verify(self.s)
        self.assertFalse(self.s.duplicated(['period','model','month','months','initial','bp']).any())

    def test_positions(self):
        t=self.t
        self.assertTrue(((t.signal<t.entry)&(t.entry<t.due)&(t.due<=t.exit)).all())
        self.assertTrue((t.qty%100==0).all())
        self.assertTrue(t.code.str.startswith(old.PREFIX).all())
        self.assertFalse(t.duplicated(['period','model','sector','entry']).any())
        self.assertTrue((t.delay>0).any())

    def test_performance(self):
        for (model,period),rows in self.a.groupby(['model','period']):
            s=self.s.query('model==@model and period==@period and initial==15000 and bp==5 and months==12 and month==6').iloc[0]
            t=self.t.query('model==@model and period==@period')
            self.assertEqual(len(t),s.n)
            self.assertEqual((t.net>0).sum(),s.wins)
            self.assertEqual(t.delay.sum(),s.delayed_days)
            self.assertAlmostEqual((t.net.sum()+s.open_pnl)/150,s.return_pct,places=4)
            self.assertAlmostEqual(((1+rows.pct/100).prod()-1)*100,s.return_pct,places=3)

    def test_windows_and_removals(self):
        for model,rows in self.e.groupby('model'):
            t=self.t.query('model==@model and period=="later"')
            self.assertEqual(set(rows.code),set(t.code))
            self.assertEqual(t.groupby('code').net.sum().idxmax(),rows[rows.top].code.item())
            r=self.r[self.r.model==model]
            self.assertEqual(len(r),8)
            s=self.s.query('model==@model and period=="later" and initial==15000 and bp==5 and month==6 and months==12').iloc[0]
            self.assertEqual(r.iloc[-1].cagr,s.cagr)

if __name__=='__main__':unittest.main()
