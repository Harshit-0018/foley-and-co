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
