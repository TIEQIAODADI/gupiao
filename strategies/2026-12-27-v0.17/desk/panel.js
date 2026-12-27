function loadReport(){
  if($('comparison').shadowRoot)return;
  const root=$('comparison').attachShadow({mode:'open'});
  root.innerHTML=__CONTENT__;
  { __SCRIPT__ }
}
let expireLong;
function updateDavis(data){
  clearTimeout(expireLong);
  const v=data?.davis, rows=$('longRows'), mode=$('longMode');
  rows.replaceChildren();
  $('longDates').textContent='';
  mode.textContent='数据待核验';
  mode.className='flag warn';
  if(v?.version!=='0.17.1'||v.model!=='vol_heat'||!Array.isArray(v.samples)||v.samples.length!==4){
    rows.textContent='长线快照暂不可用，可查看下方历史回测。';return;
  }
  $('longDates').textContent=v.signal+' 入选 · '+v.entry+' 模拟建仓 · 估值核验至 '+v.through+' · 本金 1.5 万元';
  let seen=0, timeout=Infinity;
  const active=(v.mode==='intraday'&&data.stage==='盘中')||(v.mode==='close'&&data.stage==='收盘');
  rows.innerHTML=v.samples.map(s=>{
    const q=active&&v.day===data.ts.slice(0,10)&&v.quotes?.[s.code];
    const age=q?Date.now()-Date.parse(v.day+'T'+q.time+'+08:00'):NaN;
    let left=180000-age;
    if(q&&v.mode==='intraday'){
      const end=q.time<'12:00:00'?'11:31:00':'15:00:00';
      left=Math.min(left,Date.parse(v.day+'T'+end+'+08:00')-Date.now());
    }
    let quote='当日报价待核验';
    if(q&&Number.isFinite(q.price)&&q.price>0&&Number.isFinite(q.change)&&age>=0&&(v.mode==='close'||left>0)){
      seen++;
      if(v.mode==='intraday')timeout=Math.min(timeout,left);
      quote=num(q.price)+' 元　'+(q.change>0?'+':'')+num(q.change*100)+'% · '+q.time;
    }
    const ratio=Math.min(100,Math.max(0,100*s.mark_pe/s.heat));
    return '<article><div class="line"><b>'+esc(s.name)+'　'+esc(s.code)+'</b>'+flag(s.sector)+'</div>'+
      '<small>入选时行业营收第 '+esc(s.rank)+' · 两年最低 ROE '+num(s.roe)+'% · 模拟 '+esc(s.lots*100)+' 股</small>'+
      stats([['入选估值',num(s.signal_pe)+' 倍'],['9 月末估值',num(s.mark_pe)+' 倍'],['过热阈值',num(s.heat)+' 倍']])+
      '<div class="meter" title="9 月末估值占过热阈值的比例"><i style="width:'+ratio.toFixed(2)+'%"></i></div>'+
      '<small>历史估值达到阈值的 '+num(ratio,1)+'%　·　入选波动率 '+num(s.vol,1)+'%</small>'+
      '<div class="item">'+esc(quote)+'</div></article>';
  }).join('');
  mode.textContent=seen?v.day+' 腾讯'+(v.mode==='close'?'收盘':'盘中')+' '+seen+'/4':(data.stage==='休市'?'休市 · ':'')+'历史样本';
  if(seen)mode.className='flag';
  if(Number.isFinite(timeout))expireLong=setTimeout(()=>updateDavis(data),timeout+5);
}
