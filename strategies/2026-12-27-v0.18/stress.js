// 2026-12-27 · v0.18 · Derived only from the v0.17 report embedded by dashboard.py.
function stressSummary(selected) {
  const variants=data.results.filter(x=>x.period===selected.period && x.months===selected.months &&
    x.model===selected.model);
  const box=$('sensitivity');
  if(variants.length<2){
    box.textContent='此区间与周期只有一种已测设置，无法比较稳健性。';
    return;
  }
  const worst=variants.reduce((a,b)=>+a.dd>+b.dd?a:b);
  const cagr=variants.map(x=>+x.cagr);
  const count=variants.filter(x=>+x.dd>20).length;
  box.textContent=names[selected.model]+' · 同区间及轮换周期共 '+variants.length+' 组设置，'+count+
    ' 组回撤超过 20%。年化范围 '+pct(Math.min(...cagr))+' 至 '+pct(Math.max(...cagr))+
    '。最大回撤 '+pct(worst.dd)+'（'+worst.month+' 月、'+(+worst.initial/10000)+' 万元、单边滑点 '+
    (+worst.bp/100).toFixed(2)+'%，'+worst.start+' 至 '+worst.end+'）。各组历史重叠，超限组数不能解释为未来概率。';
}
