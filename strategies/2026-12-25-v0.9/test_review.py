# 2026-12-25 v0.9. Synthetic fixtures for boundary tests, no market performance claims.
import unittest,types
from pathlib import Path
from unittest.mock import patch
from upgrade import compose
parent=Path(__file__).resolve().parent.parent
base=parent/'2026-12-25-v0.8'
if not base.exists():base=parent/'v8'
e=types.ModuleType('engine9')
exec(compile(compose(base)[0],'engine9','exec'),e.__dict__)
days=['2026-12-'+str(i) for i in range(21,26)]
prev=days[-1];day='2026-12-28';k='600001'
def raw():
    return dict(data=dict(name='测试',code=k,klines=[d+',30,1,1,20,10,1.5,1,2,3,4,10,1' for d in days]))
def q(code=k):
    return dict(code=code,name='测试',price=10.1,op=10,prev=10,hi=10.2,lo=9.9,amount=10000000,volume=10000,d=.01,stamp='20261228095000')
class Review(unittest.TestCase):
    def setUp(self):
        self.watch=dict(code=k,model='low',sector='行业')
        self.flow=e.flow_row(raw(),k,days,10)
        self.seed=dict(day=prev,watch=self.watch,close=10,flow=self.flow,groups=[])
        self.qs={k:q(),'510300':dict(q('510300'),d=0)}
        self.ctx=dict(breadth=.45,top=[])
    def label(self,t='09:50',stop=False):
        return e.review_watch(self.seed,self.qs,self.ctx,day,prev,t,stop)['label']
    def test_flows(self):
        self.assertEqual(self.flow['net5'],150)
        for f,expected in [(self.flow,'重点复核'),(None,'资金待核实'),(dict(self.flow,net=-1),'继续观察'),(dict(self.flow,net=-1,net5=-1),'降低优先级')]:
            self.assertEqual(e.decision(self.watch,f)['label'],expected)
    def test_reject(self):
        for a in [None,{},dict(data=dict(code=k,klines=[None])),dict(data=dict(raw()['data'],code='600002'))]:
            self.assertIsNone(e.flow_row(a,k,days))
        for a,b in [(',30,',',nan,'),(',30,',',50,'),(',1.5,',',-1.5,'),('2026','2025')]:
            self.assertIsNone(e.flow_row(e.json.loads(e.json.dumps(raw()).replace(a,b)),k,days))
        self.assertIsNone(e.flow_row(raw(),k,days,10.01))
    def test_hour(self):
        self.assertEqual(self.label('09:44'),'等待开盘确认')
        self.assertEqual(self.label(),'延续观察')
        self.assertEqual(self.label('12:30'),'午间休市')
        self.assertEqual(self.label('14:50'),'待核实')
        for a in self.qs.values():a['stamp']='20261228145000'
        self.assertEqual(self.label('14:50'),'尾盘复核')
        self.assertEqual(self.label('15:00'),'复核结束')
    def test_handoff(self):
        self.assertEqual(self.label(stop=True),'暂停')
        self.seed['flow']=None;self.assertEqual(self.label(),'价格修复')
        self.seed['day']=days[1];self.assertEqual(self.label(),'无有效交接')
        self.seed=None;self.assertEqual(self.label(),'无有效交接')
    def test_weak(self):
        for delta,l in [({'op':10.11},'取消观察'),({'op':9.69},'取消观察'),({'prev':9.6},'暂停复核'),
          ({'volume':0},'待核实'),({'amount':11000000},'待核实'),({'amount':10190000},'转弱'),
          ({'d':-.01},'转弱'),({'d':.04},'不追价'),({'name':'ST测试'},'暂停复核'),
          ({'stamp':'20261228094100'},'暂停复核'),({'lo':10.1,'hi':10.1,'op':10.1,'amount':10100000},'取消观察')]:
            self.qs[k]=dict(q(),**delta);self.assertEqual(self.label(),l,delta)
    def test_context(self):
        self.ctx['breadth']=.29;self.assertEqual(self.label(),'继续等待')
        self.ctx['breadth']=.5;self.watch['model']='platform';self.assertEqual(self.label(),'继续等待')
        self.ctx['top']=['行业'];self.assertEqual(self.label(),'延续观察')
    def test_topic(self):
        old=dict(name='测试',members=[k,'600002'],free=2)
        new=dict(old,members=[k,'600003'])
        self.qs['600002']=q('600002')
        for now,l in [([new],'延续'),([old],'未确认'),([],'证据不足')]:
            self.assertEqual(e.compare_themes([old],now,self.qs,0)[0]['label'],l)
    def test_turnover(self):
        qs={str(i):dict(q(),d=.02 if i<7 else -.02) for i in range(10)}
        a=e.turnover(dict.fromkeys(qs,'样本'),qs)[0]
        self.assertEqual(a['share'],.7);self.assertNotIn('net',a)
    def test_expiry(self):
        desk=e.Desk({})
        desk.publish(e.now()-e.dt.timedelta(minutes=13),'wait','test',analysis={'live':{'name':'XX'}})
        self.assertIsNone(desk.get()['analysis']);self.assertIsNone(desk.get(True)['daily']['review'])
    def test_closed_to_morning(self):
        d=e.Desk({k:'行业'})
        with patch.object(e,'money_feed',return_value=None):
            a=e.review_layer(d,prev,days,{},self.qs,[],e.now(),True)
            e.handoff(d,a,prev,days,{k:dict(q(),price=10)},[],self.watch)
            self.assertFalse(a['funds']);self.assertIsNone(a['stock'])
            self.assertEqual(a['assessment']['label'],'资金待核实')
            b=e.review_layer(d,day,days+[day],self.ctx,self.qs,[],e.now().replace(hour=9,minute=50),False)
            self.assertEqual(b['live']['label'],'价格修复')
            d.publish(e.now(),'wait','ok',analysis=b)
            self.assertIsNone(d.get(True)['daily']['candidate'])
if __name__=='__main__':unittest.main()
