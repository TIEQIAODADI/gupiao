// 2026-12-24 v0.6 | TradingDesk manual review
(()=>{
 const el=k=>document.getElementById('d6-'+k);
 const put=(k,value)=>{el(k).textContent=value};
 const add=(p,tag,text)=>{const e=document.createElement(tag);e.textContent=text;p.append(e);return e};
 const amount=n=>Number.isFinite(n)?n.toFixed(2):'—';
 function cells(box,items){
   box.replaceChildren();
   for(const [label,v] of items){let x=add(box,'div',label);add(x,'b',v??'—')}
 }
 let last='',light=null,attempt=0,waiting=false;
 async function refreshLight(){
   if(waiting||typeof fetch!=='function'||Date.now()-attempt<55000||state.data?.daily)return;
   waiting=true;attempt=Date.now();
   try{
     const r=await fetch('/api/snapshot?view=daily',{cache:'no-store',signal:AbortSignal.timeout(30000)});
     const z=r.ok?await r.json():null;
     light=z?.daily?z:null;
   }catch(e){light=null}finally{waiting=false;draw()}
 }
 function draw(){
  if(state.data?.daily)light=null;
  else if(!state.pending)refreshLight();
  const d=state.data?.daily?state.data:light,a=d?.daily;
  const now=Date.now(),local=new Date(now+28800000).toISOString(),today=local.slice(0,10),time=local.slice(11,16);
  const age=t=>now-Date.parse(String(t||'').replace(' ','T')+'+08:00');
  const active=a?.until===today&&time>='09:25';
  const stamp=a?.candidate?.quote_time||'';
  const qage=age(today+' '+stamp.slice(8,10)+':'+stamp.slice(10,12)+':'+stamp.slice(12,14));
  const ok=a?.version==='2026-12-24.6'&&age(d.ts)>=-30000&&age(d.ts)<=(active?180000:720000)&&
     (!a.until||today<a.until||today===a.until&&time<'15:00')&&
     (!active||a.status!=='review'||(stamp.slice(0,8)===today.replaceAll('-','')&&qage>=0&&qage<=180000));
  const key=JSON.stringify([a,ok]);if(last===key)return;last=key;
  const p=ok?a.paper:null;
  const c=ok&&a.status==='review'&&p?.eligible&&a.candidate;
  const shown=c||ok&&a.status==='observe'&&a.watch;
  const names={empty:'今日无候选',wait:'等待数据核对',pause:'暂停新增候选',observe:'仅模拟观察',review:'有 1 只待复核'};
  put('date',ok&&a.day?a.day.slice(5)+' 收盘 → '+a.until.slice(5)+' 复核':'收盘后 15:40 起扫描');
  put('head',ok&&(!a.candidate||c)?names[a.status]||'等待核对':'等待最新快照');
  put('why',ok?a.reason:'行情未就绪或已过期，旧候选已隐藏。');
  const box=el('detail');box.replaceChildren();box.hidden=true;
  if(shown&&/^\d{6}$/.test(shown.code)&&shown.name){
    box.hidden=false;
    const button=add(box,'button',shown.name+'  '+shown.code+' ↗');
    button.onclick=()=>openDetail(shown.code,true);
    add(box,'span','　'+shown.sector);
    if(c){
      const grid=add(box,'div','');grid.className='d6-metrics';
      cells(grid,[['限价上限',amount(c.limit)],['数量上限',c.shares+' 股'],['止损参考',amount(c.stop)],['止盈参考',amount(c.target)]]);
      add(box,'div','按限价估算含费占用 '+amount(c.cost)+' 元，计划损失 '+amount(c.loss)+' 元。实际按成交价重算，跳空可能超出。');
      add(box,'div',a.until+' 当日未成交作废。不开自动委托。');
    }else add(box,'div','该标的仅作模拟记录，暂未通过验证。');
  }else if(ok&&a.position){
    box.hidden=false;add(box,'div','模拟持仓 '+a.position.code+' · 第 '+a.position.age+' 个交易日'+(a.position.pending?' · 等待可卖日':''));
  }
  cells(el('funnel'),[['扫描股票',ok?a.universe:null],['行业',ok?a.industries:null],['新强势行业',ok?a.fresh:null],['待复核',ok?(c?1:0):null]]);
  const n=p?.closed||0;
  el('track').setAttribute('aria-valuenow',Math.min(n,20));el('track').firstElementChild.style.width=Math.min(n*5,100)+'%';
  put('gate',!p?'待更新':n+' 笔平仓 · '+(p.eligible?'验证达标':'未通过'));
  cells(el('proof'),[['净损益 / 元',amount(p?.net)],['双倍滑点 / 元',amount(p?.stress)],['最大回撤',p?amount(p.dd)+'%':'—']]);
  put('note',!p?'暂无有效统计。':n<20?'还需至少 '+(20-n)+' 笔模拟平仓。样本不足时不提供入场价。':p.eligible?'已满足历史验证条件，未来仍可能亏损。':'未满足全部条件，暂停候选。');
  const checks=el('checks'),events=el('events');checks.replaceChildren();events.replaceChildren();
  if(p){
   const labels=['平仓至少 20 笔','扣费胜率高于 50%','盈利总额至少为亏损总额的 1.2 倍','双倍滑点净额为正','剔除最大盈利后仍为正','回撤低于 5% 且记录正常'];
   labels.forEach((text,i)=>{let e=add(checks,'div',(p.checks[i]?'✓ ':'· ')+text);if(p.checks[i])e.className='ok'});
   add(events,'div','自 '+p.start+' 收盘起 · 盈利 '+p.wins+' 笔 · 剔除最佳一笔后 '+amount(p.minus_best)+' 元');
   for(const msg of p.events)add(events,'div',msg);
  }
 }
 draw();document.addEventListener('deskupdate',draw);setInterval(draw,10000);
})();
