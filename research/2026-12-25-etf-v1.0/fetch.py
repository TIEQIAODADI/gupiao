# 2026-12-25 ETF swing v1.0 | Tencent daily
import concurrent.futures as cf,json,itertools,subprocess,time,pathlib,hashlib
codes='sh510300 sh510500 sz159915 sh510880 sh512480 sh512880 sh512800 sh512660 sh512010 sz159928'.split()
periods=[('2021-01-01','2023-12-31'),('2024-01-01','2026-12-24')]
def fetch(args):
 c,(a,b),method=args
 fn=pathlib.Path(f'data/{c}-{a[:4]}-{method or "raw"}.json')
 if fn.exists():return
 for i in range(3):
  try:
   url=f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={c},day,{a},{b},800,{method}'
   x=json.loads(subprocess.check_output(['curl','-fsSL','--max-time','32',url]))['data'][c]
   y=x.get(method+'day',x.get('day'))
   assert y and len(y)>400
   fn.write_text(json.dumps([r[:6] for r in y],separators=(',',':')))
   print(fn,len(y),y[0][0],y[-1][0],flush=True);return
  except Exception:time.sleep(1)
 print('FAIL',fn)
if __name__=='__main__':
 pathlib.Path('data').mkdir(exist_ok=True)
 with cf.ThreadPoolExecutor(5) as p:list(p.map(fetch,itertools.product(codes,periods,['','qfq'])))
