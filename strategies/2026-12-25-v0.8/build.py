# 2026-12-25 TradingDesk v0.8. Build single page without third-party assets.
from pathlib import Path
import sys
from assemble import assemble
root=Path(__file__).parent
if __name__=='__main__':
    source,pool,dest=map(Path,sys.argv[1:])
    dest.mkdir(parents=True,exist_ok=True)
    assert source.resolve()!=(dest/'server.py').resolve()
    import json
    (dest/'server.py').write_text(assemble(source.read_text(),json.loads(pool.read_text())))
    html=(root/'index.html').read_text()
    js=(root/'ui.js').read_text()
    assert html.count('/*SCRIPT*/')==1 and '</script' not in js
    (dest/'index.html').write_text(html.replace('/*SCRIPT*/',js))
