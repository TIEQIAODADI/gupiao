// 2026-12-25 v0.7. Read only the existing market snapshot.
(()=>{
 const el=id=>document.getElementById('b7'+id);
 const put=(id,t)=>el(id).textContent=t;
 const add=(p,k,t)=>{const x=document.createElement(k);if(t!=null)x.textContent=t;p.append(x);return x};
 const tabs=document.querySelectorAll('nav.tabs button');
 function show(tab){
  document.body.toggleAttribute('data-brief',tab==='brief');
  document.getElementById('view-brief').hidden=tab!=='brief';
  tabs.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.tab===tab)));
 }
 tabs.forEach(b=>b.addEventListener('click',()=>show(b.dataset.tab)));
 show('brief');
 let filter=false,last='',old;
 const buttons=el('mode').querySelectorAll('button');
 buttons.forEach((b,i)=>b.onclick=()=>{filter=!!i;buttons.forEach(a=>a.setAttribute('aria-pressed',String(a===b)));draw()});
 function draw(){
  const now=Date.now(),today=new Date(now+28800000).toISOString().slice(0,10);
  const d=typeof state!=='undefined'?state.data:null,s=d?.sentiment;
  const stamp=String(d?.ts||''),age=now-Date.parse(stamp.replace(' ','T')+'+08:00');
  const close=stamp.slice(11,16)>='15:00'&&d?.state!=='盘中';
  const ok=s?.date===today&&stamp.slice(0,10)===today&&age>=-30000&&age<=720000&&
    Number.isInteger(s.zt_count)&&s.zt_count>=0&&Array.isArray(s.sectors)&&
    s.sectors.every(g=>typeof g?.sector==='string'&&Array.isArray(g.stocks)&&g.stocks.length===g.count&&
      g.stocks.every(x=>typeof x?.name==='string'&&typeof x.one_word==='boolean'))&&
    s.sectors.reduce((n,g)=>n+g.count,0)===s.zt_count;
  const key=[ok,filter,today].join('/');
  if(last===key&&d===old)return;last=key;old=d;
  const box=el('list'),stats=el('stats');box.replaceChildren();stats.replaceChildren();
  put('clock',ok?stamp+'　上海时间':'等待有效行情');
  put('flag',!ok?'暂停更新':close?'收盘观察':'盘中观察');
  put('title',ok?'市场情绪 · '+(s.state||'待核对'):'数据未核实，暂停选股');
  put('note',!ok?'快照缺失、过期或题材统计不一致，已隐藏旧榜单。':(close?'收盘数据仍须核对。':'尚未收盘，题材排名随行情变化。')+' 本页不生成正式个股候选。');
  put('lead','暂不指定题材');put('reason','等待数据完整且至少两只非一字涨停相互印证。');
  if(!ok)return;
  for(const [k,v] of [['涨停家数',s.zt_count],['最高连板',Number.isInteger(s.max_lbc)?s.max_lbc+' 板':'—'],['昨日涨停溢价',Number.isFinite(s.premium)?(s.premium*100).toFixed(2)+'%':'—']]){
   add(add(stats,'div',k),'b',v)
  }
  const all=s.sectors.map(g=>({label:g.sector,rows:g.stocks.filter(x=>!filter||!x.one_word),free:g.stocks.filter(x=>!x.one_word).length}));
  const groups=all.filter(g=>g.rows.length).sort((a,b)=>b.rows.length-a.rows.length||b.free-a.free);
  const total=groups.reduce((n,g)=>n+g.rows.length,0);
  const strong=groups.filter(g=>g.free>=2).slice(0,2);
  if(strong.length){
   put('lead',strong.map(g=>g.label).join(' · '));
   put('reason',strong.map(g=>g.label+'有 '+g.free+' 只非一字涨停').join('，')+'。先看板块能否扩散，强度不能直接当作胜率。')
  }
  if(!total)add(box,'p','该范围暂无涨停记录。');
  groups.slice(0,6).forEach((g,i)=>{
   const det=add(box,'details'),row=add(det,'summary');row.className='b7row';
   add(row,'em',String(i+1).padStart(2,'0'));add(row,'b',g.label);
   add(add(row,'span'),'i').style.width=g.rows.length/total*100+'%';
   add(row,'strong',g.rows.length+' 家');
   add(det,'p','占比 '+(100*g.rows.length/total).toFixed(1)+'%　'+g.rows.map(x=>x.name+(x.one_word?'（一字）':'')).join('、'));
  });
 }
 draw();setInterval(draw,2500);document.addEventListener('visibilitychange',draw);
})();
