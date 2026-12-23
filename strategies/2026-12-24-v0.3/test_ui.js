// 2026-12-24 v0.3 | offline rendering checks for user-generated review.html
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const nodes={},document={getElementById:id=>nodes[id]??={selectedIndex:0,value:''}};
const src=fs.readFileSync('review.html','utf8').split('<script>')[1].split('</script>')[0];
const ctx=vm.createContext({document});
vm.runInContext(src,ctx);
for(let i=0;i<3;i++)for(let j=0;j<3;j++){
 nodes.period.selectedIndex=i; nodes.cost.selectedIndex=j;nodes.cost.oninput();
 nodes.pool.onclick();assert.equal(nodes.table.innerHTML.match(/<tr>/g).length,11);
 nodes.fills.onclick();assert.equal(nodes.table.innerHTML.match(/<tr>/g).length,1+vm.runInContext('D.result['+(6*i+j+3)+'].trades.length',ctx));
 assert(!/NaN|Infinity/.test(nodes.plot.innerHTML));
 nodes.rules.onclick();assert.match(nodes.table.innerHTML,/反弹优先/);
}
nodes.pool.onclick();nodes.query.value='999999';nodes.query.oninput();assert.match(nodes.table.innerHTML,/没有匹配记录/);
console.log('9 scenarios passed (mock DOM)');
