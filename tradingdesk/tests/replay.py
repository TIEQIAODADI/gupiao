"""2026-12-28 · v0.19 · Historical Sina bars only. Never delivers a message."""
import os,tempfile,sys,gzip,json
from pathlib import Path
app=Path(__file__).resolve().parents[1]/'app'
sys.path.insert(0,str(app))
study=Path(sys.argv[1]).resolve()

with tempfile.TemporaryDirectory() as tmp:
 os.environ['TRADINGDESK_PAPER_FILE']=tmp+'/test.db'
 import server as s
 from functools import lru_cache
 @lru_cache(None)
 def get(k,n,limit):return json.loads(gzip.open(study/f'raw/{k}.{n}.gz').read())
 s.now=lambda:s.dt.datetime(2026,12,28,16,0,0,tzinfo=s.SH)
 s.rp_fetch=get
 dates=[b['day'] for b in get('510300',240,32)][-60:]
 qs={}
 for k in s.RP_CODES:
  z=get(k,240,32)
  if z[-1]['day']==dates[-1]:
   qs[k]=dict(code=k,price=float(z[-1]['close']),op=float(z[-1]['open']),prev=float(z[-2]['close']),name='模拟',stamp='20261228150000')
 desk=s.DESK
 desk.publish(s.now(),'empty','',dates[-1],stage='收盘')
 sent=[]
 s.rp_send=lambda t:sent.append(t) or 'test'
 desk.rp.scan((dates[-1],'收盘'),dates,qs)
 v=desk.get(True)['pullback']
 print(v['note'],len(v['items']))
 assert len(v['items'])==1
 s.now=lambda:s.dt.datetime(2026,12,28,10,10,10,tzinfo=s.SH)
 assert s.rp_slot(s.now(),'盘中')=='10:10:00'
 assert s.rp_slot(s.now().replace(hour=11,minute=26),'盘中')==''
 assert s.rp_slot(s.now().replace(hour=14,minute=55),'盘中')==''
 assert not desk.rp.valid((dates[-1],'收盘'))
 import csv
 r=next(x for x in csv.reader(open(study/'trades.csv',encoding='utf8')) if x[0]=='短全段' and x[1]=='组合' and x[2]=='5')
 k=r[3];d,slot=r[4].split()
 end=[x['day'] for x in get('510300',240,32) if x['day']<=d][-60:]
 z=[b for b in get(k,240,32) if b['day']<=d]
 b=next(x for x in get(k,5,55) if x['day']==r[4])
 hit=s.rp_one(dict(code=k,prev=float(z[-2]['close']),op=float(z[-1]['open']),price=float(b['close'])),end,slot)
 print('replay', [t[0] for t in hit])
 assert [a for a,_ in hit]==['分时','组合']
