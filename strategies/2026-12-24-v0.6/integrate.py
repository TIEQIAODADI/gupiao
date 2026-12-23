"""2026-12-24 v0.6 | local build only. Input and output roots each contain app/."""
from pathlib import Path
import sys
def patch(root,target):
    home=Path(__file__).parent
    for name in ['autopick.py','scan.py','server.py','static/index.html']:
        src=root/'app'/name
        s=src.read_text(encoding='utf8')
        def change(old,new):
            nonlocal s
            if s.count(old)!=1:raise ValueError((name,old))
            s=s.replace(old,new)
        if name=='autopick.py':
            if 'def daily_review(' in s:raise ValueError('already installed')
            s+='\n\n'+(home/'daily.py').read_text(encoding='utf8')
        elif name=='scan.py':
            change('"leader": _ldr_view(),','"leader": _ldr_view(reg.get("allow_momentum")),')
            change('def _ldr_view():','def _ldr_view(allow=False):')
            change('def _ldr_close(old, day):','def _ldr_close(old, day, allow=False):')
            change('target=_ldr_close,args=(old,day),','target=_ldr_close,args=(old,day,allow),')
            change('        blob = _ldr_pack(data)',"""        # 2026-12-24 v0.6 | keep prior independent simulations isolated.
        try:
            data['view']['daily6']=autopick.advance_forward(old['view'],data['view'],quotes,allow)
        except Exception:
            data['view']['daily6']=dict(old['view'].get('daily6') or {},error=True,blocked=True)
        blob = _ldr_pack(data)""")
        elif name=='server.py':
            change('    return {\n        "ts": time.strftime','    result = {\n        "ts": time.strftime')
            change('\n\n# 异步快照缓存','''    # 2026-12-24 v0.6 | discretionary review, never connected to execution.
    try:
        result["daily"]=autopick.daily_review(result)
    except Exception:
        result["daily"]={"status":"wait","reason":"复核暂不可用","candidate":None}
    return result


# 异步快照缓存''')
            change('            self._json(data)\n            return\n\n        if path == "/api/execution":','''            if qs.get("view", [""])[0] == "daily":
                # Minimal authenticated projection for private reports. Never send account details.
                data = {"ts": data.get("ts"), "state": data.get("state"), "daily": data.get("daily"),
                        "asof": (data.get("meta", {}).get("leader") or {}).get("day"),
                        "sections": sorted(data.keys())}
            self._json(data)
            return

        if path == "/api/execution":''')
        else:
            change('/app.js?v=20261224clean5','/app.js?v=20261224daily6')
            change('aria-label="TradingDesk 尾盘选股"','aria-label="TradingDesk 每日选股"')
            change('>尾盘选股</span><span class="wv-short">尾盘</span>','>每日选股</span><span class="wv-short">每日</span>')
            change('<section id="view-close">','<section id="view-close">\n'+(home/'panel.html').read_text(encoding='utf8'))
            change('</head>','<style>\n'+(home/'panel.css').read_text(encoding='utf8')+'</style>\n</head>')
            change('</body>', '<script>\n'+(home/'panel.js').read_text(encoding='utf8')+'</script>\n</body>')
            change('<h1>尾盘选股<span class="tag-sim">仅模拟','<h1>尾盘旧版<span class="tag-sim">仅作对照')
        if name.endswith('.py'):compile(s,name,'exec')
        out=target/'app'/name
        out.parent.mkdir(exist_ok=True,parents=True)
        out.write_text(s,encoding='utf8')
if __name__=='__main__':patch(Path(sys.argv[1]),Path(sys.argv[2]))
