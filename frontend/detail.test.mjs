import test from 'node:test'
import assert from 'node:assert/strict'
import {chapter,stage} from './broadcast.mjs'
import {finish,writer} from './improvise.mjs'
import {detailRequest} from './detail.mjs'

const draft=chapter('start',null,'regular',false,'dry')
test('accept a concrete subject and drop the definition or second sentence',()=>{
 const result=finish(draft,'A brass compass is an instrument. Here are instructions.','Qwen2.5')
 assert.equal(result.engine,'Qwen2.5 + cue')
 assert.equal(result.payoff,'Inside the parcel Pip finds a clue sketched on a brass compass.')
})
test('supplied words alone, echoes and fragments do not count as generation',()=>{
 const lead=detailRequest(draft,true).radioLead
 for(const text of ['A .','A tiny.','A treasure map symbol.','A picture of.','An unfinished clue','A poisoned apple.',lead+'.',lead+' .',lead+' a.']){
   assert.equal(finish(draft,text,'Qwen2.5').engine,'Story desk',text)
 }
})
test('a new scene cannot hide a repeated prop',()=>{
 const earlier=stage(finish(draft,'A brass compass.','Qwen2.5'))
 const next=chapter('lamp',earlier,'regular',false,'dry')
 assert.equal(finish(next,'The brass compass.','Qwen2.5').engine,'Story desk')
 assert.equal(finish(next,'A wooden sailboat.','Qwen2.5').engine,'Qwen2.5 + cue')
})
test('one retry changes the prompt and reuses the loaded model',async()=>{
 const saved=globalThis.Worker
 const prompts=[]
 let loads=0
 globalThis.Worker=class{
   postMessage(q){
     if(q.load){loads++;this.onmessage({data:{ready:true}});return}
     prompts.push(q.radioLead)
     this.onmessage({data:{text:q.radioLead+(prompts.length===2?' compass.':' .')}})
   }
   terminate(){}
 }
 const w=writer()
 try{
   const run=()=>w.write(draft,'',true,new AbortController().signal,()=>{})
   const good=await run()
   assert.notEqual(prompts[0],prompts[1])
   assert.equal(good.engine,'Qwen2.5 + cue')
   assert.match(good.payoff,/compass\.$/)
   const bad=await run()
   assert.equal(bad.engine,'Story desk')
   assert.equal(bad.reason,'draft rejected')
   assert.equal(loads,1)
   assert.equal(prompts.length,4)
 }finally{w.stop();globalThis.Worker=saved}
})
test('cut during retry drops late text and releases the worker',async()=>{
 const saved=globalThis.Worker
 const control=new AbortController()
 let requests=0,notify,late,stops=0
 const retrying=new Promise(resolve=>{notify=resolve})
 globalThis.Worker=class{
   postMessage(q){
     if(q.load){this.onmessage({data:{ready:true}});return}
     if(++requests===1){this.onmessage({data:{text:''}});return}
     late=()=>this.onmessage({data:{text:q.radioLead+' compass.'}})
     notify()
   }
   terminate(){stops++}
 }
 try{
   const pending=writer().write(draft,'',true,control.signal,()=>{})
   await retrying
   control.abort()
   late()
   assert.equal((await pending).engine,'Story desk')
   assert.equal(stops,1)
   assert.equal(requests,2)
 }finally{globalThis.Worker=saved}
})

test('gentle boat and door accept concrete details but reject definitions, echoes and questions',()=>{
 const start=stage(chapter('start',null,'regular',true,'dry'))
 const lamp=chapter('lamp',start,'regular',true,'dry')
 const shore=chapter('shore',stage(lamp),'regular',true,'dry')
 for(const [scene,hint,good,bad,ending] of [
   [lamp,'a small woodland animal','A fox.','A stuffed animal is an object that has been made of soft materials, typically plush or felt, and can be used as a toy','carrying a fox.'],
   [shore,'a precious stone','A diamond.','A shiny material? What is it?','set with a diamond.']
 ]){
   assert.equal(detailRequest(scene).messages.at(-1).content,'Name '+hint+'.')
   for(const text of [bad,hint+'.'])assert.equal(finish(scene,text,'Qwen2.5').engine,'Story desk')
   const result=finish(scene,good,'Qwen2.5')
   assert.equal(result.engine,'Qwen2.5 + cue')
   assert.ok(result.payoff.endsWith(ending))
 }
})
