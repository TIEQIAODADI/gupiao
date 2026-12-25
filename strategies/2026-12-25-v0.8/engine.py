# 2026-12-25 · v0.8 · Tencent mainland quotes and daily bars, site theme feed.
import datetime as dt
import concurrent.futures as futures
import copy, statistics as st, math, time, threading, json
from collections import defaultdict
from zoneinfo import ZoneInfo

VERSION='2026-12-25.8'
SH=ZoneInfo('Asia/Shanghai')
def now():return dt.datetime.now(SH)
def opened(d):
    if not dt.date(2026,12,25)<=d<=dt.date(2027,12,31):return False
    if d.weekday()>=5:return False
    return d.year==2026 or not any(m==d.month and a<=d.day<=b for m,a,b in [(1,1,3),(2,5,13),(4,3,5),(5,1,5),(6,9,10),(9,15,15),(10,1,7)])
def nextday(s):
    d=dt.date.fromisoformat(s)
    for n in range(1,15):
        day=d+dt.timedelta(days=n)
        if opened(day):return day.isoformat()
    return ''
def fmt(day):return day.replace('-','')
def topic_list(day):
    import zzshare
    groups=zzshare.pro_api().review_uplimit_reason(date1=day) or []
    rows=[];seen=set()
    for g in groups:
        name=str(g.get('plate_name') or '其他')[:28]
        stocks=[]
        for item in g.get('stocks',[]):
            k=str(item.get('stock_code',''))[:6]
            if not k.isdigit() or len(k)!=6 or k in seen:continue
            seen.add(k)
            stocks.append((str(item.get('stock_name',''))[:12],item.get('up_limit_type')=='一',int(item.get('up_limit_keep_times') or 1)))
        if stocks:
            rows.append(dict(name=name,n=len(stocks),free=sum(not x[1] for x in stocks),
               height=max(x[2] for x in stocks),names=[s[0] for s in stocks[:8]]))
    return sorted(rows,key=lambda g:(-g['free'],-g['n'],g['name']))[:8]

def quotes(keys,day,closed,at):
    import market
    def one(batch):
        # Public quote data only. The authenticated desk request is never forwarded.
        u='https://qt.gtimg.cn/q='+','.join(market._sym(c) for c in batch)
        answer={}
        try:txt=market._get(u,encoding='gbk')
        except Exception:return answer
        for line in txt.split(';'):
            p=line.split('~')
            try:
                code=p[2];stamp=p[30]
                if code not in batch or len(stamp)!=14 or stamp[:8]!=fmt(day):continue
                if closed and stamp[8:12]<'1500':continue
                if not closed:
                    t=dt.datetime.strptime(stamp,'%Y%m%d%H%M%S').replace(tzinfo=SH)
                    ref=at.replace(hour=11,minute=30,second=0) if '11:30'<=at.strftime('%H:%M')<'13:00' else at
                    if not -90<=(ref-t).total_seconds()<=720:continue
                px,prev,o,hi,lo,vol,amt=[float(p[i]) for i in (3,4,5,33,34,6,37)]
                if not (0<lo<=min(px,o)<=max(px,o)<=hi and prev>0 and vol>0 and amt>0):continue
                if not all(math.isfinite(n) for n in (px,prev,o,hi,lo,vol,amt)):continue
                answer[code]=dict(code=code,name=p[1][:12],price=px,prev=prev,op=o,hi=hi,lo=lo,
                  amount=amt*10000,d=px/prev-1,stamp=stamp)
            except (ValueError,IndexError,TypeError):continue
        time.sleep(.28)
        return answer
    result={}
    with futures.ThreadPoolExecutor(4) as ex:
        for off in range(0,len(keys),800):
            if off and len(result)<off*.70:break
            chunk=keys[off:off+800]
            for part in ex.map(one,[chunk[j:j+80] for j in range(0,len(chunk),80)]):
                result.update(part)
    return result

def bars(code):
    import market
    sym=market._sym(code)
    for url in reversed(market.KLINE_HOSTS):
        try:
            body=json.loads(market._get(url.format(sym=sym,n=85)))['data'][sym]
            data=body.get('qfqday') or body.get('day') or []
            out=[(x[0],*[float(v) for v in x[1:6]]) for x in data[-60:]]
            if len(out)==60 and all(0<l<=min(o,c)<=max(o,c)<=h and v>0 and
                all(math.isfinite(z) for z in (o,c,h,l,v)) for _,o,c,h,l,v in out):
                return out
        except Exception:pass
    return []

def safe(q):
    nm=q['name'].upper()
    return bool(nm) and not nm.startswith(('N','C','XD','XR','DR')) and 'ST' not in nm and '退' not in nm and not q['code'].startswith('68') and 3<=q['price']<=29
def context(pool,qs):
    hist=defaultdict(list)
    data=[qs[k] for k in pool if k in qs]
    if not data:return None
    base=st.fmean(q['d'] for q in data)
    for q in data:
        if pool[q['code']]:hist[pool[q['code']]].append(q['d'])
    sec=[]
    for name,ret in hist.items():
        if len(ret)<10:continue
        r=st.fmean(ret);up=sum(i>0 for i in ret)/len(ret)
        sec.append(dict(name=name,n=len(ret),up=up,change=r,lead=r-base,strong=r>0 and r>=base+.01 and up>=.60))
    sec.sort(key=lambda x:(-x['change'],x['name']))
    u=sum(q['d']>0 for q in data);down=sum(q['d']<0 for q in data)
    return dict(total=len(pool),n=len(data),rise=u,fall=down,flat=len(data)-u-down,breadth=u/len(data),avg=base,
       sectors=sec[:6],top=[g['name'] for g in sec if g['strong']][:3])

def assess(q,b,dates,model):
    if len(b)!=60 or [x[0] for x in b]!=dates or abs(b[-1][2]-q['price'])>.011:return None
    c=[x[2] for x in b];v=[x[5] for x in b];h=[x[3] for x in b]
    if abs(c[-2]-q['prev'])>.021:return None
    if st.fmean(a*z*100 for a,z in zip(c[-20:],v[-20:]))<5e7:return {}
    sd=st.stdev(c[i]/c[i-1]-1 for i in range(-20,0))
    strength=c[-3]/c[-8]-1
    if not sd>0:return {}
    if model=='low':
        if not (c[-1]>c[-21] and -.02<q['d']<0):return {}
        reason='近 20 日上涨 %.2f%%，日波动率 %.2f%%，普跌中回撤较小。'%((c[-1]/c[-21]-1)*100,sd*100)
    else:
        roof=max(h[-23:-3])
        if not (c[-3]>roof*1.01 and v[-3]>st.fmean(v[-8:-3])*1.5 and c[-2]>=roof and
           b[-1][4]<=roof*1.02 and roof<=c[-1]<=roof*1.04 and v[-1]<v[-3]*.8):return {}
        reason='两日前放量突破 20 日平台，回踩未破，成交量为突破日的 %.0f%%。'%(100*v[-1]/v[-3])
    return dict(code=q['code'],name=q['name'],rank=sd if model=='low' else -strength,reason=reason,model=model)

def select(pool,qs,ctx,dates,get=bars):
    model='low' if ctx['breadth']<.15 else 'platform'
    if ctx['breadth']>=.15 and (ctx['breadth']<.45 or not ctx['top']):
        return [],0,0,model
    def prelim(q):
        if not safe(q):return False
        if model=='low':return -.02<q['d']<0
        return pool[q['code']] in ctx['top'] and -.035<q['d']<=.01
    items=sorted((q for k,q in qs.items() if k in pool and prelim(q)),key=lambda q:(-q['amount'],q['code']))[:120]
    def fetch(x):
        try:return assess(x,get(x['code']),dates,model)
        except Exception:return None
        finally:time.sleep(.18)
    with futures.ThreadPoolExecutor(4) as worker:answers=list(worker.map(fetch,items))
    valid=sum(x is not None for x in answers)
    picks=sorted([x for x in answers if x],key=lambda x:(x['rank'],x['code']))
    return picks[:1],len(items),valid,model

def fee(v,sell=False):
    return max(5,v*.00025)+v*(.00001+.0005*sell)
def fill_cost(price,shares,side):
    gross=price*shares*(.9995 if side else 1.0005)
    return gross-fee(gross,True) if side else gross+fee(gross)
def size(ref):
    cap=math.floor(ref*101+1e-7)/100
    n=int(3000/cap/100)*100
    while n>0 and (fill_cost(cap,n,False)>3000 or n*cap*.042+13>150):n-=100
    return n,cap

class Paper:
    def __init__(self):
        self.day='';self.pending=None;self.open={};self.closed=[];self.peak=15000.;self.dd=0.;self.error=''
    def public(self):
        pnl=[x['net'] for x in self.closed];n=len(pnl);wins=sum(x>0 for x in pnl)
        paused=self.error or ('收盘回撤达到 5%' if self.dd>=.05 else ('连续三笔模拟亏损' if n>=3 and max(pnl[-3:])<0 else ''))
        return dict(eligible=False,n=n,wins=wins,net=round(sum(pnl),2),dd=self.dd,stop=paused,
          holding=len(self.open),last=self.closed[-6:][::-1],since=START)
    def advance(self,day,prev,qs):
        if self.day==day:return
        if self.day and self.day!=prev and (self.pending or self.open):
            self.error='交易日不连续，模拟冻结'
        if self.error:return
        if self.pending and not self.public()['stop'] and len(self.open)<3:
            k,ref,model=self.pending;q=qs.get(k)
            if q and k not in self.open and safe(q) and abs(q['prev']-ref)<.001:
                qty,cap=size(ref)
                if qty and ref*.97<=q['op']<=cap:
                    self.open[k]=dict(day=day,cost=fill_cost(q['op'],qty,False),buy=q['op'],qty=qty,
                      age=0,last=ref,model=model,blocked=False)
        self.pending=None
        for k,p in list(self.open.items()):
            p['age']+=1;q=qs.get(k)
            if not q:
                self.error='持有样本缺行情，冻结模拟';continue
            if abs(p['last']-q['prev'])>.011:
                self.error='昨收变化，待核对除权';continue
            p['last']=q['price']
            if p['age']==1:continue
            stop=math.floor(p['buy']*96+1e-7)/100;take=math.ceil(p['buy']*105-1e-7)/100
            if p['blocked'] or q['op']<=stop:out=q['op']
            elif q['op']>=take:out=take
            elif q['lo']<=stop:out=stop
            elif q['hi']>take:out=take
            elif p['age']>=5:out=q['price']
            else:continue
            lim=.05 if 'ST' in q['name'].upper() else (.2 if k.startswith('30') else .1)
            if out<=q['prev']*(1-lim)+.011:p['blocked']=True;continue
            self.closed.append(dict(code=k,exit=day,days=p['age'],net=round(fill_cost(out,p['qty'],True)-p['cost'],2)))
            del self.open[k]
        nav=15000+sum(x['net'] for x in self.closed)+sum(p['qty']*p['last']-p['cost'] for p in self.open.values())
        self.peak=max(self.peak,nav);self.dd=max(self.dd,1-nav/self.peak);self.day=day

START=now().strftime('%Y-%m-%d %H:%M')
def heat(pool,qs,yday):
    locked=broken=0
    for k in pool:
        if k not in qs:continue
        q=qs[k]
        if 'ST' in q['name'].upper() or q['name'].startswith(('退','N','C')):continue
        factor=1.2 if k[:2] in ('30','68') else 1.1
        cap=math.floor(q['prev']*factor*100+.5000001)/100
        if abs(q['price']-cap)<.001:locked+=1
        elif abs(q['hi']-cap)<.001:broken+=1
    prior=[qs[k]['d'] for k in set(yday) if k in qs]
    return dict(limit=locked,broken=broken,rate=broken/(locked+broken) if locked+broken else None,
      premium=st.fmean(prior) if len(prior)>=5 and len(prior)>=len(set(yday))*.8 else None)
def recap():
    # Independent industry and topic feeds. Failure of one never creates a zero for the other.
    return {'topics':[],'prior':[]}
def themes(day,prev):
    out=recap()
    try:out['topics']=topic_list(day)
    except Exception:pass
    try:
        import zzshare
        groups=zzshare.pro_api().review_uplimit_reason(date1=prev) or []
        out['prior']=[str(s.get('stock_code',''))[:6] for g in groups for s in g.get('stocks',[])]
    except Exception:pass
    return out

class Desk:
    def __init__(self,pool):
        self.pool=pool;self.paper=Paper();self.history={};self.complete=None;self.last=None
        self.topic={};self.feedlock=threading.Lock();self.mu=threading.Lock()
    def publish(self,at,status,reason,day='',ctx=None,theme=None,indices=None,pick=None,stage='',scan=None):
        daily=dict(status=status,day=day,until=nextday(day) if day else '',reason=reason,candidate=None,
          watch=pick,paper=self.paper.public(),version=VERSION)
        data=dict(version=VERSION,ts=at.strftime('%Y-%m-%d %H:%M:%S'),daily=daily,stage=stage,
          close_day=day if stage=='收盘' else None,market=ctx,topics=theme or [],indices=indices or [],scan=scan)
        with self.mu:self.last=data
    def get(self,light=False):
        with self.mu:data=self.last
        if not data:return None
        age=(now()-dt.datetime.strptime(data['ts'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=SH)).total_seconds()
        if age>720 or age< -30 or data['ts'][:10]!=now().date().isoformat():
            data=dict(data,market=None,topics=[],indices=[],scan=None,stage='待核对',
               daily=dict(data['daily'],status='pause',reason='数据未核实，暂停选股。快照已过期。',watch=None))
        return {k:data[k] for k in ('ts','daily','version','close_day','stage')} if light else data
    def run(self):
        at=now();day=at.date().isoformat();tm=at.strftime('%H:%M')
        if at.year>2027:
            self.publish(at,'pause','交易日历待更新。',stage='待核对');return 300
        if not opened(at.date()):
            self.publish(at,'wait','休市，暂不生成观察名单。',stage='休市');return 300
        if tm<'09:30':
            self.publish(at,'wait','开盘前等待当日行情。',stage='盘前');return 120
        closed=tm>='15:35'
        stage='收盘' if closed else '盘中' if tm<'15:00' else '待收盘核验'
        cal=bars('510300')
        if not cal or cal[-1][0]!=day or len(set(x[0] for x in cal))!=60:
            self.publish(at,'pause','数据未核实，暂停选股。沪深300ETF 日线尚未对齐。',stage='待核对');return 90
        dates=[x[0] for x in cal];prev=dates[-2]
        if self.feedlock.acquire(False):
            def update():
                try:self.topic={day:themes(day,prev)}
                finally:self.feedlock.release()
            threading.Thread(target=update,daemon=True).start()
        proxy={'510300':'沪深300','510500':'中证500','159915':'创业板'}
        qs=quotes(list(proxy)+list(self.pool),day,closed,at)
        ctx=context(self.pool,qs)
        ix=[dict(code=k,name=proxy[k],price=qs[k]['price'],d=qs[k]['d']) for k in proxy if k in qs]
        if not ctx or ctx['n']<.94*len(self.pool) or '510300' not in qs or (closed and abs(qs['510300']['price']-cal[-1][2])>.012):
            self.publish(at,'pause','数据未核实，暂停选股。行情覆盖 %d / %d，需达到 94%% 并核对基准。'%((ctx or {}).get('n',0),len(self.pool)),stage='待核对');return 100
        feed=self.topic.get(day,recap())
        ctx.update(heat(self.pool,qs,feed['prior']))
        topics=feed['topics']
        def push(status,msg,pick=None,scan=None):
            self.publish(at,status,msg,day,ctx,topics,ix,pick,stage,scan)
        if not closed:
            push('wait','收盘前只观察市场，15:35 后核对完整日线。');return 130
        if nextday(prev)!=day or not nextday(day):
            push('pause','交易日历不连续，暂停模拟。');return 300
        self.paper.advance(day,prev,qs)
        if self.paper.public()['stop']:
            push('pause',self.paper.public()['stop']+'，暂停新增。');return 300
        if self.complete and self.complete[0]==day:
            push(*self.complete[1]);return 300
        push('wait','正在比对日线、波动率与成交量，完成前不展示个股。')
        if self.history.get('date')!=day:self.history={'date':day}
        def cache(code):
            if code not in self.history:
                b=bars(code)
                if b and b[-1][0]==day:self.history[code]=b
            return self.history.get(code,[])
        picks,n,valid,model=select(self.pool,qs,ctx,dates,cache)
        scan=dict(pool=n,checked=valid,model=model)
        if (now()-at).total_seconds()>700 or now().date()!=at.date():
            push('pause','快照过期，等待重算。');return 30
        if n and valid<.9*n:
            push('pause','个股日线核验不足 90%，不展示旧名单。',None,scan);return 100
        if not picks:
            reason='市场未满足普跌或强势行业条件。' if not n else '复核范围内没有通过形态与流动性筛选的股票。'
            result=('empty',reason,None,scan)
        elif len(self.paper.open)>=3 or picks[0]['code'] in self.paper.open:
            result=('empty','模拟仓位已满或标的重复，禁止加仓。',None,scan)
        else:
            pick=picks[0];k=pick['code'];pick['sector']=self.pool[k] or '行业待核对'
            self.paper.pending=(k,qs[k]['price'],model)
            result=('observe','仅模拟跟踪，不构成买入候选。次日开盘重新核对跳空和成本。',pick,scan)
        self.complete=(day,result);push(*result)
        return 300
    def loop(self):
        while True:
            try:delay=self.run()
            except Exception:
                self.publish(now(),'pause','数据未核实，暂停选股。上游数据异常，稍后重试。',stage='待核对')
                delay=90
            time.sleep(delay)
