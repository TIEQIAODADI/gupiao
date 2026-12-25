# v0.8 · 2026-12-25 · TradingDesk server integration. Use only with local copies.
import base64,json,zlib,ast,sys,hashlib
from pathlib import Path
def assemble(original,pool):
    if hashlib.sha256(original.encode()).hexdigest()!='2528df1a7e0d071c31ca2d8e34bdb33f2cfa5d4aa2c9575fd0f3477e8ab37d21':raise ValueError('base version changed')
    if len(pool)<5000:raise ValueError('missing universe')
    def part(a,b):
        i=original.index(a)
        return original[i:original.index(b,i)]
    src='"""TradingDesk 0.8 | 2026-12-25 | swing research only."""\n'
    src+=part('import argparse','import logic')+'import market\nimport base64,zlib\nCONFIG_PATH=APP / "config.json"\nDEFAULT_CONFIG={}\n'
    src+=part('def load_config','def save_config')+part('def clean','def market_state')
    src+=Path(__file__).with_name('engine.py').read_text()+'\n'
    blob=base64.b64encode(zlib.compress(json.dumps(pool,ensure_ascii=False).encode(),9)).decode()
    src+='DESK=Desk(json.loads(zlib.decompress(base64.b64decode('+repr(blob)+'))))\n'
    src+=part('class Handler','        if path == "/api/snapshot":')
    src+='''
        if path == "/api/snapshot":
            data=DESK.get(qs.get('view')==['daily'])
            self._json(data if data else {'error':'正在核对交易日与行情，稍后自动重试'},200 if data else 503)
            return
        if path in ('/', '/index.html'):
            self._send((APP/'static'/'index.html').read_bytes(),'text/html; charset=utf-8')
            return
'''
    src+=part('        if path == "/api/file":','        if path in ("/", "/index.html"):')
    src+='''
        self._json({'error':'not found'},404)

    def do_POST(self):
        if urlparse(self.path).path!='/api/deploy':
            self._json({'error':'not found'},404)
            return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4000000:raise ValueError
            payload=json.loads(self.rfile.read(n))
            if not isinstance(payload,dict):raise ValueError
        except Exception:
            self._json({'error':'invalid request'},400)
            return
        self._save_deploy(payload)

'''
    src+=part('    def _save_deploy','    def _save_trades')
    src=src.replace('if ROOT not in target.parents','if target.suffix.lower() not in (".py",".js",".css",".html") or not any((ROOT / x) in target.parents for x in ("src","app","scripts"))')
    src+=part('def main():','    # 后台持续刷新')+'    DESK.publish(now(),"wait","正在同步行情，完成前暂停选股。",stage="待核对")\n    threading.Thread(target=DESK.loop,daemon=True).start()\n'+original[original.index('    print(f"TradingDesk running'):]
    ast.parse(src)
    return src
if __name__=='__main__':
    a,b,c=map(Path,sys.argv[1:])
    if a.resolve()==c.resolve():raise ValueError('choose a staging path')
    c.write_text(assemble(a.read_text(),json.loads(b.read_text())))
