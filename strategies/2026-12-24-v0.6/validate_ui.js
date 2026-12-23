// 2026-12-24 v0.6 | test isolated UI logic with a minimal DOM
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const nodes={},events={};
function make(){return {children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(){},style:{}}}
const document={getElementById:id=>nodes[id]??={...make(),firstElementChild:make()},createElement:make,addEventListener:(e,f)=>events[e]=f};
let t=Date.parse('2026-12-24T17:00:00+08:00');
class Clock extends Date{static now(){return t}}
const state={data:null},ctx=vm.createContext({state,document,Date:Clock,setInterval:f=>events.tick=f});
vm.runInContext(fs.readFileSync(__dirname+'/panel.js','utf8'),ctx);
const el=id=>nodes['d6-'+id];
for(const f of process.argv.slice(2)){
 const d=JSON.parse(fs.readFileSync(f,'utf8'));
 t=Date.parse(d.ts.replace(' ','T')+'+08:00');state.data=d;events.deskupdate();
 assert.equal(el('detail').hidden,!['observe','review'].includes(d.daily.status)&&!d.daily.position);
 assert.equal(el('funnel').children.length,4);
 assert.equal(el('proof').children.length,3);
 console.log(d.daily.status,el('head').textContent);
 t+=800000;events.tick();assert(el('detail').hidden);
}
state.data=null;events.deskupdate();assert(el('detail').hidden);
