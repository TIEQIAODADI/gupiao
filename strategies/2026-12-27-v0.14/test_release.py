"""v0.14. Unit fixtures are local and are never market observations."""
import csv
import datetime as dt
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import release
import replay

E=types.ModuleType('desk14')
exec(release.engine()[1],vars(E))
DAY='2026-12-28'
PRIOR='2026-12-25'
K='600001'
AT=dt.datetime.fromisoformat(DAY+'T10:15:00+08:00')


def live():
    watch=dict(code=K,name='测试',model='low',sector='行业')
    seed=dict(day=PRIOR,close=10,watch=watch,flow=dict(day=PRIOR,code=K,net=5,net5=6,positive=3))
    tick=dict(day=DAY,asof=AT.isoformat(),mode='live')
    daily=dict(status='wait',day=DAY,paper={},review=dict(code=K,prior=PRIOR,label='延续观察'),
               lens=dict(tick,phase='分歧',closed=False),pulse=dict(tick,flows=[dict(code=K,state='sustained')]))
    return daily,seed


class Quality(unittest.TestCase):
    def test_universe(self):
        for key in ['300001','301099','688321','920123','510300','00001','000１２３',None,'60000X']:
            self.assertFalse(E.mainboard(key))
            self.assertFalse(E.opening_order(key,'low',10,'测试',10,10,DAY)[0])
        for key in ['000001','001001','002001','003001','600001','601001','603001','605001']:
            self.assertTrue(E.safe(dict(code=key,name='样例',price=11)))
        for name in ('ST测试','*ST样例','退测','XD测试',''):
            self.assertFalse(E.opening_order(K,'low',10,name,10,10,DAY)[0])

    def test_prefilter_before_ranking(self):
        keys=['30%04d'%i for i in range(120)]+[K]
        qs={k:dict(code=k,name='测试',price=10,d=-.01,amount=1000-i) for i,k in enumerate(keys)}
        with patch.object(E.time,'sleep',lambda n:None),patch.object(E,'assess',lambda q,*a:dict(q,rank=1)):
            picks,n,valid,_=E.select(dict.fromkeys(keys,'行业'),qs,{'breadth':.1},[],lambda k:[])
        self.assertEqual(([r['code'] for r in picks],n,valid),([K],1,1))

    def test_open_band(self):
        for op,ok in [(9.69,False),(9.7,True),(10,True),(10.01,False),(11,False),(0,False)]:
            order=E.opening_order(K,'low',10,'测试',10,op,DAY)[0]
            self.assertEqual(bool(order),ok)
            if ok:self.assertLessEqual(order['cost'],3000)
        self.assertFalse(E.opening_order(K,'low',10,'测试',9,10,DAY)[0])
        self.assertFalse(E.opening_order(K,'low',10,'测试',10,10,'2027-12-31')[0])

    def test_review_does_not_move_execution(self):
        d,s=live()
        q=E.review_quality(d,s,AT)
        self.assertEqual((q['entry'],q['floor'],q['ceiling'],q['due']),(DAY,9.7,10,'2027-01-04'))
        self.assertEqual(q['label'],'可人工复核')
        self.assertFalse(E.review_quality(dict(d,status='pause'),s,AT))
        self.assertFalse(E.review_quality(d,dict(s,day=DAY),AT))
        self.assertFalse(E.review_quality(d,s,AT.replace(hour=12)))

    def test_unverified_or_weak(self):
        for field,updates in [('pulse',{'flows':[]}),('pulse',{'flows':[dict(code=K,state='pending')]}),
             ('pulse',{'guards':[dict(code=K,flags=['转弱'])]}),('pulse',{'mode':'recap'}),
             ('pulse',{'flows':[dict(code='600002',state='sustained')]}),
             ('lens',{'phase':'退潮'}),('lens',{'phase':'待核实'}),('review',{'label':'价格修复'})]:
            d,s=live()
            d[field].update(updates)
            self.assertEqual(E.review_quality(d,s,AT)['label'],'仅记录')
        for update in [dict(net5=5),dict(positive=2),dict(day=DAY),dict(code='600002')]:
            d,s=live()
            s['flow'].update(update)
            self.assertFalse(E.review_quality(d,s,AT)['money'])

    def test_collection_latency(self):
        d,s=live()
        desk=E.Desk({K:''})
        desk.seed=s
        started=AT-dt.timedelta(seconds=7)
        with patch.object(E,'now',return_value=AT+dt.timedelta(seconds=3)):
            desk.publish(started,'wait','',DAY,stage='盘中',analysis=dict(lens=d['lens'],pulse=d['pulse'],live=d['review']))
            self.assertEqual(desk.get()['daily']['quality']['label'],'可人工复核')
            self.assertEqual(desk.get()['ts'],started.strftime('%Y-%m-%d %H:%M:%S'))
        with patch.object(E,'now',return_value=started+dt.timedelta(seconds=181)):
            self.assertIsNone(desk.get(True)['daily']['quality'])
        with patch.object(E,'now',return_value=started+dt.timedelta(seconds=1)):
            desk.publish(started,'wait','',DAY,stage='盘中',analysis=dict(lens=d['lens'],pulse=d['pulse'],live=d['review']))
            self.assertIsNone(desk.get()['daily']['quality'])

    def test_lunch_boundary(self):
        d,s=live()
        desk=E.Desk({K:''})
        desk.seed=s
        stamp=AT.replace(hour=11,minute=30)
        for key in ('pulse','lens'):d[key]['asof']=stamp.isoformat()
        with patch.object(E,'now',return_value=stamp):
            desk.publish(stamp,'wait','',DAY,stage='盘中',analysis=dict(lens=d['lens'],pulse=d['pulse'],live=d['review']))
            self.assertEqual(desk.get()['daily']['quality']['label'],'可人工复核')
        with patch.object(E,'now',return_value=stamp+dt.timedelta(seconds=61)):
            self.assertIsNone(desk.get()['daily']['quality'])

    def test_expiry(self):
        d,s=live()
        desk=E.Desk({K:''})
        desk.seed=s
        with patch.object(E,'now',return_value=AT):
            desk.publish(AT,'wait','',DAY,stage='盘中',analysis=dict(lens=d['lens'],pulse=d['pulse'],live=d['review']))
            self.assertEqual(desk.get(True)['daily']['quality']['label'],'可人工复核')
        for at in [AT+dt.timedelta(seconds=181),AT.replace(day=29),AT-dt.timedelta(minutes=1)]:
            with patch.object(E,'now',return_value=at):
                for light in (True,False):
                    r=desk.get(light)['daily']
                    self.assertIsNone(r['quality'])
                    self.assertIsNone(r['review'])
                    self.assertIsNone(r['candidate'])

    def test_persist_and_weekend(self):
        d,s=live()
        with tempfile.TemporaryDirectory() as directory:
            file=Path(directory)/'ledger.sqlite3'
            desk=E.Desk({K:''},file)
            desk.paper.day=PRIOR
            desk.seed=s
            desk.paper.pending=(K,10,'low')
            desk.seed['groups']=[]
            desk.complete=(PRIOR,('observe','复核',s['watch'],{}))
            at=AT.replace(day=25,hour=16)
            desk.publish(at,'observe','复核',PRIOR,pick=s['watch'],stage='收盘',analysis={'lens':dict(day=PRIOR,closed=True,phase='启动')})
            self.assertEqual(desk.last['daily']['quality']['label'],'待次日复核')
            restored=E.Desk({K:''},file)
            self.assertTrue(restored.store.restored,restored.store.fault)
            self.assertEqual(restored.seed,desk.seed)
            with patch.object(E,'now',return_value=AT.replace(day=27)):
                restored.run()
                self.assertIsNone(restored.get()['daily']['quality'])
                self.assertEqual(restored.get()['stage'],'休市')

    def test_future_timestamp(self):
        for stamp,ok in [('150000',True),('145959',False),('170000',False),('159999',False)]:
            row=['0']*38
            for i,x in [(1,'测试'),(2,K),(3,'10'),(4,'10'),(5,'10'),(33,'11'),(34,'9'),(6,'1'),(37,'1'),(30,'20261228'+stamp)]:
                row[i]=x
            fake=types.SimpleNamespace(_sym=str,_get=lambda *a,**kw:'~'.join(row))
            with patch.dict(sys.modules,market=fake),patch.object(E.time,'sleep',lambda n:None):
                self.assertEqual(bool(E.quotes([K],DAY,True,AT.replace(hour=16))),ok)

    def test_simulation_limits(self):
        p=dict(age=1,blocked=False,buy=10)
        bar=dict(op=10,lo=9,hi=11,price=10)
        self.assertIsNone(E.exit_estimate(p,bar)[0])
        self.assertEqual(E.exit_estimate(dict(p,age=2),bar)[0],9.6)
        self.assertEqual(E.exit_estimate(dict(p,age=5),dict(bar,lo=10,hi=10))[1],'五日到期')
        self.assertEqual(replay.entry(K,10,10,5,DAY,auction=True),0)
        self.assertGreater(replay.entry(K,10,9.5,5,DAY,auction=True),0)
        self.assertFalse(replay.entry(K,10,9.5,5,DAY))
        self.assertFalse(replay.entry(K,10,0,5,DAY))
        self.assertTrue(replay.fill(10,100,True,10,DAY)<replay.fill(10,100,True,5,DAY)<1000)

    def test_roles(self):
        sys.path.insert(0,str(release.old.v12.BASE))
        try:
            import test_pulse as fixture
        finally:sys.path.pop(0)
        frames=fixture.cuts()
        original=E.pulse_group('组甲','行业',fixture.NAMES,frames,0)
        self.assertEqual(original['leader']['code'],fixture.A)
        self.assertEqual(original['anchor']['code'],fixture.B)
        rename={fixture.A:'300001',fixture.B:'688001'}
        for _,frame in frames:
            for old,new in rename.items():frame[new]=frame.pop(old)
        changed=E.pulse_group('组甲','行业',{rename.get(k,k) for k in fixture.NAMES},frames,0)
        self.assertIsNone(changed['leader'])
        self.assertIsNone(changed['anchor'])

    def test_stale_legacy_pick(self):
        d,s=live()
        desk=E.Desk({K:''})
        desk.publish(AT,'observe','',DAY,pick=dict(s['watch'],code='300001'))
        self.assertIsNone(desk.last['daily']['watch'])
        self.assertIsNone(desk.last['daily']['quality'])

    def test_frozen_and_rejected_orders(self):
        p=E.Paper()
        p.day=PRIOR
        p.pending=(K,10,'low')
        p.advance(DAY,PRIOR,{})
        self.assertFalse(p.open)
        self.assertFalse(p.entry['recorded'])
        p=E.Paper()
        p.day=PRIOR
        p.pending=(K,10,'low')
        p.advance(DAY,PRIOR,{K:dict(code=K,op=10,name='测试',prev=10,price=10,lo=9,hi=11)})
        self.assertEqual(p.open[K]['age'],1)
        p.advance('2026-12-29',DAY,{})
        self.assertTrue(p.stop_reason())
        self.assertFalse(p.closed)
        self.assertEqual(p.day,DAY)

    def test_against_logs(self):
        trades=list(csv.DictReader(release.read('trades.csv').splitlines()))
        for r in csv.DictReader(release.read('report.csv').splitlines()):
            if r['guard']!='True' or r['bp']!='5' or r['rule'] not in ('prior','main','no_chase','auction'):continue
            rows=[t for t in trades if t['period']==r['period'] and t['rule']==r['rule']]
            self.assertEqual(len(rows),int(r['n']))
            self.assertEqual(sum(float(t['net'])>0 for t in rows),int(r['wins']))
            self.assertAlmostEqual(sum(float(t['net']) for t in rows),float(r['net']))
            for t in rows:
                if t['rule']!='prior':self.assertTrue(E.mainboard(t['code']))
                self.assertTrue(t['signal']<t['entry']<t['exit'])
                self.assertIn(int(t['held']),range(2,6))


if __name__=='__main__':unittest.main()
