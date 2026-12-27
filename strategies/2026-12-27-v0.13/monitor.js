// 2026-12-27 · v0.13 · frozen paired results and current market evidence, no orders.
const timeData=/*TIMING13*/;
let group13='all',slip13=5;
function compareTimes() {
  const r=timeData.rows.find(x=>x.group===group13&&x.bp===slip13);
  const left=r.pairedLate,right=r.pairedEarly,tie=r.paired-r.lateBetter-r.earlyBetter;
  put('timingSample',timeData.start+' 至 '+timeData.end+'　·　'+r.total+' 次信号，'+r.paired+' 组可配对');
  const box=empty('returns13');
  for(const [clock,day,t] of [['14:50','信号后第 1 日 · 尾盘',left],['09:45','信号后第 2 日 · 早盘',right]]) {
    const tile=add(box,'div'),row=add(tile,'div',null,'row');
    add(row,'b',clock+'　'+day);
    add(tile,'strong',plus(t.net)+' 元',color(t.net));
    numbers(tile,[['收益率',percent(t.ret,2)],['最大回撤',percent(t.dd,2)],['胜率',percent(t.wr,2)],['盈亏比',format(t.pl)]]);
  }
  const summary=empty('timingSummary');
  add(summary,'b','尾盘较优 '+r.lateBetter+' 组　·　持平 '+tie+' 组　·　早盘较优 '+r.earlyBetter+' 组');
  const split=add(summary,'div',null,'split');
  for(const [n,c] of [[r.lateBetter,'#80e3be'],[tie,'#e1eaed'],[r.earlyBetter,'#85b5f1']]) {
    const mark=add(split,'i');
    mark.style.width=100*n/r.paired+'%';
    mark.style.backgroundColor=c;
  }
  add(summary,'p','尾盘减早盘的净额差合计 '+plus(r.delta)+' 元，中位数 '+plus(r.median)+' 元。剔除最有利于尾盘的一组后，合计变为 '+plus(r.noTopDelta)+' 元。');
  const detail=empty('timingDetail');
  add(detail,'b',left.net<0&&right.net<0?'两种时点在这组样本中均亏损。':'样本较少，结论容易受单笔结果影响。');
  add(detail,'span',' 以上仅比较同一信号在两个时点均可模拟的记录。按各自实际入选范围计算，尾盘 '+r.late.n+' 笔合计 '+plus(r.late.net)+' 元，早盘 '+r.early.n+' 笔合计 '+plus(r.early.net)+' 元。');
}
for(const id of ['timeModel','timeSlip']) {
  const buttons=by(id).querySelectorAll('button');
  buttons.forEach(b=>b.onclick=()=>{
    buttons.forEach(c=>c.setAttribute('aria-pressed',String(c===b)));
    if(id==='timeModel')group13=b.dataset.mode;else slip13=Number(b.dataset.mode);
    compareTimes();
  });
}
compareTimes();

function phase13(today,yesterday) {
  const marks=([b,r,p])=>[Number(b<30)+Number(r>=40)+Number(p<=-1),Number(b>=55)+Number(r<=25)+Number(p>=1)];
  const [weak,strong]=marks(today),[prevWeak,prevStrong]=marks(yesterday);
  if(weak>=2&&prevWeak>=2)return '退潮';
  if(strong>=2&&prevStrong>=2)return '主升';
  if(strong>=2&&today[0]-yesterday[0]>=10-1e-7)return '启动';
  return '分歧';
}
const phaseFields=[];
for(const day of ['前一交易日','当前交易日']) {
  const row=add(by('phaseFields'),'div');
  add(row,'b',day);
  ['上涨占比 %','炸板率 %','昨涨停溢价 %'].forEach((label,i)=>{
    const el=add(add(row,'label',label),'input');
    el.type='number';el.required=true;el.step='any';el.min=i===2?-100:0;el.max=100;
    el.setAttribute('aria-label',day+label);el.placeholder='请输入';phaseFields.push(el);
  });
}
function simulatePhase() {
  const values=phaseFields.map(i=>i.valueAsNumber);
  const valid=phaseFields.every(i=>i.checkValidity()&&finite(i.valueAsNumber));
  const result=valid?phase13(values.slice(3),values.slice(0,3)):'';
  put('phaseResult',result?'试算结果　'+result+(result==='退潮'?'。连续两日偏弱，收盘暂停新增模拟观察。':'。阶段标签不构成交易信号。'):
     '填入两日百分数。上涨占比与炸板率范围 0 至 100，溢价可为负。');
}
by('phaseFields').oninput=simulatePhase;
simulatePhase();

function validLens13(d) {
  const r=d?.analysis?.lens;
  if(!r||d.version!=='2026-12-27.13'||!d.market||d.daily.status==='pause'||d.daily.paper.stop||
     !recent(d)||r.day!==shDay()||!text(r.asof)||!r.asof.startsWith(r.day+'T')||!r.asof.endsWith('+08:00')||
     !Number.isFinite(Date.parse(r.asof))||Date.parse(r.asof)>Date.now()||
     r.closed!==(d.stage==='收盘')||(!r.closed&&(d.stage!=='盘中'||!pulseValid({...r,mode:'live'})))||
     (r.closed&&r.asof.slice(11,16)<'15:35')||!Array.isArray(r.trace)||!r.trace.length||r.trace.length>5||
     !Array.isArray(r.topics)||r.topics.length>2||!text(r.why)||typeof r.gated!=='boolean')return null;
  const last=calendar12.indexOf(r.day);
  if(last<0)return null;
  for(const [i,t] of r.trace.entries()) {
    if(!t||calendar12[last-r.trace.length+1+i]!==t.day||!finite(t.breadth)||t.breadth<0||t.breadth>1||
       t.rate!==null&&(!finite(t.rate)||t.rate<0||t.rate>1)||t.premium!==null&&!finite(t.premium))return null;
  }
  const [a,b]=r.trace.slice().reverse();
  const values=t=>[t.breadth*100,t.rate*100,t.premium*100];
  const phase=a&&b&&[a,b].every(v=>finite(v.premium)&&finite(v.rate))?phase13(values(a),values(b)):'待核实';
  if(phase!==r.phase||r.gated&&(!r.closed||r.phase!=='退潮'||d.daily.status!=='empty'))return null;
  for(const t of r.topics) {
    if(!text(t.name)||!count(t.days)||t.days<1||t.days>r.trace.length||!text(t.label)||
       !count(t.free)||t.free<2||!Array.isArray(t.ladder)||t.ladder.length!==3||!t.ladder.every(count)||
       t.new!==null&&!count(t.new)||t.breadth!==null&&(!finite(t.breadth)||t.breadth<0||t.breadth>1)||
       t.lead!==null&&!finite(t.lead))return null;
    const f=t.flow;
    if(f&&(!r.closed||f.name.trim()!==t.name.trim()||f.day!==r.day||!/^BK\d{4}$/.test(f.code)||
       ![f.net,f.net5].every(finite)||!count(f.positive)||f.positive>5))return null;
    if(t.label==='主线候选'&&!(t.days>=3&&t.new>0&&t.breadth>.5&&t.lead>0&&t.ladder[0]&&
       t.ladder[1]+t.ladder[2]&&f?.net>0&&f.net5>f.net&&f.positive>=3))return null;
  }
  return r;
}
function showMonitor(d) {
  const quick=empty('jump13'),trace=empty('trace13'),main=empty('mainlines'),alerts=empty('leaderChecks'),inline=empty('coreGuard');
  let lens=null;
  try{lens=validLens13(d);}catch{}
  const offline=source.offline;
  const p=d?.version==='2026-12-27.13'&&pulseValid(activePulse)?activePulse:null;
  const guards=Array.isArray(p?.guards)&&p.guards.length<=5?p.guards.filter(g=>g&&code(g.code)&&text(g.name)&&text(g.group)&&
    Array.isArray(g.flags)&&g.flags.every(text)&&['暂未触发','证据不足','转弱观察','失效预警'].includes(g.label)&&
    (g.label!=='失效预警'||new Set(g.flags).size>=2)):[];
  by('cycleCard').hidden=by('signals13').hidden=offline;
  quick.hidden=offline||!d||d.version!=='2026-12-27.13'||!d.market||d.daily.status==='pause';
  const warn=guards.filter(g=>g.label==='失效预警');
  const danger=lens?.phase==='退潮'||warn.length;
  const conflict=warn.find(g=>g.code===d?.daily?.review?.code);
  if(conflict&&p.mode==='live') {
    put('call',conflict.name+' · 失效预警');
    put('why',conflict.flags.join('、')+'。请先复核风险。');
  }
  quick.classList.toggle('caution',!!danger);
  const state=lens?.phase||'待核实';
  const tag=lens?.closed?'收盘':'盘中';
  if(!quick.hidden) {
    add(quick,'b',(lens?tag+'情绪':'市场情绪')+' · '+state+(lens?.gated?'　暂停新增模拟观察':'')+
        (warn.length?'　'+(p.mode==='recap'?'尾盘记录 · ':'')+warn.map(g=>g.name+'失效预警').join('、'):''));
    add(quick,'button','查看依据 →').onclick=()=>navigate('monitor');
  }
  put('cycleTime',lens?tag+' '+lens.asof.slice(11,19):'等待核对');
  put('cyclePhase',state);
  put('cycleNote',lens?lens.why+(lens.gated?' 今晚暂停新增，已有持仓继续核对。':lens.closed?(lens.phase==='退潮'?' 补齐后才识别退潮，已冻结的名单未改写。':' 收盘记录，次日重新观察。'):' 盘中暂定，收盘后确认。'):
    '暂无同步资料。休市、暂停和快照失效时撤下当日判断。');
  for(const r of lens?.trace||[]) {
    const tile=add(trace,'div');
    add(tile,'small',r.day.slice(5));
    const bar=add(tile,'i');
    bar.style.height=Math.max(1,56*r.breadth)+'px';
    add(tile,'b',percent(r.breadth,0));add(tile,'small','上涨');
    add(tile,'small','炸 '+percent(r.rate,0));add(tile,'small','溢 '+percent(r.premium,1,true));
  }
  for(const t of lens?.topics||[]) {
    const box=add(main,'div',null,'check13');
    const head=add(box,'div',null,'row');
    add(head,'b',t.name+' · '+t.days+' 日');add(head,'b',t.label);
    numbers(box,[['首板',t.ladder[0]],['二板',t.ladder[1]],['三板及以上',t.ladder[2]]]);
    add(box,'p','非一字 '+t.free+' 家，新增 '+(t.new??'待核对')+'。昨日涨停股上涨占比 '+percent(t.breadth)+'，相对基准 '+(finite(t.lead)?plus(t.lead*100)+' 个百分点':'待核实')+'。');
    add(box,'p',t.flow?'板块当日估算 '+money(t.flow.net)+'，前四日 '+money(t.flow.net5-t.flow.net)+'，五日中 '+t.flow.positive+' 日为正。':
      '收盘板块资金待核实，不用成交额代替净流入。','note');
  }
  if(!main.children.length)add(main,'p','没有已核实的重点题材。连续观察不足时保留空缺。');
  put('guardTime',p?(p.mode==='recap'?'尾盘回看 ':'盘中 ')+p.asof.slice(11,16):'待核实');
  for(const g of guards) {
    const box=add(alerts,'div',null,'check13');
    add(box,'b',g.name+'　'+g.code+' · '+g.label);
    add(box,'p',g.group+'　'+(g.flags.join('、')||'未发现可确认的风险组合。')+(g.complete?'':'　部分证据不全。'));
    if(g.flags.length)add(inline,'p',(p.mode==='recap'?'尾盘记录　':'')+g.name+' · '+g.label+'　'+g.flags.join('、'),'warn');
  }
  if(!guards.length)add(alerts,'p','暂无可核对的领涨记录。离榜后最多继续跟踪 30 分钟。');
}
