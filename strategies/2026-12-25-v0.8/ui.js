// 2026-12-25 · TradingDesk v0.8. Market fields are plain text.
'use strict';
const by=id=>document.getElementById(id);
function el(p,k,t,cls){const a=document.createElement(k);if(t!=null)a.textContent=t;if(cls)a.className=cls;p.append(a);return a}
const put=(k,t)=>by(k).textContent=t;
const num=(n,f=2)=>Number.isFinite(n)?n.toFixed(f):'—';
const pct=(n,f=2,s=false)=>Number.isFinite(n)?(s&&n>0?'+':'')+num(n*100,f)+'%':'—';
const color=n=>n>0?'plus':n<0?'minus':'';
const clear=id=>{const box=by(id);box.replaceChildren();return box};
function pairs(box,rows){for(const [a,b] of rows){let r=el(box,'div',null,'item');el(r,'b',a);el(r,'span',b)}}
function numbers(box,rows){for(const [a,b,c] of rows){let r=el(box,'div');el(r,'span',a);el(r,'b',b,c)}}
function bar(box,n,c){let i=el(box,'i');i.style.background=c;i.style.width=Math.min(100,Math.max(0,100*n))+'%'}
const tabs=[...document.querySelectorAll('nav button')];
function show(key){
 tabs.forEach(t=>{let on=t.dataset.tab===key;t.setAttribute('aria-current',String(on));by(t.dataset.tab).hidden=!on;if(on)put('heading',t.textContent)});
 window.scrollTo(0,0)
}
tabs.forEach(t=>t.onclick=()=>show(t.dataset.tab));
document.querySelector('[data-go]').onclick=()=>show('list');
let latest=null,free=true,active=false,timer;
const switches=[...document.querySelectorAll('.links button')];
switches.forEach((b,i)=>b.onclick=()=>{free=!i;switches.forEach(a=>a.setAttribute('aria-pressed',String(a===b)));topicView(latest)});
function topicView(data){
 const topics=clear('topics'),e=clear('evidence');
 const rows=[...(data?.topics||[])].filter(x=>(free?x.free:x.n)>0).sort((a,b)=>free?b.free-a.free:b.n-a.n).slice(0,5);
 for(const [i,g] of rows.entries()){
  let d=el(topics,'details',null,'topic'),s=el(d,'summary');
  el(s,'em','0'+(i+1));el(s,'b',g.name);el(s,'span',(free?g.free:g.n)+' 家');
  el(d,'p','全组 '+g.n+' 家，非一字 '+g.free+' 家，最高 '+g.height+' 板。全组样本：'+g.names.join('、'))
 }
 if(!rows.length)el(topics,'div',data?.market?'当前没有可核对的题材分组。':'等待当日涨停池。','empty');
 const focus=(data?.topics||[]).filter(x=>x.free>=2).slice(0,2);
 const msg=focus.length?'观察 '+focus.map(g=>g.name).join('、')+'。次日若没有更多个股跟随或板块落后于沪深300，取消跟踪。':'暂不指定题材。至少两只非一字涨停才进入重点观察。';
 put('focus',msg);
 pairs(e,focus.map(g=>[g.name,g.free+' 家非一字涨停，最高 '+g.height+' 板。若仅剩一股支撑则放弃。']));
 if(!focus.length)el(e,'p',msg,'note');
 for(const s of (data?.market?.sectors||[]).filter(g=>g.strong).slice(0,3)){
  pairs(e,[[s.name,'上涨占比 '+pct(s.up,1)+'，领先样本 '+num(s.lead*100)+' 个百分点。上涨覆盖降至 60% 以下时不再列为强势。']])
 }
}
function study(){
 const groups=[
 ['平台回踩','模拟观察','18','61.11%','+389.98','2.01%','−71.04','+348.62','两日前放量突破 20 日平台，随后回踩不破，量能收缩。开发期亏损，暂不能认定优势稳定。'],
 ['抗跌低波','模拟观察','19','52.63%','+98.65','2.20%','+398.93','+49.14','上涨占比低于 15%，选择当日跌幅不足 2%、20 日上涨的低波动股。去掉最佳一笔后亏损 33.76 元。'],
 ['缩量首回调','已停用','8','50.00%','−155.01','1.90%','−433.60','−174.76','强势行业内，前期上涨后首次缩量回到十日线附近。两个区间均亏损，禁止加入观察名单。']];
 for(const [name,label,n,win,net,dd,dev,stress,desc] of groups){
  let card=el(by('studies'),'article',null,'card'),row=el(card,'div',null,'row');
  el(row,'h2',name);el(row,'span',label,'tag'+(label==='已停用'?' amber':''));
  numbers(el(card,'div',null,'metrics'),[['留出笔数',n],['胜率',win],['回撤',dd]]);
  pairs(card,[['留出净额',net+' 元'],['双倍滑点',stress+' 元'],['开发净额',dev+' 元']]);el(card,'p',desc,'note')
 }
 pairs(by('limits'),[['模拟本金','15,000 元'],['仓位上限','每笔 3,000 元 · 最多 3 只'],['开盘过滤','前收 −3% 至 +1%'],['退出规则','止损 4% · 止盈 5% · 第 5 日退出'],['暂停条件','连续亏损 3 笔或回撤 ≥5%']])
}
study();
by('calc').onsubmit=evt=>{
 evt.preventDefault();const p=Number(by('price').value),budget=Number(by('loss').value),box=clear('cost');
 if(!(p>=.01&&p<=9999&&budget>0&&budget<=150))return;
 let stop=Math.floor(p*96+1e-7)/100,take=Math.ceil(p*105-1e-7)/100;
 const total=(q,n,sell)=>{let value=q*n*(sell?.9995:1.0005),f=Math.max(5,value*.00025)+value*(sell?.00051:.00001);return sell?value-f:value+f};
 let n=Math.floor(3000/p/100)*100;
 while(n>0&&(total(p,n,false)>3000||total(p,n,false)-total(stop,n,true)>budget))n-=100;
 if(!n||stop<=0){box.textContent='在该风险预算内不足一手，放弃。';return}
 let cost=total(p,n,false);
 pairs(box,[['模拟上限',n+' 股'],['含费成本',num(cost)+' 元'],['止损 / 止盈',num(stop)+' / '+num(take)+' 元'],['计划损失',num(cost-total(stop,n,true))+' 元'],['若低开 8% 退出',num(cost-total(p*.92,n,true))+' 元损失']])
}
function draw(data,err=''){
 const a=data?.daily,m=data?.market,w=a?.watch,br=m?.breadth;
 latest=data;
 by('alert').hidden=!err&&a?.status!=='pause';put('alert',err||a?.reason||'');
 put('stamp',data?'更新 '+data.ts.slice(11,19):'等待有效行情');
 put('day',data?data.ts.slice(0,10)+'　·　上海时间'+(a.until?'　/　下个交易日 '+a.until.slice(5):''):'上海时间　·　仅供本人复核');
 put('phase',(data?.stage||'待核对')+'　/　'+(m?'沪深固定样本':'暂不选股'));
 put('call',!m?(data?.stage==='休市'?'休市':'等待完整行情'):br<.15?'普跌 · 只观察抗跌股':br<.45?'分化 · 暂不新增':m.top.length?'强势行业 · 等待回踩':'广度回升 · 等待主线');
 put('why',a?.reason||'数据未核实，暂停选股。');put('up',pct(br,1));by('arc').setAttribute('stroke-dasharray',String((br||0)*100)+' 100');
 put('coverage',m?'有效 '+m.n+' / '+m.total+' 只':'等待快照');
 numbers(clear('counts'),[['上涨',m?.rise??'—','plus'],['平盘',m?.flat??'—'],['下跌',m?.fall??'—','minus']]);
 let dist=clear('dist');if(m){bar(dist,br,'#dc645a');bar(dist,m.flat/m.n,'#c7d2d6');bar(dist,m.fall/m.n,'#15967e')}
 let tick=clear('ticker');
 for(const i of data?.indices||[]){let x=el(tick,'div');el(x,'span',i.name+' ETF');el(x,'b',pct(i.d,2,true),color(i.d))}
 let f=clear('flow');
 for(const [k,v,desc] of [['样本均涨幅',pct(m?.avg,2,true),'有效股票等权'],['涨停估算',m?.limit??'—','按常规涨幅上限估算'],['炸板率估算',pct(m?.rate,1),'盘中触板后未封住'],['昨日涨停溢价',pct(m?.premium,2,true),'昨日涨停样本今日均涨幅']]){
  let x=el(f,'div');el(x,'span',k,'muted');el(x,'b',v);el(x,'small',desc)
 }
 let sec=clear('sectors');
 for(const g of m?.sectors||[]){
  let line=el(sec,'div',null,'data'),label=el(line,'div');el(label,'b',g.name);el(label,'small',g.n+' 只 · '+pct(g.up,1)+' 上涨');
  bar(el(line,'div',null,'meter'),g.up,g.strong?'#077c6b':'#91b6b5');el(line,'span',pct(g.change,2,true),color(g.change));el(line,'span',num(g.lead*100)+'pp')
 }
 if(!sec.children.length)el(sec,'div','行业样本尚未齐备。','empty');
 topicView(data);
 const watch=clear('watch');
 if(a?.status==='observe'&&w&&m&&data.stage==='收盘'&&a.day===data.close_day&&/^\d{6}$/.test(w.code)){
  el(watch,'h2',w.name+'　'+w.code);el(watch,'p',(w.model==='low'?'抗跌低波':'平台回踩')+'　/　'+w.sector,'session');
  el(watch,'p',w.reason,'note');el(watch,'p','观察至 '+a.until+' 开盘。'+a.reason,'note')
 }else{el(watch,'h2','暂无新增观察股');el(watch,'p',a?.reason||'数据未核实，暂停选股。','note')}
 const scan=data?.scan;
 put('steps',scan?'条件初筛 '+scan.pool+' 只　·　有效日线 '+scan.checked+' 只　·　正式候选 0 只':'每日最多一只模拟观察，未通过前瞻验证不列为正式候选。');
 const paper=clear('paper'),p=a?.paper;
 put('since',p?'启动于 '+p.since:'未同步');
 numbers(el(paper,'div',null,'metrics'),[['已平仓',p?.n??'—'],['净额 / 元',num(p?.net)],['最大回撤',pct(p?.dd)]]);
 if(p){
  el(paper,'p',p.stop||('模拟持有 '+p.holding+' 只，已盈利 '+p.wins+' 笔。未接入实盘。'),'note');
  pairs(paper,p.last.map(r=>[r.code,r.exit+' · '+r.days+' 日 · '+num(r.net)+' 元']))
 }
}
let requestNo=0;
async function load(){
 if(active)return;active=true;by('refresh').disabled=true;clearTimeout(timer);let delay=60000;
 try{
  const controller=new AbortController(),tid=setTimeout(()=>controller.abort(),24000);
  let d;try{let r=await fetch('/api/snapshot',{cache:'no-store',redirect:'error',signal:controller.signal});if(!r.ok)throw Error();d=await r.json()}finally{clearTimeout(tid)}
  let age=Date.now()-Date.parse(d.ts.replace(' ','T')+'+08:00');
  const today=new Date(Date.now()+28800000).toISOString().slice(0,10);
  if(d.version!=='2026-12-25.8'||!d.daily||d.ts.slice(0,10)!==today||!(age>=-60000&&age<=720000)||d.market&&d.daily.day!==today||d.stage==='收盘'&&d.close_day!==today)throw Error();
  draw(d);if(d.daily.status==='wait')delay=25000;requestNo=0
 }catch(e){
  draw(null,'数据未核实，暂停选股。行情未就绪或已过期，稍后自动重试。');delay=Math.min(60000,8000*2**Math.min(requestNo++,3))
 }finally{active=false;by('refresh').disabled=false;timer=setTimeout(load,delay)}
}
by('refresh').onclick=load;
setInterval(()=>{if(latest){const d=latest.ts;if(Date.now()-Date.parse(d.replace(' ','T')+'+08:00')>720000||d.slice(0,10)!==new Date(Date.now()+28800000).toISOString().slice(0,10))draw(null,'数据未核实，暂停选股。快照已过期。')}},5000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()});
draw(null);load();
