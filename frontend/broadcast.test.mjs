import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {chapter,decide,stage,recall} from './broadcast.mjs'
import {messages,finish,writer} from './improvise.mjs'
import {script} from './episode.mjs'
const pack=JSON.parse(readFileSync(new URL('../demo/broadcast.json',import.meta.url)))
function turn(key,prev,rhythm='regular',gentle=false,mode='dry'){
 const scene=stage(finish(chapter(key,prev,rhythm,gentle,mode),null))
 for(const k of [scene.opening,scene.bridge,scene.payoff])assert.ok(pack[k]?.length>100,k)
 return scene
}
test('all four endings retain one route and never merge a discarded branch',()=>{
 const start=turn('start')
 const endings=new Set()
 for(const label of start.broadcast.choices){
   const mid=turn(decide(start,label),start)
   for(const word of mid.broadcast.choices){
     const ending=turn(decide(mid,word),mid)
     endings.add(ending.payoff)
     assert.deepEqual(ending.broadcast.path,[label,word])
     assert.equal(ending.broadcast.pages.length,3)
     const {lines}=script(ending,'Maya',{})
     assert.equal(lines.filter(x=>x==='lead').length,3)
     assert.ok(lines.includes(start.payoff)&&lines.includes(mid.payoff))
     assert.match(recall(ending),new RegExp(label,'i'))
   }
 }
 assert.equal(endings.size,4)
 assert.throws(()=>chapter('sail',start))
})
test('voice alternatives, memory, gentle narration and altered timings',()=>{
 const start=turn('start',null,'held')
 assert.match(start.bridge,/long gap/)
 assert.equal(decide(start,'ring the bell please'),'bell')
 assert.equal(decide(start,'first one'),'lamp')
 assert.equal(decide(start,'tell a joke'),undefined)
 const mid=turn('bell',start,'held',true)
 assert.match(mid.opening,/soft/)
 assert.match(messages(mid,'')[1].content,/blank space/)
 assert.match(turn('start',null,'unclear').bridge,/ear/)
})
test('reject empty, contradictory and self-referential replies, keep one grounded detail',()=>{
 const draft=chapter('start',null,'regular',false,'dry')
 for(const s of [' .',' a tangible object that adds depth to his presence.',' a map with a delayed third knock.',' a bloody knife.']){
   assert.equal(finish(draft,draft.lead+s,'Qwen2.5').engine,'Story desk')
 }
 const line=draft.lead+' a tiny red glove.'
 const scene=stage(finish(draft,line+' A second sentence.','Qwen2.5'))
 assert.equal(scene.broadcast.pages[0].detail,line)
 assert.match(scene.line,/blank space/)
 assert.ok(messages(chapter('bell',scene,'regular',false,'dry'))[1].content.includes(line))
})
test('stress 1200 calls with independent branches and no shared choice state',()=>{
 for(let i=0;i<1200;i++){
   const r=['held','regular','unclear'][i%3],g=i%5===0,m=['dry','rain','silence','dry'][i%4]
   let s=turn('start',null,r,g,m)
   for(let j=0;j<2;j++)s=turn(decide(s,(i>>j)&1?'first':'second'),s,r,g,m)
   assert.equal(s.broadcast.pages.length,3)
   assert.equal(s.broadcast.path.length,2)
 }
})
test('a cancelled browser prompt cannot overwrite the next choice',async()=>{
 const previous=globalThis.LanguageModel
 let release,ready
 const started=new Promise(r=>{ready=r})
 globalThis.LanguageModel={availability:async()=>'available',create:async()=>({prompt(){ready();return new Promise(r=>{release=r})}})}
 const w=writer(),a=new AbortController(),draft=chapter('start',null,null,false,'dry')
 try{
   const first=w.write(draft,'',false,a.signal,()=>{})
   await started;a.abort()
   assert.equal((await first).engine,'Story desk')
   release('Inside the parcel Pip finds a stolen anchor.')
 }finally{w.stop();globalThis.LanguageModel=previous}
})
