// 2026-12-24 v0.4 | boundary fixtures, not historical transactions
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),evaluate=require('./short.js');
const d={ts:'2026-12-23 15:00:00',state:'收盘',meta:{strategy_review:{max_lot:3000}},rebound:[],swing:[]};
const now=Date.parse('2026-12-23T15:01:00+08:00'),x={name:'测试',code:'TEST',score:75,price:20,stop:18,target:23};
const check=(data)=>evaluate(data,now);
assert.equal(check(d).pass,0);
assert.equal(check({...d,rebound:[x]}).pass,1);
for(const delta of [{target:22.99},{stop:20},{price:31,target:60},{score:null},{target:null},{stop:0}])
 assert.equal(check({...d,rebound:[{...x,...delta}]}).pass,0);
assert.equal(check({...d,swing:[{...x,max_hold:15}]}).pass,0);
assert.equal(check({...d,rebound:[x,{...x,target:26}]}).rows[0].ratio,3);
assert.equal(evaluate(d,now+800000).ok,false);
assert.equal(check({...d,swing:null}).ok,false);
assert.equal(check({...d,meta:null}).ok,false);
if(process.argv[2]){
 const data=JSON.parse(fs.readFileSync(process.argv[2],'utf8')),clock=Date.parse(data.ts.replace(' ','T')+'+08:00');
 const nodes={},events={},make=()=>({children:[],classList:{add(){}},replaceChildren(){this.children=[]},append(el){this.children.push(el)}});
 let clockNow=clock;
 const ctx={state:{data},document:{getElementById:id=>nodes[id]??=make(),createElement:make,addEventListener:(k,v)=>events[k]=v},Date:{parse:Date.parse,now:()=>clockNow},setInterval:f=>events.tick=f};
 vm.runInNewContext(fs.readFileSync(__dirname+'/short.js','utf8'),ctx);
 const result=evaluate(data,clock);
 assert(result.ok);assert.equal(nodes['sd4-list'].children.length,result.rows.length);
 console.log('Snapshot rows, passed:',result.rows.length,result.pass);
 clockNow+=900000;events.tick();assert.equal(nodes['sd4-list'].children.length,0);
 ctx.state.data={...d,rebound:[x]};clockNow=now;events.deskupdate();
 assert.equal(nodes['sd4-list'].children.length,1);
}
console.log('OK');
