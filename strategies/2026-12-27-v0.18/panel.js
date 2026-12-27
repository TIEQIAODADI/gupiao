// v0.18 · 2026-12-27 · UI for verified Tencent timestamps and Eastmoney estimates.
function roleEvidence(g){
  const a=g.anchor, lead=g.leader;
  const same=board(lead?.code)&&lead.code===a?.code;
  const coverage='同组连续行情 '+(g.n??0)+' / '+(g.total??0);
  let lines=[coverage];
  if(lead)lines.push('先动 '+lead.start+'–'+lead.pivot+'　跟随 '+lead.followers+' / '+lead.peers+' 只');
  if(a)lines.push('中军三段成交排名 '+a.ranks.join(' / ')+'　成交占比 '+pct(a.share));
  if(same)lines.push('同一只股票兼任，只算一份证据，尚无独立中军。');
  if(g.note)lines.push(g.note);
  return '<div class="evidence"><div class="line"><b>'+esc(g.name)+'</b>'+flag(g.kind)+'</div>'+
    '<p>龙头　'+esc(ident(lead))+'</p><p>中军　'+esc(same?'与龙头重合':ident(a))+'</p>'+
    lines.map(t=>'<small>'+esc(t)+'</small>').join('')+'</div>';
}
function moneyEvidence(f){
  const ok=f.state==='sustained';
  const parts=Array.isArray(f.bins)&&f.bins.length===3;
  const verdict=f.rounds==null?f.label:f.label+' · '+f.rounds+'/2';
  return '<div class="evidence"><div class="line"><b>'+esc(ident(f))+'</b>'+flag(verdict,!ok)+'</div>'+
    (parts?'<small>'+esc(f.start+'–'+f.end+'　正流入 '+f.positive+'/15 分钟　单分钟最高占比 '+pct(f.share))+'</small>'+
    '<div class="segments">'+f.bins.map((x,i)=>'<div><small>第 '+(i+1)+' 段</small><b>'+esc((x>0?'+':'')+num(x/10000,1))+'</b></div>').join('')+'</div>'+
    '<small>'+esc('每段 5 分钟净额（万元）　每段门槛 '+num(f.floor/10000,1))+'</small>':'')+
    (ok?'<small>两轮报价　'+esc(f.previous_time.slice(11,19)+' → '+f.quote_time.slice(11,19))+'</small>':'')+
    '<small>'+esc(f.note)+'</small></div>';
}
function reviewNote(q,rev,d){
  if(q?.label==='可人工复核')return '价格与资金通过两轮核验。仍需核查公告和交易限制，仅供观察。';
  if(q?.reasons?.length)return q.reasons.join(' · ');
  return rev.note||d.reason;
}
function evidenceEnd(d){
  if(d.stage!=='盘中'||d.daily.status==='pause')return Infinity;
  const until=Date.parse(d.daily.evidence_until);
  return Number.isFinite(until)?until:0;
}
function markCheck(f,s,asof){
  const mark=f?.mark;
  const iso=typeof mark?.day==='string'?mark.day:'';
  const time=Date.parse(iso+'T00:00:00Z');
  if(!Number.isFinite(time)||new Date(time).toISOString().slice(0,10)!==iso||
    iso>asof||f.code!==s.code||f.name!==s.name||!(mark.close>0&&mark.cap>0))return null;
  return {age:(Date.parse(asof+'T00:00:00Z')-time)/86400000,
          pe:Number.isFinite(mark.pe)&&mark.pe>0?mark.pe:null};
}
