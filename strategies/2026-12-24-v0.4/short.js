// 2026-12-24 v0.4 | TradingDesk /api/snapshot | observation only
(()=>{
'use strict';
function evaluate(d, now=Date.now()){
 const review=d?.meta?.strategy_review, cap=review?.max_lot;
 const age=now-Date.parse(String(d?.ts||'').replace(' ','T')+'+08:00');
 const valid=Number.isFinite(age)&&age>=-60000&&age<=(d?.state==='盘中'?180000:720000)
   &&Array.isArray(d?.rebound)&&Array.isArray(d?.swing)&&Number.isFinite(cap)&&cap>0;
 if(!valid)return {ok:false,rows:[],pass:0};
 const rows=[];
 for(const key of ['rebound','swing']){
  for(const x of d[key]){
   const r=key==='rebound',days=r?2:x?.max_hold;
   const row={title:String(x?.name||'未命名')+' '+String(x?.code||''),kind:r?'超跌反弹':'蓝筹趋势',score:x?.score,why:[],ratio:null};
   const bad=message=>row.why.push(message);
   if(!Number.isInteger(days)||days<1)bad('期限未知');
   else if(days>5)bad('原计划 '+days+' 日，超过 5 日');
   if(!r)bad('趋势策略仅观察');
   if(!Number.isFinite(x?.price)||x.price<=0||!Number.isFinite(x?.score)||!x?.code)bad('数据不完整');
   else{
    if(x.price*100>cap+1e-7)bad('一手超限');
    if(r){
     if(!Number.isFinite(x.stop)||!Number.isFinite(x.target)||!(0<x.stop&&x.stop<x.price&&x.price<x.target))bad('止损或目标位置异常');
     else{
      row.ratio=(x.target-x.price)/(x.price-x.stop);
      if(row.ratio<1.5-1e-9)bad('目标空间不足风险的 1.5 倍');
     }
    }
   }
   rows.push(row);
  }
 }
 rows.sort((a,b)=>Number(Boolean(a.why.length))-Number(Boolean(b.why.length))||
   (b.ratio??0)-(a.ratio??0)||(b.score||0)-(a.score||0));
 return {ok:true,rows,pass:rows.filter(x=>!x.why.length).length,cap};
}
if(typeof module==='object'&&module.exports&&typeof document==='undefined'){module.exports=evaluate;return}
const byId=id=>document.getElementById('sd4-'+id);
let previous=null,checked=null;
function draw(){
 const d=state.data,res=evaluate(d);
 if(d===previous&&res.ok===checked)return;
 previous=d;checked=res.ok;
 const list=byId('list');list.replaceChildren();
 byId('title').textContent=!res.ok?'等待有效快照':res.pass?res.pass+' 只待复核':'暂无符合条件的短线标的';
 byId('time').textContent=(d?.state||'')+' · '+(d?.ts||'尚未更新');
 byId('count').textContent=res.ok?'反弹 '+d.rebound.length+'　趋势 '+d.swing.length+'　排除 '+(res.rows.length-res.pass):'快照过期或字段不全，已隐藏候选';
 byId('limit').textContent=res.ok?'单手上限 ¥'+res.cap.toLocaleString('zh-CN'):'单手上限待核对';
 byId('more').hidden=!res.ok;
 byId('summary').textContent='查看筛选明细与规则（'+res.rows.length+'）';
 for(const row of res.rows){
  const box=document.createElement('div');box.className='sd4-row';
  for(const value of [row.title,row.kind,row.ratio===null?'—':'空间 / 风险 '+row.ratio.toFixed(2),row.why.join(' · ')||'待复核 · 观察 1–2 日']){
   const span=document.createElement('span');span.textContent=value;box.append(span);
  }
  if(!row.why.length)box.classList.add('sd4-pass');
  list.append(box);
 }
}
draw();document.addEventListener('deskupdate',draw);setInterval(draw,15000);
})();
