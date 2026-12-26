// 2026-12-26 · v0.11 · read-only pulse overlay. No flow status derives from day totals.
let activePulse=null;
const roleKey={leader:'龙头候选',anchor:'中军候选'};
const flowStates={sustained:'估算持续流入',out:'近期转出',weak:'价格未确认',pending:'待第二次核对',
  mixed:'未持续',burst:'流入集中',missing:'待核实',stale:'待核实',revised:'待核实'};

function coreButton(parent) {
  const b=add(parent,'button','查看板块核心 →');
  b.onclick=()=>navigate('core');
}
function pulseSession(hm) {
  return hm>='09:30'&&hm<='11:30'?'am':hm>='13:00'&&hm<'15:00'?'pm':'';
}
function pulseValid(p) {
  if(!p||!text(p.asof)||p.day!==shDay()||p.day!==p.asof.slice(0,10)||!p.asof.endsWith('+08:00')) return false;
  const current=new Date(Date.now()+28800000).toISOString().slice(11,16);
  const sampleTime=p.asof.slice(11,16);
  if(p.mode==='recap') return current>='15:00'&&sampleTime>='14:45'&&sampleTime<'15:00';
  const age=Date.now()-Date.parse(p.asof);
  return p.mode==='live'&&age>=0&&age<=180000&&!!pulseSession(current)&&pulseSession(current)===pulseSession(sampleTime);
}
function checkedPulse(data) {
  if(data?.version!=='2026-12-26.11'||!data.market||data.daily.status==='pause'||data.daily.paper.stop) return null;
  const p=data.analysis?.pulse;
  if(!pulseValid(p)||!Array.isArray(p.groups)||p.groups.length>5||!Array.isArray(p.flows)||
     p.flows.length>11||!Array.isArray(p.cuts)||![0,4].includes(p.cuts.length)||
     !count(p.verified)||!count(p.universe)||!p.universe||p.verified>p.universe) return null;
  if((p.mode==='live')!==(data.stage==='盘中')) return null;
  if((p.flows.length||p.groups.length)&&p.verified<.9*p.universe) return null;
  const keys=new Set();
  for(const g of p.groups) {
    if(!['行业','题材'].includes(g.kind)||!text(g.name)||!count(g.n)||!count(g.total)||g.n>g.total) return null;
    for(const k of Object.keys(roleKey)) {
      const r=g[k];
      if(!r) continue;
      if(p.cuts.length!==4||g.n<10||g.n<.8*g.total||!code(r.code)||!text(r.name)||!finite(r.change)||
        !finite(r.drawdown)||!finite(g.up)||g.up<.6||g.up>1) return null;
      if(k==='leader'&&(!count(r.followers)||r.followers<3||r.peers!==g.n-1||r.followers>r.peers||
        r.followers<.3*r.peers||!finite(r.impulse)||r.impulse<.01)) return null;
      if(k==='anchor'&&(!Array.isArray(r.ranks)||r.ranks.length!==3||r.ranks.some(v=>![1,2,3].includes(v))||
        !finite(r.share)||!finite(r.amount)||r.amount<5e7)) return null;
    }
  }
  for(const f of p.flows) {
    if(!code(f.code)||keys.has(f.code)||!text(f.name)||!Object.hasOwn(flowStates,f.state)||!Array.isArray(f.roles)) return null;
    keys.add(f.code);
    if(f.state==='missing') continue;
    if(!Array.isArray(f.bins)||f.bins.length!==3||!f.bins.every(finite)||!count(f.positive)||f.positive>15||
      ![f.share,f.tail,f.net,f.floor].every(finite)||f.share<0||f.share>1||!text(f.start)||!text(f.end)) return null;
    const minute=Date.parse(p.day+'T'+f.end+':00+08:00');
    const begin=Date.parse(p.day+'T'+f.start+':00+08:00');
    if(!(minute-begin===900000&&Math.floor(Date.parse(p.asof)/60000)*60000-minute===60000&&
      pulseSession(f.start)===pulseSession(f.end))) return null;
    if(f.state==='sustained'&&(f.tail<=0||f.net<=0||f.positive<9||f.share>.5||f.floor<100000||
      f.bins.some(x=>x<f.floor))) return null;
  }
  return p;
}
function pulseBars(parent,values,lab=false) {
  const box=add(parent,'div',null,'flowBins');
  const cap=Math.max(1,...values.map(Math.abs));
  values.forEach((v,i)=>{
    const tile=add(box,'div');
    add(tile,'small',['第一段','第二段','最近 5 分钟'][i]);
    add(tile,'b',lab?plus(v)+' 万元':money(v),color(v));
    meter(add(tile,'div',null,'meter'),Math.abs(v)/cap,v>0?'#ce5d52':'#11876e');
  });
}
function pulseRoleCard(box,g,k,flows) {
  const r=g[k],tile=add(box,'div'),top=add(tile,'div',null,'row');
  add(top,'b',roleKey[k]);
  if(!r) {add(tile,'p','证据不足，暂不指定。');return;}
  const f=flows.find(x=>x.code===r.code);
  add(top,'span',f?flowStates[f.state]:'资金待核实','badge '+(f?.state||'missing'));
  const heading=add(tile,'h3',r.name);
  add(heading,'span',r.code);
  add(tile,'p','当日 '+percent(r.change,2,true)+'　·　从日高回落 '+percent(r.drawdown,2));
  add(tile,'p',k==='leader'?r.start+' 至 '+r.pivot+' 上涨 '+percent(r.impulse,2)+'，随后 '+r.followers+' / '+r.peers+' 只跟随。':
    '三段成交排名 '+r.ranks.join(' / ')+'，合计 '+money(r.amount).replace('+','')+'，占组内 '+percent(r.share)+'。');
}
function displayPulse(d) {
  const home=empty('homeCore'),watch=empty('watchCore'),groups=empty('coreGroups');
  const live=d?.daily?.review;
  if(live?.code&&d.daily.status!=='pause') {
    put('call',live.name+' · '+live.label);
    put('why',live.note);
  }
  const records=empty('flowRecords'),time=empty('coreTime'),flags=empty('pulseFlags');
  let p=null;
  try {p=checkedPulse(d);} catch {p=null;}
  activePulse=p;
  by('core').classList.toggle('offline-core',source.offline);
  const offline=source.offline;
  const limited=d?.daily?.status==='pause';
  const recap=p?.mode==='recap';
  const stale=limited?'风控或行情暂停，已撤下核心名单。':d?.version==='2026-12-25.9'?
    '当前服务仍为 v0.9，未返回分钟核对数据。':'等待有效的盘中快照，休市和数据过期时不沿用旧名单。';
  const total=k=>p.groups.filter(g=>g[k]).length;
  const n=p?.flows.filter(f=>f.state==='sustained').length||0;
  const ready=p?.groups.some(g=>finite(g.up)&&g.n>=10&&g.n>=g.total*.8);
  const evaluated=p?.flows.filter(f=>!['missing','stale','revised','pending'].includes(f.state)).length||0;
  const roles=ready?'龙头候选 '+total('leader')+' 组　·　中军候选 '+total('anchor')+' 组':'核心待核对';
  const flowSummary=evaluated?'估算持续流入 '+n+' 只':'分钟资金待核对';
  const summary=p?roles+'　·　'+flowSummary:'龙头、中军与资金持续性';
  const titleParts=empty('coreTitle');
  for(const part of summary.split('　·　')) add(titleParts,'span',part);
  put('coreMessage',offline?'离线规则预览。下方可试算累计资金的变化，未接入行情或生成个股名单。':
    p?(recap?'尾盘记录，仅回顾当时的判断。':'仅供研究。角色与资金分开判断，未通过的角色留空。'):stale);
  const title=add(home,'div');
  add(title,'b',recap?'尾盘记录 · '+summary:summary);
  add(title,'span',offline?'离线查看识别条件与资金试算。':p?p.message||'展开查看先动、跟随、承接和逐段资金证据。':stale);
  coreButton(home);
  if(!p) {
    add(time,'b',offline?'规则预览':'尚无结果');
    add(time,'span',offline?'不载入实时数据':'仅观察');
    add(records,'p',stale);
    if(d?.daily?.review?.code) add(watch,'p','今日分钟资金待核实。','warn');
    return;
  }
  add(time,'b',(recap?'尾盘 ':'采样 ')+p.asof.slice(11,19));
  add(time,'span','同步行情 '+p.verified+' / '+p.universe);
  if(p.message) add(flags,'div',p.message,'warn');
  if(p.cuts.length) add(flags,'p','行情采样时间　'+p.cuts.join('　·　'));
  if(p.flows.length) add(flags,'p','资金已判读 '+evaluated+' / '+p.flows.length+' 只，缺失或等待复核的标的不记为净流出。','note');
  for(const g of p.groups) {
    const card=add(groups,'article'),row=add(card,'div',null,'row');
    add(row,'h2',g.name+'　·　'+g.kind);
    add(row,'small',g.total?'有效 '+g.n+' / '+g.total+' 只'+(finite(g.up)?'　·　上涨 '+percent(g.up):''):'待核对成分表');
    if(g.leader||g.anchor) {
      const pair=add(card,'div',null,'corePair');
      for(const k of Object.keys(roleKey)) pulseRoleCard(pair,g,k,p.flows);
    }
    const same=g.leader&&g.anchor?.code===g.leader.code;
    add(card,'p',(same?'同一只股票兼任两种角色，按一只统计。':'')+g.note,'note');
  }
  if(!p.flows.length) add(records,'p','目前没有可核对的核心股或昨日观察股，缺失数据不计为零。');
  for(const f of p.flows) {
    const box=add(records,'div',null,'flowRow'),row=add(box,'div',null,'row');
    add(row,'h3',f.name+'　'+f.code);
    add(row,'span',flowStates[f.state],'badge '+f.state);
    add(box,'p',f.roles.join('　/　')+(f.end?'　·　'+f.start+' 至 '+f.end:''),'note');
    if(f.state!=='missing') {
      pulseBars(box,f.bins);
      add(box,'p','正向 '+f.positive+' / 15 分钟　·　最大单分钟占比 '+percent(f.share)+
        '　·　最后两分钟 '+money(f.tail)+'　·　日内累计 '+money(f.net)+'　·　每段门槛 '+money(f.floor).replace('+',''),'note');
    }
    add(box,'p',f.note);
    if(!recap&&f.code===d.daily.review?.code) {
      add(watch,'div','今日盘中资金 · '+flowStates[f.state]+'。'+f.note,f.state==='sustained'?'inset':'warn');
      if(['out','weak','burst'].includes(f.state)) {
        put('call',f.name+' · '+flowStates[f.state]);
        put('why',f.note+' 原复核为“'+live.label+'”，两项需分开判断。');
      }
      coreButton(watch);
    }
  }
  if(d.daily.review?.code&&!watch.children.length) add(watch,'p','该股未进入本轮分钟核对。','note');
}
function expirePulse() {
  if(activePulse&&!pulseValid(activePulse)) displayPulse(latest);
}
by('flowInput').oninput=()=>empty('flowResult');
by('flowInput').onsubmit=event=>{
  event.preventDefault();
  const values=[...document.querySelectorAll('#flowInput input')].map(x=>Number(x.value));
  const out=empty('flowResult');
  if(values.some(x=>!finite(x)||Math.abs(x)>1e10)) {add(out,'p','请核对输入范围。');return;}
  const moves=values.slice(1).map((v,i)=>Math.round((v-values[i])*100)/100);
  pulseBars(out,moves,true);
  const msg=moves.at(-1)<0?'末段出现净流出，即使累计为正也不能判为持续。':
    moves.some(x=>x<=0)?'至少一段没有净流入。':values.at(-1)<=0?'三段为正，日内累计仍未转正。':
    '三段增量为正。仍需逐分钟记录、成交额、同步价格和第二轮核对。';
  add(out,'div',msg,'inset');
};
