"""2026-12-28 v0.19 · Server extension. Sina bars, Tencent cross-check, independent research inbox."""
def rp_channel():
    n=load_config().get('notify') or {}
    u=str(n.get('dingtalk') or '').strip()
    if n.get('enabled') and u.startswith('https://oapi.dingtalk.com/robot/send?access_token='):
        return u,str(n.get('dingtalk_keyword') or '').strip()
    return '', ''

def rp_send(message):
    class Direct(rp_http.HTTPRedirectHandler):
        def redirect_request(self,*args):return None
    url,word=rp_channel()
    if not url:return '仅站内'
    try:
        body=rp_json.dumps({'msgtype':'text','text':{'content':word+'\n'+message}},ensure_ascii=False)
        req=rp_http.Request(url,data=body.encode(),headers={'Content-Type':'application/json'})
        with rp_http.build_opener(Direct).open(req,timeout=6) as resp:
            if rp_json.loads(resp.read(8192)).get('errcode')==0:return '钉钉已接受'
    except Exception:pass
    return '钉钉未确认'

def rp_slot(at,stage):
    hm=at.strftime('%H:%M:%S')
    if stage=='收盘' and hm>='15:35':return '收盘'
    if stage!='盘中' or not pulse_session(at):return ''
    done=[x for x in RP_ENDS if x<=hm]
    if not done or len(done)-1 in (22,23) or not 8<=len(done)<=46:return ''
    return done[-1]

def rp_one(q,dates,slot):
    code=q['code']
    day=dates[-1]
    def daily(skip):
        raw=[r for r in rp_fetch(code,240,32) if r['day']<=dates[-1-skip]]
        b=rp_parse(raw[-24:])
        if [x.t for x in b]!=dates[-24-skip:len(dates)-skip] or abs(b[-1].c-q['prev' if skip else 'price'])>.011:
            raise ValueError('history')
        return rp_daily(b)
    if slot=='收盘':
        s=daily(0)
        return [('日线',s)] if s else []
    cut=day+' '+slot
    b=rp_parse([r for r in rp_fetch(code,5,55) if day<=r['day']<=cut],True)
    if not b or b[-1].t!=cut or abs(q['op']-b[0].o)>.011:raise ValueError('timestamp')
    s=rp_minute(b)
    if not s or s['idx']!=len(b)-1 or not rp_entry_ok(q['price'],b[-1].c) or q['price']<s['line']:return []
    events=[('分时',s)]
    try:prior=daily(1)
    except Exception:return events+[('缺日线',{})]
    if prior and q['price']>=prior['line']:
        events.append(('组合',dict(s,why='昨日首回踩成立，今日'+s['why'])))
    return events

class RPInbox:
    def __init__(self,desk):
        self.desk=desk
        self.busy=threading.Lock()
        self.key=None
        self.state={}
    def valid(self,key):
        at=now()
        d=self.desk.last or {}
        if key!=(at.date().isoformat(),rp_slot(at,d.get('stage'))):return False
        if self.desk.store.fault or d['daily']['status']=='pause' or d['daily']['day']!=key[0]:return False
        stamp=dt.datetime.fromisoformat(d['ts']).replace(tzinfo=SH)
        return 0<=(at-stamp).total_seconds()<(720 if key[1]=='收盘' else 180)
    def start(self,dates,qs):
        m=self.desk.last
        key=(dates[-1],rp_slot(now(),m['stage']))
        if not key[1] or key==self.key or not self.valid(key) or not self.busy.acquire(False):return
        def job():
            try:self.scan(key,dates,qs)
            except Exception:self.state=dict(day=key[0],slot=key[1],note='本轮数据或消息存储异常，暂停提醒',items=[])
            finally:self.busy.release()
        threading.Thread(target=job,daemon=True).start()
    def save(self,day,level,slot,text,send):
        with closing(self.desk.store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS rp19 (day TEXT,level TEXT,slot TEXT,msg TEXT,receipt TEXT,PRIMARY KEY(day,level))')
            added=db.execute('INSERT OR IGNORE INTO rp19 VALUES(?,?,?,?,?)',(day,level,slot,text,'站内已留档')).rowcount
        if added and send:
            receipt=rp_send(text)
            with closing(self.desk.store.connect()) as db,db:
                db.execute('UPDATE rp19 SET receipt=? WHERE day=? AND level=?',(receipt,day,level))
    def scan(self,key,dates,qs):
        day,slot=key
        pool=[]
        for k in RP_CODES:
            q=qs.get(k)
            if q and mainboard(k) and not re.search('ST|退|^(N|C|XD|XR|DR)',q['name'].upper()):
                if slot!='收盘' and q['stamp'][8:12]<slot[:5].replace(':',''):continue
                pool.append(q)
        self.state=dict(day=day,slot=slot,note='正在核对新浪量价与腾讯行情',items=[])
        def inspect(q):
            try:return rp_one(q,dates,slot)
            except Exception:return None
        ok=missing=0
        found={}
        with futures.ThreadPoolExecutor(5) as ex:
            for q,hits in zip(pool,ex.map(inspect,pool)):
                if hits is None:continue
                ok+=1
                for level,s in hits:
                    if level=='缺日线':missing+=1
                    else:found.setdefault(level,(q,s))
        if not self.valid(key):return
        enough=ok>=.9*len(RP_CODES)
        note=f'通过核对 {ok}/{len(RP_CODES)} · 组合缺日线 {missing}'
        if not enough:note+=' · 覆盖不足 90%，暂停提醒'
        else:
            for level,(q,s) in found.items():
                if not self.valid(key):return
                limit='次日开盘重新核对，跌破支撑失效' if slot=='收盘' else '仅本轮观察，5分钟后或跌破均价失效'
                name=re.sub(r'[^一-鿿a-zA-Z0-9]','',q['name'])[:10]
                text=(f"模拟观察 · {level} · {day} {slot} · {q['code']} {name}\n"
                      f"{s['why']}，参考线 {s['line']:.2f}。{limit}。回测风险高，仅记录形态，不作为买入依据。")
                self.save(day,level,slot,text,slot!='收盘' or now().hour<23)
        with closing(self.desk.store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS rp19 (day TEXT,level TEXT,slot TEXT,msg TEXT,receipt TEXT,PRIMARY KEY(day,level))')
            rows=db.execute('SELECT slot,msg,receipt FROM rp19 WHERE day=? ORDER BY rowid DESC',(day,)).fetchall()
        if enough:self.key=key
        self.state=dict(day=day,slot=slot,note=note,items=[dict(slot=t,text=m,receipt=r) for t,m,r in rows])
    def view(self,d):
        if d['daily']['status']=='pause':return None
        row=self.state
        if row.get('day')!=d['daily']['day']:row=dict(note='收盘后核对日线 · 盘中 10:10 起核对已完成的 5 分钟线',items=[])
        return dict(row,channel='钉钉已配置' if rp_channel()[0] else '仅站内',active=rp_slot(now(),d['stage']))
