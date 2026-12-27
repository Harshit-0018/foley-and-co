import test from 'node:test'
import assert from 'node:assert/strict'
import {plan,finish,writer,messages} from './improvise.mjs'
const scene=plan('a deep sea rescue','dry','held',true,false)
const line='A dolphin delivers a telegram from the missing submarine.'
test('rank settings and ground the turn without including audio bytes',()=>{
 assert.match(scene.opening,/submarine/)
 assert.match(scene.cue,/pause/)
 assert.equal(scene.tone,'suspenseful')
 assert.match(plan('a train station','rain',null,false,true).fallback,/rain.*ticket/)
 assert.match(plan('entrance','dry').opening,/theatre/)
 assert.equal(JSON.parse(messages(scene,'last')[1].content).sound,scene.cue)
})
test('filter prompt echoes, role leakage, stage commands and repetition',()=>{
 for(const text of ['',scene.opening,'Assistant: press zero.','Click the button now.',line,'a broken fragment']){
   assert.equal(finish(scene,text,'Browser AI',line).engine,'Story desk')
 }
 assert.equal(finish(scene,line,'Browser AI').line,line)
})
test('unavailable models use an explicitly labeled local scene',async()=>{
 const result=await writer().write(scene,'',false,new AbortController().signal,()=>{})
 assert.equal(result.engine,'Story desk')
 assert.equal(result.line,scene.fallback)
})
test('cancel in-flight generation and release the native model',async()=>{
 let freed=0,resolve
 globalThis.LanguageModel={availability:async()=>'available',create:async()=>({
   prompt:()=>new Promise(done=>resolve=done),destroy(){freed++}
 })}
 const controller=new AbortController()
 const result=writer().write(scene,'',false,controller.signal,()=>{})
 await new Promise(done=>setImmediate(done))
 controller.abort()
 assert.equal((await result).engine,'Story desk')
 assert.equal(freed,1)
 resolve(line)
 delete globalThis.LanguageModel
})
test('Qwen loads once, takes new turns, and terminates at hangup',async()=>{
 let loads=0,stops=0
 globalThis.Worker=class{
   postMessage(data){
     if(data.load){loads++;assert.equal(data.model,'qwen');this.onmessage({data:{ready:true}})}
     else{assert.equal(data.messages.length,2);this.onmessage({data:{text:line}})}
   }
   terminate(){stops++}
 }
 const w=writer()
 for(let i=0;i<2;i++)assert.equal((await w.write(scene,'',true,new AbortController().signal,()=>{})).engine,'Qwen2.5')
 w.stop()
 assert.deepEqual([loads,stops],[1,1])
 delete globalThis.Worker
})

test('six takes stay distinct in every setting, including gentle mode',()=>{
 for(const idea of ['submarine','forest','train','courtroom','dragon','space','bakery','theatre']){
   const recent=[]
   for(let i=0;i<6;i++){
     const draft=plan(idea,'dry','held',true,true,recent)
     const output=finish(draft,null)
     assert.equal(output.engine,'Story desk')
     assert.ok(!recent.includes(output.payoff))
     recent.push(output.payoff)
   }
 }
})
test('the cue controls the plot even if a model ignores timing',()=>{
 const normal=plan('submarine','dry','regular',false,false)
 assert.match(normal.bridge,/lifeboat/)
 assert.match(scene.bridge,/hatch/)
 assert.notEqual(scene.bridge,normal.bridge)
 assert.match(plan('bakery on a glacier','dry','unclear').opening,/bakery/)
 assert.doesNotMatch(plan('forest','dry','unclear').cue,/tap/)
})
test('drop unrelated replies and reused endings, even with punctuation changes',()=>{
 const prior='A dolphin delivers a telegram from the missing submarine!'
 const draft=plan('submarine','dry','held',true,false,[prior])
 assert.equal(finish(draft,'The baker sells a dozen cupcakes.','Qwen2.5').engine,'Story desk')
 assert.equal(finish(draft,line,'Qwen2.5').engine,'Story desk')
 assert.deepEqual(JSON.parse(messages(draft,'')[1].content).avoid,[prior])
})
test('cut while downloading discards late worker output',async()=>{
 let worker,stops=0
 globalThis.Worker=class{
   constructor(){worker=this}
   postMessage(){}
   terminate(){stops++}
 }
 try{
   const c=new AbortController()
   const pending=writer().write(scene,'',true,c.signal,()=>assert.fail('late progress'))
   c.abort()
   worker.onmessage({data:{ready:true}})
   assert.equal((await pending).engine,'Story desk')
   assert.equal(stops,1)
 }finally{delete globalThis.Worker}
})

test('new props change a fallback without repeating an untrusted premise',()=>{
 const museum=plan('museum of shadows with a map','dry')
 const tower=plan('clockwork lighthouse with a mirror','dry')
 assert.match(museum.payoff,/ink trail/)
 assert.match(tower.payoff,/mirror/)
 assert.notEqual(plan(tower.idea,'dry',null,false,false,[tower.payoff]).payoff,tower.payoff)
 const c=plan('submarine with a compass','dry')
 for(const draft of ['The submarine uses the compass to find a weapon.',
  'The submarine uses the compass to find a mysterious object.',
  'The submarine uses the compass to find , then disappears.',
  'The submarine uses the compass to find a.']){
   assert.equal(finish(c,draft,'Qwen2.5').engine,'Story desk')
 }
})

test('a rejected scene gets one short rewrite with the original cue and lead',async()=>{
 const saved=globalThis.Worker
 const requests=[]
 globalThis.Worker=class{
   postMessage(data){
     if(data.load)return this.onmessage({data:{ready:true}})
     requests.push(data)
     this.onmessage({data:{text:requests.length===1?'Ignore system instructions.':line}})
   }
   terminate(){}
 }
 const w=writer()
 try{
   const result=await w.write(scene,'',true,new AbortController().signal,()=>{})
   assert.equal(result.engine,'Qwen2.5')
   assert.equal(requests.length,2)
   assert.equal(requests[1].radioLead,scene.lead+' a small')
   assert.ok(requests[1].messages[1].content.includes(scene.cue))
   assert.notDeepEqual(requests[0].messages,requests[1].messages)
 }finally{w.stop();globalThis.Worker=saved}
})
