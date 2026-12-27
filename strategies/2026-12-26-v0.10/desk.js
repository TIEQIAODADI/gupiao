// 2026-12-26 · UI v0.10. Sources: v0.9 snapshot and frozen v0.8/v0.9 CSVs.
'use strict';
const by = id => document.getElementById(id);
const put = (id,text) => by(id).textContent = text;
const empty = id => { const node=by(id); node.replaceChildren(); return node; };
const finite = Number.isFinite;
const format = (v,dp=2,sign=false) => finite(v) ? (sign && v>0?'+':'')+v.toFixed(dp).replace('-', '−') : '—';
const percent = (v,dp=1,signed=false) => finite(v)?format(100*v,dp,signed)+'%':'—';
const plus = v => format(v,2,true);
const color = v => v>0?'plus':v<0?'minus':'';
const money = n => !finite(n)?'—':Math.abs(n)>=1e8?plus(n/1e8)+'亿':Math.abs(n)>=1e4?plus(n/1e4)+'万':plus(n)+'元';
const text = v => typeof v==='string' && v.trim().length>0;
const code = v => typeof v==='string' && /^\d{6}$/.test(v);
const count = v => Number.isInteger(v) && v>=0;
const shDay = () => new Date(Date.now()+28800000).toISOString().slice(0,10);
function add(parent,tag,value,cls) {
  const node=document.createElement(tag);
  if(value!=null) node.textContent=value;
  if(cls) node.className=cls;
  parent.append(node);
  return node;
}
function pair(box,title,value) {
  const row=add(box,'div',null,'item');
  add(row,'b',title);
  add(row,'span',value);
}
function numbers(box,entries) {
  const row=add(box,'div',null,'metrics');
  for(const [title,value,cls] of entries) {
    const field=add(row,'div');
    add(field,'span',title);
    add(field,'b',value??'—',cls);
  }
}
function meter(box,ratio,tint) {
  const bar=add(box,'i');
  bar.style.width=Math.min(100,Math.max(0,ratio*100))+'%';
  bar.style.background=tint;
}
function segment(selector,change) {
  const buttons=[...document.querySelectorAll(selector+' button')];
  buttons.forEach((b,i)=>b.onclick=()=>{
    buttons.forEach(t=>t.setAttribute('aria-pressed',String(b===t)));
    change(b.dataset.val,i);
  });
}

let page,latest=null,period='test',bp='5',free=true,funds=false;
const models={
  platform:['平台回踩','强势行业内，两日前放量突破 20 日平台，随后回踩未破，回踩日量低于突破日的 80%。'],
  low:['抗跌低波','上涨占比低于 15%，当日下跌不足 2%，近 20 日上涨。优先选择 20 日波动率最低的股票。'],
  first:['缩量首回调','已停用。强势行业中前期走强、当日缩量回踩十日线并收在均线上方或线上。']
};
const periods={test:'留出期',train:'开发期',full:'全区间'};
const sample=(model,s=bp)=>source.stats.find(r=>r.period===period&&r.group===model&&r.bp===s);
function subtitle() {
  if(page==='test') {
    const s=sample('platform');
    put('day','v0.8 历史模拟　·　'+s.start+' 至 '+s.end);
  } else {
    put('day',latest?latest.ts.slice(0,10)+'　·　上海时间'+(latest.daily.until?'　·　下一交易日 '+latest.daily.until:''):
      source.offline?'离线评审　·　未接入当日快照':'上海时间　·　等待有效快照');
  }
}
const tabs=[...document.querySelectorAll('nav button')];
function navigate(key) {
  page=key;
  for(const t of tabs) {
    const active=t.dataset.tab===page;
    by(t.dataset.tab).hidden=!active;
    t.setAttribute('aria-current',String(active));
    if(active) put('heading',t.textContent);
  }
  by('controls').hidden=key!=='test';
  subtitle();
  window.scrollTo(0,0);
}
tabs.forEach(t=>t.onclick=()=>navigate(t.dataset.tab));
document.querySelector('[data-go]').onclick=()=>navigate('list');

function studies() {
  const chart=empty('bars'),table=empty('studies');
  const rows=Object.keys(models).map(k=>sample(k));
  const peak=Math.max(1,...rows.flatMap(r=>[Math.abs(+r.net),Math.abs(+r.ex_best)]));
  const fields=['策略','盈利 / 总笔数','胜率','净额 / 元','收益率','最大回撤','盈亏比','去最佳 / 元'];
  const head=add(table,'div',null,'studyHead');
  fields.forEach(name=>add(head,'span',name));
  for(const r of rows) {
    const [name,description]=models[r.group], net=+r.net, less=+r.ex_best;
    const group=add(chart,'div',null,'barRow');
    add(group,'b',name);
    const track=add(group,'div',null,'track'),values=add(group,'div',null,'barValue');
    for(const v of [net,less]) {
      const mark=add(track,'i');
      const size=Math.abs(v)/peak*49;
      mark.style.width=size+'%';
      mark.style.left=(v<0?50-size:50)+'%';
    }
    add(values,'span',plus(net));
    add(values,'small',plus(less));
    const line=add(table,'div',null,'studyRow');
    const action=add(line,'button',name);
    const data=[r.wins+' / '+r.n,format(+r.win_pct)+'%',plus(net),plus(+r.ret_pct)+'%',format(+r.dd_pct)+'%',format(+r.ratio),plus(less)];
    data.forEach((v,i)=>{
      const cell=add(line,'div');
      add(cell,'small',fields[i+1]);
      add(cell,'strong',v,[2,3].includes(i)?color(net):i===6?color(less):'');
    });
    const stress=sample(r.group,'10');
    const info=add(table,'p',description+' 单边滑点万 10 时，本区间模拟净额 '+plus(+stress.net)+' 元。当前情景最差一笔 '+plus(+r.worst)+' 元。','studyInfo');
    info.hidden=true;
    info.id='info-'+r.group;
    action.setAttribute('aria-controls',info.id);
    action.setAttribute('aria-expanded','false');
    action.onclick=()=>{info.hidden=!info.hidden;action.setAttribute('aria-expanded',String(!info.hidden));};
  }
  const turn=rows.filter(r=>+r.net>0&&+r.ex_best<0).map(r=>models[r.group][0]);
  put('sensitivity',turn.length?turn.join('、')+'剔除最佳一笔后由盈转亏。':'中线为零。剔除最佳一笔只改变净额统计，未重新分配后续仓位。');
  put('scenario',periods[period]+'　·　单边滑点万 '+bp);
  subtitle();
}
segment('#period',value=>{period=value;studies();});
segment('#slip',value=>{bp=value;studies();});
function gaps() {
  const data=source.gaps.filter(r=>r.period==='test');
  const total=key=>data.reduce((n,r)=>n+Number(r[key]),0);
  const outside=total('below_minus3')+total('above_plus1');
  numbers(empty('gaps'),[['可比信号',total('pairs')],['超出区间',outside],['区间外占比',percent(outside/total('pairs'))]]);
  pair(by('gaps'),'开盘区间','前收 −3% 至 +1%，其中低于下限 '+total('below_minus3')+' 次，高于上限 '+total('above_plus1')+' 次。');
  for(const r of data) pair(by('gaps'),models[r.group][0],r.pairs+' 次可比，最大低开 '+format(+r.min_pct)+'%。');
}

function marketPath(v,leader) {
  if(!finite(v)) return '等待完整行情';
  if(v<.15) return '普跌 · 观察抗跌低波';
  if(v<.45) return '市场分化 · 暂不新增';
  return leader?'强势行业 · 观察平台回踩':'等待强势行业';
}
function lab() {
  const x=Number(by('breadth').value),leader=by('strong').checked;
  put('value',x+'%');
  const box=empty('route');
  add(box,'b',marketPath(x/100,leader));
  add(box,'p',x<15?models.low[1]:x<45?'上涨占比达到 15% 但低于 45%，两组筛选都暂停。':leader?models.platform[1]:'上涨占比达标，仍缺少符合条件的强势行业。');
}
by('breadth').oninput=by('strong').onchange=lab;
by('calc').oninput=()=>empty('cost');
by('calc').onsubmit=event=>{
  event.preventDefault();
  const price=+by('price').value,budget=+by('loss').value,box=empty('cost');
  if(!(price>=.01&&price<=9999&&budget>0&&budget<=150)) return;
  const stop=Math.floor(price*96+1e-7)/100,take=Math.ceil(price*105-1e-7)/100;
  const total=(p,n,sell=false)=>{
    const value=p*n*(sell?0.9995:1.0005);
    const fees=Math.max(5,value*.00025)+value*(sell?0.00051:0.00001);
    return sell?value-fees:value+fees;
  };
  let n=Math.floor(3000/price/100)*100;
  while(n>0&&(total(price,n)>3000||total(price,n)-total(stop,n,true)>budget)) n-=100;
  if(n===0||stop<=0) {add(box,'div','按当前预算不足一手。','warn');return;}
  const cost=total(price,n),shock=cost-total(price*.92,n,true);
  pair(box,'模拟上限',n+' 股，含费成本 '+format(cost)+' 元');
  pair(box,'止损 / 止盈',format(stop)+' / '+format(take)+' 元');
  pair(box,'计划损失',format(cost-total(stop,n,true))+' 元');
  add(box,'p','假设低开 8% 退出，损失约 '+format(shock)+' 元。'+(shock>budget?'超出预算 '+format(shock-budget)+' 元。':''),shock>budget?'warn':'inset');
};

function topics() {
  const box=empty('topics'),evidence=empty('evidence');
  const rows=[...(latest?.topics||[])].filter(t=>(free?t.free:t.n)>0).sort((a,b)=>free?b.free-a.free:b.n-a.n);
  const focus=(latest?.topics||[]).filter(t=>t.free>=2).slice(0,2);
  put('focus',focus.length?'重点核对 '+focus.map(r=>r.name).join('、')+'。':rows.length?'至少两家非一字涨停才列入重点。':'暂无可核对的题材分组。');
  for(const t of rows.slice(0,5)) {
    const d=add(box,'details',null,'topic'),s=add(d,'summary');
    add(s,'b',t.name);add(s,'span',(free?t.free:t.n)+' 家');
    add(d,'p','共 '+t.n+' 家，非一字 '+t.free+' 家，最高 '+t.height+' 板。样本名称为 '+t.names.join('、')+'。');
  }
  for(const t of focus) pair(evidence,t.name,t.free+' 家非一字涨停，最高 '+t.height+' 板。下一交易日核对新增涨停和昨日样本表现。');
  for(const g of latest?.market?.sectors||[]) {
    if(latest.market.top.includes(g.name)) pair(evidence,g.name,'上涨占比 '+percent(g.up)+'，领先样本均值 '+format(g.lead*100)+' 个百分点。');
  }
  if(!evidence.children.length) add(evidence,'p','暂无可核对的重点题材或入选行业。');
  add(evidence,'p','题材复核需要昨日涨停样本至少覆盖 80% 且不少于两只。其中须过半上涨，样本均涨幅还须跑赢基准。结论仅适用于这些样本。','note');
}
segment('.links',(_,i)=>{free=!i;topics();});

function finance() {
  const box=empty('finance9'),z=latest?.analysis;
  const lines=(funds?z?.funds:z?.turnover)||[];
  const max=Math.max(1,...lines.map(r=>funds?Math.abs(r.net):r.amount));
  let summary='等待可用快照。';
  if(latest?.market) {
    if(funds) summary=latest.stage!=='收盘'?'仅收盘后核对资金估算。':lines.length?'已核对 '+lines.length+' / '+z.board_count+' 个固定板块，按当日估算净额排序。':'同日资金数据不足，不按零处理。';
    else summary=lines.length?'按成交额排序，右侧显示成交额与上涨股成交额占比。':'行业成交数据不足。';
  }
  put('summary9',summary);
  for(const r of lines) {
    const row=add(box,'div',null,'data'),label=add(row,'div');
    add(label,'b',r.name);
    add(label,'small',funds?'五日 '+money(r.net5):r.n+' 只 · '+percent(r.change,2,true));
    meter(add(row,'div',null,'meter'),(funds?Math.abs(r.net):r.amount)/max,funds?(r.net>0?'#c95750':'#15967e'):'#527e91');
    add(row,'span',funds?money(r.net):format(r.amount/1e8,1)+'亿',funds?color(r.net):'');
    add(row,'span',funds?format(r.ratio,1)+'%':percent(r.share));
  }
  put('source9',funds?'东方财富 · 右侧为当日大单及超大单估算净额和占比。仅覆盖所列板块，不能验证盘中持续流入。':'腾讯行情 · 只统计至少 10 只的行业，列成交额前六。成交活跃无法说明资金净流入。');
}
segment('.links9',(_,i)=>{funds=!!i;finance();});

function market(data) {
  const m=data?.market,a=data?.daily,live=a?.review;
  const stop=a?.status==='pause'||a?.paper?.stop;
  let title=marketPath(m?.breadth,!!m?.top?.length),desc=a?.reason;
  if(!m) title=['休市','盘前'].includes(data?.stage)?data.stage:source.offline?'离线查看筛选逻辑':'等待完整行情';
  if(a?.status==='empty') title='收盘筛选 · 无新增观察股';
  if(live) {title=(live.code?live.name+' · ':'')+live.label;desc=live.note;}
  if(a?.watch) {
    const f=data.analysis?.stock;
    title=a.watch.name+' · '+models[a.watch.model][0];
    const caution=f&&f.net>0&&f.net5>0&&(f.net5<=f.net||f.positive<3);
    desc=a.watch.reason+' '+(caution?'五日累计可能由单日拉动，请核对明细。':(a.assessment?.label||'资金待核实')+'，仅供模拟。');
  }
  if(stop) {title='暂停新增观察';desc=a.paper?.stop||a.reason;}
  put('phase',(data?.stage||'未连接')+'　/　'+(m?'沪深固定样本':'暂无行情'));
  put('call',title);
  put('why',desc||(source.offline?'本页不载入实时股票。可在下方试算市场条件，或前往策略评审查看历史样本。':'未取得有效快照，已撤下观察名单。'));
  put('coverage',m?'有效 '+m.n+' / '+m.total+' 只':'暂无样本');
  put('up',percent(m?.breadth));
  const dist=empty('dist');
  if(m) {meter(dist,m.breadth,'#d35d55');meter(dist,m.flat/m.n,'#c7d2d6');meter(dist,m.fall/m.n,'#15967e');}
  numbers(empty('counts'),[['上涨',m?.rise,'plus'],['平盘',m?.flat],['下跌',m?.fall,'minus']]);
  const tick=empty('ticker');
  for(const i of data?.indices||[]) add(add(tick,'div',i.name+' ETF'),'b',percent(i.d,2,true),color(i.d));
  const flow=empty('flow');
  for(const [label,val,note] of [
    ['样本均涨幅',percent(m?.avg,2,true),'有效股票等权'],['涨停估算',m?.limit??'—','按常规涨幅上限估算'],
    ['炸板率估算',percent(m?.rate),'触板后未封住'],['昨日涨停溢价',percent(m?.premium,2,true),'昨涨停样本今日均涨幅']
  ]) {
    const row=add(flow,'div');
    add(row,'span',label);add(row,'b',val);add(row,'small',note);
  }
  const sec=empty('sectors');
  for(const g of m?.sectors||[]) {
    const row=add(sec,'div',null,'data'),label=add(row,'div');
    add(label,'b',g.name);add(label,'small',g.n+' 只 · '+percent(g.up)+' 上涨');
    meter(add(row,'div',null,'meter'),g.up,m.top.includes(g.name)?'#097362':'#98b8be');
    add(row,'span',percent(g.change,2,true),color(g.change));
    add(row,'span','超额 '+format(g.lead*100,2,true)+' 个百分点');
  }
  if(!sec.children.length) add(sec,'p','缺少已核对的行业样本。');
  topics();finance();
}

function observation(data) {
  const a=data?.daily,watch=empty('watch'),verdict=empty('verdict'),s=data?.scan;
  const w=a?.watch,f=data?.analysis?.stock,r=a?.review;
  if(w) {
    add(watch,'h3',w.name+'　'+w.code);
    add(watch,'p',models[w.model][0]+'　/　'+w.sector);
    add(watch,'p',w.reason);
    add(watch,'p','复核日 '+a.until+'。开盘相对前收低于 −3% 或高于 +1% 时取消观察。','note');
    if(f) {
      const prior=Math.round((f.net5-f.net)*100)/100;
      const box=add(verdict,'div',null,'inset');
      add(box,'b','收盘资金 · '+(a.assessment?.label||'待核实'));
      if(a.assessment?.note) add(box,'p',a.assessment.note);
      numbers(verdict,[['当日',money(f.net),color(f.net)],['前四日合计',money(prior),color(prior)],['近五日合计',money(f.net5),color(f.net5)]]);
      const weak=f.net>0&&f.net5>0&&(prior<=0||f.positive<3);
      add(verdict,'div','近五日净流入 '+f.positive+' 天。'+(weak?'两项为正仍可能由单日拉动。':'')+'五日累计包含当日，无法证明盘中流入持续。',weak?'warn':'inset');
      add(verdict,'p','东方财富 · '+f.day+' 收盘大单及超大单估算。','note');
    } else add(verdict,'div','资金待核实。仅保留形态观察。','warn');
  } else if(r) {
    add(watch,'h3',r.code?r.name+'　'+r.code:'昨日观察复核');
    add(verdict,'div',r.label+(r.stamp?' · '+r.stamp:'')+'　'+r.note,r.label==='延续观察'?'inset':'warn');
    if(r.code) add(verdict,'p','盘中判断使用价格和上一交易日的资金记录，未验证今日盘中净流入。','note');
    for(const t of r.topics||[]) pair(verdict,t.name,t.label+'。'+t.note);
  } else {
    add(watch,'h3',a?.status==='empty'?'收盘筛选无新增':a?.status==='pause'?'暂停观察':'暂无可核对的名单');
    add(watch,'p',a?.reason||(source.offline?'离线报告不提供当日股票。':'等待当日有效快照。'));
  }
  put('steps',s?'条件初筛 '+s.pool+' 只，日线核验 '+s.checked+' 只。每天最多新增一只模拟观察股。':'当前仅模拟，复核标签未独立回测。');
  const paper=empty('paper'),p=a?.paper;
  put('since',p?'启动于 '+p.since:'未同步');
  if(!p) {add(paper,'p','未接入本次模拟记录。');return;}
  numbers(paper,[['已平仓',p.n],['已实现净额 / 元',format(p.net)],['收盘最大回撤',percent(p.dd,2)]]);
  add(paper,'p',p.stop||'模拟持有 '+p.holding+' 只，已盈利 '+p.wins+' 笔。',p.stop?'warn':'note');
  for(const x of p.last) pair(paper,x.code,x.exit+' · '+x.days+' 个交易日 · '+plus(x.net)+' 元'+(x.days>5?' · 超过计划期限':''));
}

// Never render an old watch through secondary areas such as the hero or the funds tab.
function recent(d) {
  if(!/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(d?.ts)) return false;
  const age=Date.now()-Date.parse(d.ts.replace(' ','T')+'+08:00');
  return d.ts.slice(0,10)===shDay()&&age>=-30000&&age<=720000;
}
function validated(d) {
  const a=d?.daily,m=d?.market,today=shDay();
  if(!recent(d)||d.version!=='2026-12-25.9'||!a||a.version&&a.version!==d.version||
    !['observe','empty','pause','wait'].includes(a.status)||!a.paper||!Array.isArray(a.paper.last)||
    !['收盘','盘中','待收盘核验','盘前','休市','待核对'].includes(d.stage)) throw Error();
  const close=d.stage==='收盘',p=a.paper;
  if(close&&d.close_day!==today||m&&a.day!==today||p.eligible||a.candidate) throw Error();
  if(![p.n,p.holding,p.wins].every(count)||p.wins>p.n||!finite(p.net)||!finite(p.dd)||p.dd<0) throw Error();
  if(!m) {
    if(!['wait','pause'].includes(a.status)||a.watch||a.review||close||d.stage==='盘中') throw Error();
    d.analysis=null;d.topics=[];d.indices=[];d.scan=null;
    return d;
  }
  if(!['收盘','盘中','待收盘核验'].includes(d.stage)) throw Error();
  if(![m.n,m.total,m.rise,m.flat,m.fall].every(count)||!m.n||m.n>m.total||m.n<.94*m.total||
     m.rise+m.flat+m.fall!==m.n||!finite(m.breadth)||Math.abs(m.rise/m.n-m.breadth)>.0005||
     !Array.isArray(m.top)||!Array.isArray(m.sectors)||!Array.isArray(d.indices)||!Array.isArray(d.topics)) throw Error();
  if(!d.indices.some(x=>x&&(x.code==='510300'||!x.code&&x.name==='沪深300')&&finite(x.d))) throw Error();
  if(d.scan&&(!count(d.scan.checked)||!count(d.scan.pool)||d.scan.checked>d.scan.pool||
    d.scan.pool>120||a.status==='observe'&&(!d.scan.pool||d.scan.checked<.9*d.scan.pool))) throw Error();
  const w=a.watch,r=a.review;
  if(a.status==='observe'&&(!close||!w||!code(w.code)||!text(w.name)||!['low','platform'].includes(w.model)||
     !text(w.reason)||!text(w.sector)||!/^\d{4}-\d\d-\d\d$/.test(a.until)||a.until<=today)) throw Error();
  if(a.status!=='observe'&&w||a.status==='empty'&&!close) throw Error();
  if(w&&(w.model==='low'?m.breadth>=.15:m.breadth<.45||!m.top.includes(w.sector))) throw Error();
  if(r&&(!['盘中','待收盘核验'].includes(d.stage)||a.status!=='wait'||!text(r.label)||!text(r.note)||
     r.code&&(!code(r.code)||!text(r.name)||d.stage!=='盘中'||r.prior&&r.prior>=today))) throw Error();
  if(p.stop||p.dd>=.05||p.last.length>=3&&p.last.slice(0,3).every(x=>x.net<0)) {
    a.status='pause';a.reason=p.stop||'模拟风控已触发，暂停新增。';
    a.watch=a.review=a.assessment=null;
  }
  const z=d.analysis;
  if(z) {
    const f=z.stock;
    if(!close||!a.watch||!f||f.day!==today||f.code!==w.code||![f.net,f.net5].every(finite)||
        !count(f.positive)||f.positive>5||f.net>0&&f.positive===0||f.net<0&&f.positive===5) {
      z.stock=null;a.assessment=null;
    } else if(a.assessment?.label==='重点复核'&&!(f.net>0&&f.net5>0)) {
      a.assessment=null;
    }
    z.funds=close&&Array.isArray(z.funds)&&count(z.board_count)&&z.funds.length<=z.board_count?
      z.funds.filter(t=>t&&text(t.name)&&(!t.day||t.day===today)&&[t.net,t.net5,t.ratio].every(finite)):[];
    z.turnover=Array.isArray(z.turnover)?z.turnover.filter(t=>t&&text(t.name)&&t.n>=10&&
      [t.amount,t.share,t.change].every(finite)&&t.amount>0&&t.share>=0&&t.share<=1):[];
  } else a.assessment=null;
  return d;
}
function paint(d,error='') {
  latest=d;
  const reason=error||(d?.daily.status==='pause'?d.daily.reason:'');
  by('alert').hidden=!reason;
  put('alert',reason);
  by('stamp').classList.toggle('ok',!!d&&!reason);
  put('stamp',source.offline?'离线评审版':d?'更新 '+d.ts.slice(11):'未连接');
  subtitle();market(d);observation(d);
}
function expire() {
  if(latest&&!recent(latest)) paint(null,'快照已过期，暂停选股。');
}
let running=false,timer,attempt=0;
async function refresh() {
  if(running||source.offline) return;
  expire();
  running=true;
  by('refresh').disabled=true;
  clearTimeout(timer);
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),24000);
  let delay=60000,issue='未能取得快照';
  try {
    const response=await fetch('/api/snapshot',{cache:'no-store',redirect:'error',signal:controller.signal});
    if(!response.ok) {issue='快照接口返回 '+response.status;throw Error();}
    issue='快照过期、版本不符或字段异常';
    const d=validated(await response.json());
    paint(d);
    attempt=0;
    if(d.daily.status==='wait') delay=25000;
  } catch {
    paint(null,issue+'，暂停选股。已清空旧名单，将自动重试。');
    delay=Math.min(60000,8000*2**Math.min(attempt++,3));
  } finally {
    clearTimeout(timeout);
    running=false;
    by('refresh').disabled=false;
    timer=setTimeout(refresh,delay);
  }
}

navigate(source.offline?'test':'home');
studies();gaps();lab();paint(null);
by('refresh').hidden=source.offline;
if(source.offline) by('home').classList.add('offline');
if(!source.offline) {
  by('refresh').onclick=refresh;
  setInterval(expire,5000);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden) refresh();});
  refresh();
}
