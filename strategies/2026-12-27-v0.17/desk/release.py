"""v0.17.1 / 2026-12-27. Build outside git from an exact, backed-up v0.14.1 pair."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import dashboard

PINS = {
    'server.py':'06239c8cec755167dfd05b5f4e783318e9a840a1aafb6232fdae461f192d3de9',
    'index.html':'2ee78fd2d6fd406343d14c0ca08b570e81822ace2354992b55d7d4506e26b59e'
}


def once(s, before, after):
    if s.count(before)!=1:
        raise ValueError('unrecognized source')
    return s.replace(before, after, 1)


def service(s):
    cohort = json.loads((HERE/'cohort.json').read_text(encoding='utf8'))
    helper = (HERE/'monitor.py').read_text(encoding='utf8')
    s = once(s, 'class Desk:', helper+'\nDAVIS_COHORT = '+repr(cohort)+'\n\nclass Desk:')
    s = once(s, "stage='',scan=None,analysis=None):", "stage='',scan=None,analysis=None,long_marks=None):")
    s = once(s, 'with self.mu:self.last=data',
             "data['_long_marks']=long_marks or {}\n        with self.mu:self.last=data")
    s = once(s, 'stage,scan,result)', """stage,scan,result,
                long_marks={r['code']:qs.get(r['code']) for r in DAVIS_COHORT['samples']})""")
    s = once(s, "        return {k:data[k] for k in ('ts','daily','version','close_day','stage')} if light else data",
             """        view=davis_view(DAVIS_COHORT,data,now())
        keys=('ts','daily','version','close_day','stage') if light else data
        return dict({k:data[k] for k in keys if k!='_long_marks'},davis=view)""")
    compile(s,'app/server.py','exec')
    return s


def page(s, report):
    s = once(s, '20261227v14', '20261227v171')
    s = once(s, '<title>主板信号台 · 五日观察</title>',
             '<title>主板信号台 · 五日观察与长线龙头</title>')
    s = once(s, '</nav>', '<button aria-pressed="false" data-id="davis">长线龙头</button></nav>')
    s = once(s, '</style>', (HERE/'panel.css').read_text(encoding='utf8')+'\n</style>')
    s = once(s, '<footer>', (HERE/'panel.html').read_text(encoding='utf8')+'\n<footer id="shortFoot">')
    s = once(s, '  const d=data?.daily', '  updateDavis(data);\n  const d=data?.daily')
    s = once(s, "document.querySelectorAll('select')", "document.querySelectorAll('#study select')")
    s = once(s, "  document.querySelectorAll('nav button').forEach(b=>{",
             """  $('shortFoot').hidden=btn.dataset.id==='davis';
  if(btn.dataset.id==='davis')loadReport();
  document.querySelectorAll('nav button').forEach(b=>{""")
    s = once(s, "let busy=false,timer;", (HERE/'panel.js').read_text(encoding='utf8')+'\nlet busy=false,timer;')
    # An isolated shadow root keeps both reports' selectors and styles independent.
    style = report.split('<style>',1)[1].split('</style>',1)[0]
    style = style.replace('body{',':host{display:block;').replace('width:94%', 'width:100%')
    content = '<style>'+style+'</style><main>'+report.split('<main>',1)[1].split('</main>',1)[0]+'</main>'
    content = content.replace('本地研究报告 · 无联网请求或下单功能','历史研究 · 仅模拟')
    script = report.split('<script>',1)[1].split('</script>',1)[0]
    script = once(script,'document.getElementById','root.getElementById')
    s = once(s,'__CONTENT__',json.dumps(content,ensure_ascii=False).replace('<','\\u003c'))
    s = once(s,'__SCRIPT__',script)
    return once(s, '</script>',"""if(location.hash==='#davis')document.querySelector('[data-id=davis]').click();
</script>""")


def build(source, target):
    os.umask(0o077)
    if HERE.parents[2] in (target.resolve(), *target.resolve().parents) or target.resolve()==source.resolve():
        raise ValueError('use a separate, private destination')
    inputs = {}
    for name, pin in PINS.items():
        raw = (source/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=pin:
            raise ValueError('unexpected version of '+name)
        inputs[name] = raw.decode()
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'report.html'
        dashboard.build(path)
        html = page(inputs['index.html'],path.read_text(encoding='utf8'))
    py = service(inputs['server.py'])
    target.mkdir(mode=0o700,exist_ok=False)
    for key, text in [('server.py',py),('index.html',html)]:
        (target/key).write_text(text, encoding='utf8')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('backup',type=Path)
    p.add_argument('target',type=Path)
    args=p.parse_args()
    build(args.backup,args.target)
