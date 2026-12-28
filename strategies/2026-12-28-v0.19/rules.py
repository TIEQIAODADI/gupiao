"""首回踩研究 v0.19 / 2026-12-28 / 新浪沪深日线、5分钟线。"""
import datetime as rp_dt
import math as rp_math
import json as rp_json
import urllib.request as rp_http
from collections import namedtuple as rp_tuple

RP_CODES = """
000001 000002 000063 000069 000100 000157 000166 000301 000333 000338
000400 000425 000538 000568 000625 000651 000661 000708 000725 000768
000776 000783 000792 000858 000876 000895 000938 000963 000977 001979
002001 002007 002027 002049 002050 002074 002129 002142 002179 002230
002236 002241 002271 002304 002352 002371 002415 002460 002466 002475
002594 002601 002714 002736 002812 002916 002920 002938 003816 600000
600009 600010 600011 600015 600016 600018 600019 600025 600028 600029
600030 600031 600036 600048 600050 600061 600089 600104 600111 600150
600176 600196 600276 600309 600346 600362 600406 600438 600519 600547
600570 600585 600600 600690 600703 600745 600795 600809 600837 600887
600900 600919 600941 601012 601088 601138 601166 601318 601390 601398
601600 601668 601688 601728 601857 601888 601899 601919 601988 603259
""".split()
RPBar = rp_tuple('RPBar','t o h l c v a')
def rp_fetch(code, scale, size):
    assert code in RP_CODES+['510300'] and scale in (5,240)
    sym=('sz' if code.startswith('0') else 'sh')+code
    url=('https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20daily=/CN_MarketDataService.getKLineData?symbol='
         +sym+'&scale='+str(scale)+'&ma=no&datalen='+str(size))
    with rp_http.urlopen(rp_http.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=6) as r:
        raw=r.read(1500000).decode()
    return rp_json.loads(raw.split('var daily=(')[1].split(');')[0]) or []

RP_ENDS=[f'{i//60:02}:{i%60:02}:00' for start in (570,780) for i in range(start+5,start+121,5)]

def rp_parse(rows,minute=False):
    out=[]
    for row in rows:
        t=row['day']
        if len(t)!=(19 if minute else 10) or (out and t<=out[-1].t):
            raise ValueError('date')
        rp_dt.date.fromisoformat(t[:10])
        o,h,l,c,v,a=[float(row.get(k,0)) for k in ('open','high','low','close','volume','amount')]
        if not (0<l<=min(o,c)<=max(o,c)<=h and v>0 and rp_math.isfinite(o+h+l+c+v+a)):
            raise ValueError('OHLCV')
        if minute and (t[11:] not in RP_ENDS or not l-.011<=a/v<=h+.011):
            raise ValueError('amount')
        out.append(RPBar(t,o,h,l,c,v,a))
    return out

def rp_daily(b):
    """b = 24+ consecutive sessions ending at today's close."""
    if len(b)<24 or not 3<=b[-1].c<=120:return None
    for age in (1,2,3):
        i=len(b)-1-age
        x=b[i]
        roof=max(p.h for p in b[i-20:i])
        if not (x.c>roof and x.c>x.o and x.v>=1.5*sum(p.v for p in b[i-5:i])/5
                and sum(p.c for p in b[i-4:i+1])/5>sum(p.c for p in b[i-9:i+1])/10
                and x.c>b[i-5].c):continue
        for j in range(i+1,len(b)):
            y=b[j]
            if y.c<roof*.99:break
            levels=[('平台',roof)]+[(f'MA{n}',sum(p.c for p in b[j-n+1:j+1])/n) for n in (5,10)]
            touch=next(((k,s) for k,s in levels if s*.985<=y.l<=s*1.01),None)
            if touch:
                k,s=touch
                if j==len(b)-1 and y.c>=s and y.v<=.8*x.v and y.l<b[j-1].c:
                    return dict(line=round(s,3),why=f'{x.t} 放量突破，首次缩量回踩{k}并收回')
                break
    return None

def rp_minute(b):
    """First confirmation, using a completed prefix of one session only."""
    if not b:return None
    if [z.t for z in b]!=[b[0].t[:10]+' '+t for t in RP_ENDS[:len(b)]]:raise ValueError('gap')
    if len(b)<7 or not 3<=b[0].o<=120 or b[5].c<=b[0].o:return None
    v=a=0
    peak=0
    touch=None
    for i,x in enumerate(b):
        v+=x.v
        a+=x.a
        avg=a/v
        if i<6:
            if x.h>b[peak].h:peak=i
            continue
        if touch is not None:
            if i-touch>3 or x.c<avg*.997:return None
            if x.c>max(y.h for y in b[touch:i]) and x.c>avg and x.v>=1.2*b[touch].v:
                return dict(line=round(avg,3),why='首半小时收阳，冲高缩量回踩均价，放量突破回踩区',idx=i)
        elif (b[peak].h>=b[0].o*1.01 and x.l<=avg*1.003 and x.l<b[i-1].c):
            if x.l<avg*.994 or x.c<avg or x.v>=sum(z.v for z in b[i-3:i])/3:return None
            touch=i
        elif x.h>b[peak].h:peak=i
    return None

def rp_entry_ok(price, ref):
    return .98*ref<=price<=1.005*ref
