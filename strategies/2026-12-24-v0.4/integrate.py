"""2026-12-24 v0.4 | TradingDesk HTML + snapshot contract. Local transform only."""
from pathlib import Path
import re,sys

def build(source):
    def asset(name):
        return Path(__file__).with_name(name).read_text(encoding='utf8')
    start='<section id="view-close">'
    tag=r'<script src="/app\.js\?v=[a-zA-Z0-9_-]+"></script>'
    if 'id="sd4"' in source or source.count(start)!=1 or source.count('</head>')!=1 or len(re.findall(tag,source))!=1:
        raise ValueError('Review the template before integrating')
    result=source.replace('</head>','<style>\n'+asset('short.css')+'</style>\n</head>')
    result=result.replace(start,start+'\n'+asset('panel.html'))
    return re.sub(tag,lambda m:'<script src="/app.js?v=20261224sd4"></script>\n<script>\n'+asset('short.js')+'</script>',result)

if __name__=='__main__':
    with Path(sys.argv[2]).open('x',encoding='utf8') as output:
        output.write(build(Path(sys.argv[1]).read_text(encoding='utf8')))
