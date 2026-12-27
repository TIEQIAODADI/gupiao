"""v0.17 · 2026-12-27. Build a local self-contained reader for the research CSVs."""
import csv
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
HTML="""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>主板龙头研究 · v0.17</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f8;color:#163947;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1080px;width:94%;margin:26px auto}header{padding:26px;background:linear-gradient(120deg,#103343,#145957);border-radius:16px;color:white}
h1,h2,p{margin:0}h1{font-size:clamp(22px,3vw,30px);margin:8px 0}header small,header p{color:#ceede9}
section{background:white;border-radius:14px;border:1px solid #dde6ea;margin-top:16px;padding:22px;min-width:0}h2{font-size:17px;margin-bottom:10px}
nav,aside,.pair{display:flex;flex-wrap:wrap;gap:10px}nav{margin:15px 0}label,small,footer{font-size:13px;color:#476471}
select,button{background:white;cursor:pointer;color:#17444d;border:1px solid #bccfd6;border-radius:7px;padding:8px;font:inherit;max-width:100%}
select{display:block;font-size:14px;margin-top:4px}button{border-color:transparent;padding:4px 6px;font-weight:600}button:hover{background:#f0f7f8}
aside{display:grid;grid-template-columns:repeat(4,1fr);margin:18px 0}aside div{border-radius:9px;padding:12px;background:#f2f7f7}strong{display:block;font-size:23px}
.table{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap}td,th{text-align:right;padding:10px 7px;border-bottom:1px solid #e6eff0}td:first-child,th:first-child{text-align:left}
th{font-size:13px;font-weight:500;color:#546a74}tr.on,tr.on button{background:#dff4ec;color:#086354}
.warn{color:#a5461d}.note{color:#774c1a;background:#fff4df;padding:11px 14px;margin-top:14px;font-size:14px;border-radius:8px}
.pair section{flex:1 1 370px}footer{margin:18px 4px}#plot{padding-top:8px}.bar{display:grid;grid-template-columns:68px 1fr 65px;align-items:center;gap:10px;margin:10px 0;font-size:13px}
.bar i{border-radius:4px;height:11px;display:block;background:#0f867a}.track{position:relative;background:#ecf2f3;border-radius:4px}.track:after{position:absolute;left:40%;content:"";height:17px;top:-3px;border-left:2px dashed #b87c33}
.bar b{text-align:right}#sum{font-weight:600}#legend{display:block;margin:8px 0}details{margin-top:12px}summary{cursor:pointer;color:#006862}
@media(max-width:680px){main{margin:12px auto}section,header{padding:14px}aside{grid-template-columns:repeat(2,1fr)}strong{font-size:20px}.pair{gap:0}label{width:100%}select{width:100%}}
</style>
<main><header><small>A 股研究　/　v0.17　·　2026.12.27</small><h1>低估值龙头，仓位和退出如何影响收益？</h1>
<p>预设综合方案未通过收益目标。补测中的波动率仓位加估值退出，对资金规模和换仓月份敏感。</p></header>
<section>
<h2>同一条件下比较</h2>
<nav><label>区间<select id="period"><option value="full">2014 — 2026</option><option value="later">2021 — 2026</option><option value="common">2020 — 2026</option></select></label>
<label>轮换周期<select id="months"></select></label><label>模拟条件<select id="variant"></select></label></nav>
<div id="sum"></div><aside id="stats"></aside><small>点击方案名查看详情。回撤超过 20% 时以橙色标出。单笔胜率由盈利笔数除以平仓笔数。</small>
<div class="table"><table><thead><tr><th>模拟方案</th><th>年化收益</th><th>最大回撤</th><th>胜率</th><th>盈亏比</th><th>盈利 / 交易</th><th>平均仓位</th></tr></thead><tbody id="rows"></tbody></table></div>
<div id="message" class="note"></div>
</section>
<div class="pair"><section><h2>滚动五年最大回撤</h2>
<label>单独选择复核方案<select id="review"></select></label>
<small id="legend">以下固定按 1.5 万元、6 月起算、12 个月轮换、单边滑点 0.05%。虚线为 20%。</small>
<div id="plot"></div><small>相邻区间重叠四年，每段独立投入，不能视为八次独立验证。</small>
</section><section><h2>剔除最大贡献公司</h2><small>使用左侧复核方案，2021.06 — 2026.06 重新选股。只用于诊断集中度。</small><aside id="stress" style="grid-template-columns:1fr 1fr"></aside>
<h2>未满一年观察</h2><div id="partial"></div><div class="note">2026.06.01 至 09.30，按期末市值计入未平仓股票。未满年的收益不年化，也不计入上表。</div>
</section></div>
<section><h2>读数说明</h2><p>在沪深主板优质行业龙头中筛选估值低于行业中位数、且不高于公司过去三个同月快照中位数的股票。每个行业至多一只，持仓上限五只，未用资金留现金。</p>
<details open><summary>预设与补测</summary>预设方案合用买点排序、按波动率调整仓位、市场强弱与三类退出。补测只保留波动率仓位和估值退出。过去 60 个交易日年化波动率越高，分配预算越少，单股上限 20%。估值达到入选时历史中位数的 1.5 倍，下一交易日尝试退出。</details>
<details><summary>交易成本与数据</summary>模拟计入双边佣金、过户费、卖出印花税及滑点。按 100 股整手，开盘封板不新买，受阻卖出延后。复权因子近似分红再投入，沪深300使用价格指数。历史财报更正与行业回溯可能带来偏差，结果不代表未来收益。</details></section>
<footer>本地研究报告 · 无联网请求或下单功能 · 冻结来源为 Tushare / qlib、CryUshio、QuantaAlpha。</footer>
</main>
<script>
const data=__DATA__, $=id=>document.getElementById(id);
const names={history:'历史低估值',cash:'单股上限 12%',blend:'预设综合方案',volatility:'波动率仓位',vol_heat:'波动率＋估值退出'};
let focus='vol_heat';
const pct=x=>(+x).toFixed(2)+'%';
const option=(v,s)=>'<option value="'+v+'">'+s+'</option>';
const card=(l,x)=>'<div><small>'+l+'</small><strong>'+x+'</strong></div>';
function setup(){
 const current=$('months').value;
 const values=$('period').value==='later'?[3,6,12]:[3,6,12,24];
 $('months').innerHTML=values.map(v=>option(v,v+' 个月')).join('');
 $('months').value=values.includes(+current)?current:'12';
 variants();
}
function variants(){
 const list={'6-15000-5':'6 月 · 1.5 万元 · 0.05% 滑点'};
 if($('months').value==='12'&&$('period').value!=='common')Object.assign(list,{'6-30000-5':'6 月 · 3 万元 · 0.05% 滑点','5-15000-5':'5 月 · 1.5 万元 · 0.05% 滑点','7-15000-5':'7 月 · 1.5 万元 · 0.05% 滑点','6-15000-10':'6 月 · 1.5 万元 · 0.10% 滑点'});
 const prev=$('variant').value;
 $('variant').innerHTML=Object.entries(list).map(([k,v])=>option(k,v)).join('');
 if(list[prev])$('variant').value=prev;
 show();
}
function show(){
 const rows=data.results.filter(x=>x.period===$('period').value&&x.months===$('months').value&&[x.month,x.initial,x.bp].join('-')===$('variant').value&&names[x.model]);
 const r=rows.find(x=>x.model===focus);
 $('sum').textContent=names[focus]+'　'+r.start+' 至 '+r.end;
 $('stats').innerHTML=card('累计收益',pct(r.return_pct))+card('年化收益',pct(r.cagr))+card('最大回撤',pct(r.dd))+card('单笔胜率',pct(r.win_pct));
 $('rows').innerHTML=rows.map(x=>'<tr class="'+(x.model===focus?'on':'')+'"><td><button data-name="'+x.model+'">'+names[x.model]+'</button></td><td>'+pct(x.cagr)+'</td><td class="'+(+x.dd>20?'warn':'')+'">'+pct(x.dd)+'</td><td>'+pct(x.win_pct)+'</td><td>'+(x.payoff?(+x.payoff).toFixed(2):'—')+'</td><td>'+x.wins+' / '+x.n+'</td><td>'+pct(x.exposure)+'</td></tr>').join('');
 $('message').textContent='同期沪深300价格指数年化 '+pct(r.index_cagr)+'，最大回撤 '+pct(r.index_dd)+'。所选方案最大回撤发生于 '+r.peak+' 至 '+r.trough+'。按整手数和预算重算，换本金或滑点可能改变股票组合。';
}
function review(){
 const key=$('review').value;
 $('plot').innerHTML=data.rolling.filter(r=>r.model===key).map(r=>'<div class="bar"><span>'+r.start.slice(0,4)+'–'+r.end.slice(2,4)+'</span><div class="track"><i style="width:'+2*r.dd+'%;background:'+(r.dd>20?'#bb6128':'#0f867a')+'"></i></div><b>'+pct(r.dd)+'</b></div>').join('');
 const e=data.exclusions.find(r=>r.model===key&&r.top==='True');
 $('stress').innerHTML=card('剔除 '+e.code.slice(0,6)+' 后年化',pct(e.cagr))+card('对应最大回撤',pct(e.dd));
 const p=data.partial.find(r=>r.model===key);
 $('partial').textContent=names[key]+'买入 '+p.bought+' 只，已平仓 '+p.closed+' 只，区间收益 '+pct(p.return_pct)+'，最大回撤 '+pct(p.dd)+'。';
}
$('review').innerHTML=Object.entries(names).map(([k,v])=>option(k,v)).join('');
$('review').value=focus;
$('review').onchange=review;
$('rows').onclick=e=>{if(e.target.dataset.name){focus=e.target.dataset.name;show();$('review').value=focus;review()}};
$('period').onchange=setup;$('months').onchange=variants;$('variant').onchange=show;setup();review();
</script></html>"""


def build(target):
    data={}
    for name in ['results','rolling','exclusions','partial']:
        with (ROOT/'report'/(name+'.csv')).open(encoding='utf8') as fp:
            data[name]=list(csv.DictReader(fp))
    target.write_text(HTML.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<','\\u003c')),encoding='utf8')


if __name__=='__main__':build(Path(sys.argv[1]))
