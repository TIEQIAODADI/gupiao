"""2026-12-27 v0.16 research report. All values from CSV, no external assets."""
import sys
from pathlib import Path
import pandas as pd


def draw(folder):
    windows=pd.read_csv(folder/'rolling.csv')
    colors=['#056a66','#345e9a','#9e491d']
    rows=[('value','低估值龙头'),('rank_guard','主方案'),('history','历史估值补测')]
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 990 560" role="img" aria-label="滚动五年年化收益率与最大回撤">',
           '<rect width="990" height="560" rx="12" fill="#f4f7fa"/>',
           '<g font-family="system-ui,sans-serif" font-size="15" fill="#163344">']
    def label(x,y,s,attrs=''):
        parts.append(f'<text x="{x}" y="{y}" {attrs}>{s}</text>')
    label(30,41,'连续运行五年，风险有多大？','font-size="24" font-weight="bold"')
    label(30,73,'每年 6 月换仓，按起始年度分组。每个区间独立投入 15,000 元，空余现金不计息。')
    for j,yr in enumerate(range(2014,2022)):
        label(259+j*94,119,f'{yr}–{str(yr+5)[-2:]}','text-anchor="middle"')
    for block,(k,title) in enumerate([('cagr_pct','年化收益率'),('dd_pct','最大回撤')]):
        y=159+184*block
        label(30,y,title,'font-weight="bold" font-size="17"')
        for i,(model,name) in enumerate(rows):
            values=windows[windows.model==model].sort_values('start')[k].to_list()
            assert len(values)==8
            yy=y+14+i*43
            label(30,yy+25,name)
            for j,v in enumerate(values):
                color=colors[2] if (v>20 if block else v<0) else colors[block]
                alpha=min(.31,.06+abs(v)/150)
                x=215+94*j
                parts.append(f'<rect x="{x}" y="{yy}" width="88" height="38" rx="5" fill="{color}" opacity="{alpha:.2f}"/>')
                label(x+44,yy+25,f'{v:.1f}%',f'text-anchor="middle" fill="{color}" font-weight="600"')
    label(30,518,'橙色代表年化亏损或最大回撤超过 20%。相邻区间重叠四年。')
    label(30,543,'首个区间有未能按期卖出的持仓，按期末市值计。后续区间未使用该笔资金。','font-size="13"')
    (folder/'windows.svg').write_text('\n'.join(parts+['</g>','</svg>'])+'\n',encoding='utf8')

if __name__=='__main__':draw(Path(sys.argv[1]))
