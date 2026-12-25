// v0.9 · 2026-12-25. Distinguish estimated order flows from trading activity.
let useMoney=false;
const financeTabs=[...document.querySelectorAll('.links9 button')];
financeTabs.forEach((a,i)=>a.onclick=()=>{
 useMoney=!!i;financeTabs.forEach(b=>b.setAttribute('aria-pressed',String(a===b)));reviewView(latest)
});
function cash9(n){
 if(!Number.isFinite(n))return '待核对';
 return (n>0?'+':'')+(Math.abs(n)>=1e8?num(n/1e8)+'亿':num(n/1e4,0)+'万')
}
function reviewView(data){
 const a=data?.daily,z=data?.analysis,rows=clear('finance9'),w=clear('verdict');
 const flow=z?.stock,live=a?.review,verdict=a?.assessment;
 const lines=useMoney?z?.funds:z?.turnover;
 let summary='等待当日市场数据，过期记录不展示。';
 if(z&&data.market){
  if(useMoney){
   const pos=(lines||[]).filter(x=>x.net>0),neg=(lines||[]).filter(x=>x.net<0);
   summary=lines?.length?'已核实 '+lines.length+' / '+z.board_count+' 个固定板块。'+(pos.length?'流入居前：'+pos[0].name+' '+cash9(pos[0].net)+'。':'')+(neg.length?'流出居前：'+neg.at(-1).name+' '+cash9(neg.at(-1).net)+'。':''):'暂无可核对的收盘资金流。缺失不按零处理。';
  }else{
   const top=lines?.[0];
   summary=top?'样本成交额最高的行业为 '+top.name+'，其中上涨股占成交额 '+pct(top.share,1)+'。成交活跃不代表资金净流入。':'行业样本不足，暂停排序。';
  }
  if(live?.code)summary+='　'+live.name+' · '+live.label+'。';
  if(a?.watch&&verdict)summary+='　个股复核：'+a.watch.name+' · '+verdict.label+'。';
 }
 put('summary9',summary);
 const topValue=Math.max(1,...(lines||[]).map(x=>useMoney?Math.abs(x.net):x.amount));
 for(const r of (lines||[])){
  const box=el(rows,'div',null,'data'),title=el(box,'div');
  el(title,'b',r.name);el(title,'small',useMoney?'5日 '+cash9(r.net5):r.n+' 只 · '+pct(r.change,2,true));
  const meter=el(box,'div',null,'meter');
  bar(meter,(useMoney?Math.abs(r.net):r.amount)/topValue,useMoney?(r.net>0?'#dc645a':'#15967e'):'#6f96b5');
  el(box,'span',useMoney?cash9(r.net):num(r.amount/1e8,1)+'亿',useMoney?color(r.net):'');
  el(box,'span',useMoney?num(r.ratio,1)+'%':pct(r.share,1));
 }
 put('source9',useMoney?'东方财富 · 仅收盘后核对五个交易日。右列为当日主力估算净额和占比，仅比较所列样本。大单口径不代表机构实际持仓。':'腾讯行情 · 右列为行业成交额和其中上涨股成交额占比。按成交额列前六个行业，与主力资金估算分开。');
 if(live){
  const div=el(w,'div',null,'info'+(live.label==='延续观察'?'':' warn'));
  el(div,'b',(live.code?live.name+' '+live.code+' · ':'')+live.label+(live.stamp?'　'+live.stamp:''));
  el(div,'p',live.note);
  for(const g of live.topics||[]){el(w,'h3',g.name+'　'+g.label);el(w,'p',g.note,'note')}
 }
 if(a?.watch&&verdict){
  const box=el(w,'div',null,'info'+(verdict.label==='重点复核'?'':' warn'));
  el(box,'b',verdict.label);el(box,'p',verdict.note);
  if(flow&&a.watch.code===flow.code){
   let row=el(w,'div',null,'metrics');
   numbers(row,[['当日主力估算',cash9(flow.net),color(flow.net)],['五日累计',cash9(flow.net5),color(flow.net5)],['净流入天数',flow.positive+' / 5']]);
   el(w,'p','东方财富 · '+flow.day+' 收盘核对，按大单及超大单统计。','small');
  }
 }
 if(a)el(w,'p','以上是观察优先级，不是买入指令。自动复核尚未独立回测，原模拟继续按次日开盘规则统计。','note');
}
