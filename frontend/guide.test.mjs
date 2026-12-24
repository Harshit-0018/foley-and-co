import test from 'node:test'
import assert from 'node:assert/strict'
import {guidedScene,interpret} from './guide.mjs'

for(let i=0;i<5;i++)test('both paths and both endings retain the chosen prop in scene '+i,()=>{
 for(const prop of guidedScene(i,null,[]).choices){
   const branch=guidedScene(i,'held',[prop])
   assert.ok(branch.line.includes(prop.toLowerCase()))
   assert.notEqual(branch.line,guidedScene(i,'regular',[prop]).line)
   for(const action of branch.choices){
     const result=guidedScene(i,'held',[prop,action])
     assert.ok(result.line.includes(prop.toLowerCase()))
     for(const ending of result.choices){
       const cut=guidedScene(i,'held',[prop,action,ending])
       assert.equal(cut.choices.length,0)
       for(const item of [prop,action,ending])assert.ok(cut.line.toLowerCase().includes(item.toLowerCase()))
     }
   }
 }
})
test('ambiguous taps do not invent timing',()=>{
 assert.match(guidedScene(0,'unclear',[]).line,/without guessing/)
 assert.match(guidedScene(0,null,[]).line,/studio knocks/)
})
test('only explicit choices and voice controls advance the rehearsal',()=>{
 const choices=['Bell','Key']
 for(const q of ['Felix, the second one','option two','a key','2'])assert.equal(interpret(q,choices),'Key')
 assert.equal(interpret('Stop listening.',choices),'stop')
 assert.equal(interpret('Say that again!',choices),'repeat')
 for(const q of ['','maybe','not a key','bell or key'])assert.equal(interpret(q,choices),null)
 assert.equal(interpret('Darker ending',['Original','After dark']),'After dark')
})
