"""v0.19 2026-12-28 新浪，未复权，滚动窗口。保留原始字段。"""
from rules import *
import concurrent.futures as cf, time, hashlib, gzip
from pathlib import Path
def get(pair):
    code,n=pair
    path=Path('raw')/f'{code}.{n}.gz'
    if not path.exists():
        for attempt in range(3):
            try:
                rows=rp_fetch(code,n,1970)
                if rows:
                    payload=rp_json.dumps(rows,sort_keys=True,separators=(',',':')).encode()
                    path.write_bytes(gzip.compress(payload,mtime=0))
                    time.sleep(.35)
                    break
            except Exception: pass
            time.sleep(1+attempt)
    if path.exists():
        blob=gzip.decompress(path.read_bytes())
        rows=rp_json.loads(blob)
        return ','.join([code,str(n),str(len(rows)),rows[0]['day'],rows[-1]['day'],hashlib.sha256(blob).hexdigest()])
    return f'{code},{n},0,,,'
if __name__=='__main__':
    Path('raw').mkdir(exist_ok=True)
    with cf.ThreadPoolExecutor(5) as pool:
        for line in pool.map(get,[(k,n) for k in ['510300']+RP_CODES for n in (240,5)]):
            print(line,flush=True)
