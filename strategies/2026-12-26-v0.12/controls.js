// 2026-12-26 · v0.12 · same calendar as server, no transmission of planning inputs.
const calendar12=/*CALENDAR*/;
const firstDate=calendar12[0],lastDate=calendar12.at(-1),dateInput=by('entryDate');
dateInput.min=firstDate;
dateInput.max=lastDate;
const utcDay=s=>new Date(s+'T00:00:00Z');
function drawCalendar() {
  const entry=dateInput.value;
  const i=calendar12.indexOf(entry);
  const row=empty('sessionRow');
  put('calendarGap','');
  if(i<0||i+4>=calendar12.length) {
    put('deadline',entry&&entry>=firstDate&&entry<=lastDate&&i<0?'该日休市，试算已暂停':'请选取已核实的完整五日区间');
    put('calendarHelp','可选买入日为 '+firstDate+' 至 '+calendar12.at(-5)+' 之间的交易日。未核对的日期不作推算。');
    return;
  }
  const days=calendar12.slice(i,i+5);
  const rest=(utcDay(days[4])-utcDay(days[0]))/86400000-4;
  put('deadline','计划退出日　'+days[4]);
  put('calendarGap','跳过 '+rest+' 个休市日');
  const labels=['买入日','第 2 日','第 3 日','第 4 日','到期日'];
  days.forEach((s,j)=>{
    const tile=add(row,'div');
    add(tile,'small',labels[j]);
    add(tile,'strong',s.slice(5).replace('-','/'));
    add(tile,'small','周'+'日一二三四五六'[utcDay(s).getUTCDay()]);
  });
  put('calendarHelp','买入日计第 1 日。第 2 日起核对止损与止盈，第 5 日计划退出。试算不会新增持仓。');
}
function jumpToNext() {
  dateInput.value=calendar12.find(s=>s>shDay())||'';
  drawCalendar();
}
dateInput.oninput=drawCalendar;
by('nextSession').onclick=jumpToNext;
jumpToNext();

function ledgerView(d) {
  const p=d?.daily?.paper, notice=empty('riskNotice'), box=empty('positionList'), entry=empty('entryNote');
  const modern=d?.version==='2026-12-26.12';
  notice.hidden=true;
  by('holdings').hidden=true;
  if(!modern) {
    put('ledgerNote',source.offline?'离线版只提供日历与仓位试算，不载入服务端持仓。':
      '新版账本需要 v0.12 服务。旧版仅提供汇总，无法计算各持仓的退出日。');
    return;
  }
  put('ledgerNote','模拟结果由收盘后行情估算。存档只保留模拟账本和交接信息，无法重建旧版内存记录。');
  if(p.unavailable) {
    put('since','存档不可用');
    add(empty('paper'),'p',p.stop,'warn');
    return;
  }
  put('since',p.storage+'　·　起始于 '+p.since);
  by('holdings').hidden=false;
  put('recordTime',p.settled?'最近结算 '+p.settled:'尚无结算');
  const urgent=[];
  for(const item of p.positions) {
    const date=d.ts.slice(0,10);
    const due=item.due;
    const late=due<date;
    const tag=late?'逾期未退出':due===date?'今日到期':item.blocked?'卖出受阻':item.remaining===1?'下个交易日到期':'距到期 '+item.remaining+' 个交易日';
    if(late||due===date||item.blocked||item.frozen||item.remaining===1) {
      urgent.push(item.name+' · '+(item.frozen?'结算冻结，':'')+tag);
    }
    const card=add(box,'div',null,'position');
    const head=add(card,'div',null,'row');
    add(head,'h3',item.name+'　'+item.code);
    add(head,'span',tag,late||item.blocked||item.frozen||due===date?'warn':'inset');
    numbers(card,[['模拟数量',item.qty+' 股'],['开盘参考价',format(item.buy)],['止损参考',format(item.stop)],['止盈参考',format(item.take)],['第 5 日',due]]);
    add(card,'p',item.entry+' 入场，已结算 '+item.days+' 个交易日。'+(item.blocked?'疑似跌停，待核对下一可成交时点。':'')+
      (item.frozen?'结算冻结，持仓和价格以上次成功结算为准。':''),'note');
  }
  if(!p.positions.length) add(box,'p','上次结算后没有未平仓的模拟记录。');
  if(p.entry) add(entry,'p',p.entry.day+'　'+p.entry.code+'　'+p.entry.reason,'note');
  if(urgent.length) {
    notice.hidden=false;
    add(notice,'b','模拟持仓提醒　'+urgent.join('　/　'));
    const go=add(notice,'button','查看持仓');
    go.onclick=()=>{navigate('risk');by('holdings').scrollIntoView({block:'center'});};
  }
}

function validateBook(p,stamp) {
  if(p.eligible!==false) throw Error();
  if(p.unavailable) {
    if(!text(p.stop)||p.storage!=='故障') throw Error();
    return;
  }
  if(!Array.isArray(p.positions)||p.positions.length!==p.holding||p.positions.length>3||
     !text(p.storage)||!text(p.since)||!count(p.revision)||p.settled>stamp||
     (p.settled!==''&&!calendar12.includes(p.settled))) throw Error();
  const seen=new Set();
  for(const pos of p.positions) {
    const start=calendar12.indexOf(pos.entry),settled=calendar12.indexOf(p.settled);
    const elapsed=calendar12.slice(start,start+5).filter(s=>s<=stamp).length;
    if(!code(pos.code)||seen.has(pos.code)||!text(pos.name)||!count(pos.days)||pos.days<1||start<0||
       !text(pos.due)||calendar12[start+4]!==pos.due||settled-start+1!==pos.days||
       !count(pos.qty)||pos.qty<100||pos.qty>1000||pos.qty%100!==0||pos.remaining!==5-elapsed||
       ![pos.stop,pos.take,pos.buy,pos.last].every(v=>finite(v)&&v>0)||
       Math.abs(pos.stop-Math.floor(pos.buy*96+1e-7)/100)>.001||
       Math.abs(pos.take-Math.ceil(pos.buy*105-1e-7)/100)>.001||typeof pos.blocked!=='boolean'||typeof pos.frozen!=='boolean'||
       (pos.days>=5&&!pos.blocked)||((pos.blocked||pos.frozen)&&!p.stop)) throw Error();
    seen.add(pos.code);
  }
}
