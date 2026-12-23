<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>收盘研究室 · 选股复盘 v0.3</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f5;color:#152f36;font:14px/1.65 system-ui,sans-serif;font-variant-numeric:tabular-nums}
header{background:#102d35;color:white}main,header div{width:min(1140px,94%);margin:auto}header div,.row,nav{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}header div{height:68px}header b{font-size:19px}header span{color:#ace9dc}
section{background:white;border:1px solid #dde6e6;border-radius:16px;padding:22px;margin:16px 0}
h1{font-size:26px;margin:0}h2{font-size:17px;margin:0}small,p,footer,th{color:#546c75}p{margin:6px 0}main{padding:24px 0}
nav{justify-content:start;gap:4px}button,select,input{font:inherit;color:inherit;background:white;cursor:pointer;border:1px solid #dbe4e6;border-radius:8px;padding:7px 12px}button:hover{background:#e5f6f2}button.on{background:#115f58;color:white;border-color:#115f58}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin:22px 0}.grid div{border-left:2px solid #d9e9e6;padding-left:15px}.grid b{display:block;font-size:26px}.tag{color:#8a4618;background:#fff1de;border-radius:6px;padding:4px 10px}
.teal{color:#007e71}.red{color:#ae4336}svg{display:block;width:100%}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right}td,th{padding:11px;border-bottom:1px solid #edf1f1}th{background:#f6f9f9;font-weight:500}td:first-child,th:first-child{text-align:left}tr:hover{background:#f6faf9}td svg{width:112px;margin-left:auto}
#status{background:#eaf6f3;padding:12px 16px;border-radius:8px;margin:15px 0}footer{padding-bottom:20px}input{width:150px}
@media(max-width:680px){section{padding:14px}.grid{grid-template-columns:1fr 1fr}.grid b{font-size:22px}header b{font-size:16px}h1{font-size:22px}button,select{padding:6px 9px}#plot svg{min-width:570px}}
</style>
<header><div><b>◩　收盘研究室　<small style="color:#96c5c5">v0.3</small></b><span>历史模拟 · 离线</span></div></header>
<main>
<div class="row"><h1>策略复盘</h1><nav><select id="period" aria-label="回测区间"><option>全期</option><option>前半段</option><option>后半段</option></select><select id="cost" aria-label="单边滑点"><option>单边滑点 5 bp</option><option>单边滑点 0 bp</option><option>单边滑点 10 bp</option></select></nav></div>
<section><div class="row"><h2 id="range"></h2><nav><b class="teal">━ v0.3 收盘过滤</b>　<span style="color:#667996">┄ v0.2 原组合</span></nav></div>
<div class="grid" id="metrics"></div><div class="scroll" id="plot"></div><p id="summary"></p><p id="risk"></p></section>
<section><div class="row"><nav><button id="pool">期末选股</button><button id="fills">模拟成交</button><button id="rules">规则与限制</button></nav><input id="query" placeholder="搜索股票代码" aria-label="搜索股票代码" maxlength="6"></div>
<div id="status"></div><div class="scroll" id="table"></div></section>
<footer>2026-12-24 · v0.3　数据来源为导入的日线 CSV。示例复算使用 Stock Analysis / S&P Global 历史快照。仅供研究，无下单功能。</footer></main>
<script>
const D=__DATA__, $=id=>document.getElementById(id),pct=x=>(100*x).toFixed(2)+'%',money=x=>x.toFixed(2),label=x=>x==='rebound'?'低位反弹':x==='trend'?'趋势回踩':'—';
let tab='pool';
function graph(series,big){
 const values=series.flat(),max=Math.max(...values),min=Math.min(...values),w=big?960:110,h=big?182:30,left=big?62:1;
 let out='<svg role="img" aria-label="'+(big?'两版累计收益率':'近十五日收盘走势')+'" viewBox="0 0 '+(left+w+6)+' '+(h+24)+'">';
 if(big)for(let i=0;i<=4;i++){let y=12+h*i/4;out+='<path stroke="#e1ebea" d="M62 '+y+'h960"/><text fill="#546c75" font-size="12" x="0" y="'+(y+4)+'">'+pct(max-(max-min)*i/4)+'</text>'}
 series.forEach((a,j)=>{const points=a.map((n,i)=>[left+w*i/(a.length-1),12+h*(max-n)/(max-min||1)].join(',')).join(' ');
 out+='<polyline fill="none" stroke="'+(j?'#899bb7':'#007e71')+'" stroke-width="'+(j?2:2.7)+'" stroke-dasharray="'+(j?'6 5':'none')+'" points="'+points+'"/>'});
 return out+'</svg>'
}
function render(){
 let i=$('period').selectedIndex*6+$('cost').selectedIndex,a=D.result[i+3],b=D.result[i],t=a.trades,curve=a.curve,win=t.filter(r=>r[10]>0).length;
 $('range').textContent=curve[0][0]+' — '+curve.at(-1)[0]+'　累计收益率';
 $('metrics').innerHTML=[['净收益率',pct(a.pnl/D.capital)],['净损益（元）',money(a.pnl)],['最大回撤',pct(a.dd)],['盈利 / 已平仓',win+' / '+t.length]].map(([k,v])=>'<div>'+k+'<b>'+v+'</b></div>').join('');
 $('plot').innerHTML=graph([a,b].map(r=>[0,...r.curve.map(x=>x[3]/D.capital-1)]),true);
 $('summary').textContent='同期 v0.2 收益率 '+pct(b.pnl/D.capital)+'，最大回撤 '+pct(b.dd)+'。两版均按 '+D.capital+' 元独立起算。';
 $('risk').textContent=t.length?'扣除最大一笔收益后，其他交易合计 '+money(a.pnl-Math.max(...t.map(r=>r[10])))+' 元（未重排仓位）。':'当前区间无成交。';
 for(let id of ['pool','fills','rules'])$(id).className=id===tab?'on':'';
 $('query').hidden=tab==='rules';
 let rows=[],titles=[],q=$('query').value.trim();
 if(tab==='pool'){
 let n=D.pool.filter(p=>!p.why).length;
 $('status').textContent='固定快照 '+D.result[0].curve.at(-1)[0]+'　·　'+D.count+'/10 站上五日线　·　'+(n?n+' 只通过初筛':'无候选，保持观察')+'。区间选择仅影响回测。';
 titles=['股票代码','近15日','收盘价','复权涨跌','触发形态','初筛结果'];
 rows=D.pool.filter(p=>p.code.includes(q)).map(p=>[p.code,graph([p.prices],false),money(p.prices.at(-1)),pct(p.change),label(p.name),p.why||'通过 · 待复核']);
 }else if(tab==='fills'){
 $('status').textContent='v0.3 模拟成交按退出日倒序排列，净损益已扣除模型费用。星号表示跨复权调整。';
 titles=['代码','形态','信号日','买入日','卖出日','天数','股数','净损益（元）'];
 rows=t.slice().reverse().filter(r=>r[1].includes(q)).map(r=>[r[1]+(r[9]?' *':''),label(r[0]),...r.slice(2,7),money(r[10])]);
 }else{
 $('status').textContent='仅做历史研究。两版共用相同样本，没有独立样本外验证。';
 $('table').innerHTML='<p>反弹优先。昨日复权收盘为此前五日最低，今日收阳且收盘回升。趋势回踩要求至少六只站上五日线，个股重新站上五日线且五日线高于十日线。</p><p>v0.3 要求收盘处于日内振幅上方 40%，剔除无振幅和复权涨幅达到 5% 的信号。次日开盘模拟买入，最多两只。首日收盘较开盘跌至少 3% 则次日开盘退出，否则第 3 日退出，跌停阻卖超过第 5 日则回测失败。</p><p>佣金双边万 2.5，最低 5 元，过户费双边十万分之一，卖出印花税万 5。限价及分红用近似值。未覆盖停牌、实际排队和完整公司行动。分段回测独立起算，结果不可相加。</p>';return
 }
 $('table').innerHTML='<table><thead><tr>'+titles.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'+(rows.length?'':'<p>没有匹配记录</p>')
}
for(let id of ['pool','fills','rules'])$(id).onclick=()=>{tab=id;render()};
for(let id of ['period','cost','query'])$(id).oninput=render;
render()
</script></html>
