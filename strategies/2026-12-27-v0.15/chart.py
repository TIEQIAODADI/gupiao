"""Render a portable research graphic from the daily equity series."""
from pathlib import Path
import sys
import pandas as pd


def render(folder):
    df=pd.read_csv(folder/'daily_nav.csv',index_col=0)
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 476" role="img" aria-label="主板双击模拟净值与最大回撤">',
           '<rect width="960" height="476" rx="16" fill="#f6f9fa"/>',
           '<g font-family="system-ui, sans-serif" fill="#123541" font-size="15">']
    def label(x,y,text,attrs=''):
        parts.append(f'<text x="{x}" y="{y}" {attrs}>{text}</text>')
    label(30,43,'长线模拟  /  持股集中度与净值','font-size="23" font-weight="bold"')
    label(925,42,'2014.06 — 2026.06　·　每年换仓','text-anchor="end"')
    label(30,75,'初始资金 15,000 元，起点净值 1。曲线按每月末取样，最大回撤按每日收盘计算。')
    def X(i):return 59+845*i/(len(df)-1)
    def Y(y):return 353-54*y
    for level in range(1,5):
        y=Y(level)
        parts.append(f'<path d="M59 {y}H904" stroke="#cfdce0" stroke-width="1"/>')
        label(30,y+4,str(level))
    markers=[0]+[i for i in range(1,len(df)) if i==len(df)-1 or df.index[i][:7]!=df.index[i+1][:7]]
    for year in range(2014,2027,2):
        i=next(i for i,t in enumerate(df.index) if t.startswith(str(year)+'-06'))
        label(round(X(i)),371,str(year),'text-anchor="middle"')
    for i,(key,title,color) in enumerate([('1','单股','#bb542e'),('5','最多五只','#00796c'),('index','沪深300价格','#4263ae')]):
        s=df[key]
        path=' '.join(f'{X(k):.1f},{Y(s.iloc[k]):.1f}' for k in markers)
        parts.append(f'<polyline points="{path}" stroke="{color}" stroke-width="2.6" fill="none" stroke-linejoin="round"/>')
        x=32+310*i
        parts.append(f'<circle cx="{x+6}" cy="407" r="6" fill="{color}"/>')
        label(x+20,413,title+'   '+f'{s.iloc[-1]:.2f} 倍',f'fill="{color}" font-size="18" font-weight="bold"')
        label(x+20,441,'最大回撤   '+f'{100*(1-(s/s.cummax()).min()):.2f}%')
    parts.extend(['</g>','</svg>'])
    (folder/'equity.svg').write_text('\n'.join(parts)+'\n',encoding='utf8')

if __name__=='__main__':render(Path(sys.argv[1]))
