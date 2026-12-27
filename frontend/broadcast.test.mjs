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

import {afterword,revision,resumeScene,motivation} from './broadcast.mjs'

test('a correction only revises a creative instruction',()=>{
 const root=turn('start')
 for(const phrase of ['lamp, no wait, ring the bell','first actually second','lamp — scratch that, bell','light the lamp I mean ring the bell']){
   assert.equal(decide(root,phrase),'bell',phrase)
 }
 assert.equal(revision('make it a courtroom, actually take us to a train'),'take us to a train')
 for(const command of ['erase take','hang up','record knocks','forget me']){
   const raw='first actually '+command
   assert.equal(revision(raw),raw)
 }
})
test('all four held endings have different dialogue and survive a two-word bookmark',()=>{
 const results=new Set()
 for(const key of ['lamp','bell']){
   const [first,mid]=resumeScene(key,'held',false,'dry')
   assert.equal(first.broadcast.pages.length,1)
   assert.equal(mid.broadcast.pages.length,2)
   const regular=resumeScene(key,'regular',false,'dry')[1]
   const silent=resumeScene(key,'held',false,'silence')[1]
   for(const choice of mid.broadcast.choices){
     const next=decide(mid,choice)
     const end=turn(next,mid,'held')
     assert.notEqual(end.payoff,turn(next,regular).payoff)
     assert.equal(turn(next,silent,'held',false,'silence').payoff,turn(next,regular).payoff)
     assert.match(motivation(end),/pause/)
     assert.ok(script(end,'Sam',{}).lines.includes(end.payoff))
     results.add(end.payoff)
   }
 }
 assert.equal(results.size,4)
 assert.throws(()=>resumeScene('sail'))
})
test('afterword stays separate from the master and rejects fragments',()=>{
 const [,mid]=resumeScene('lamp','regular',false,'dry')
 assert.equal(afterword(mid),null)
 const end=turn('sail',mid)
 const before=script(end,'Pat',{})
 const draft=afterword(end)
 const text='The next morning Pip pours tea for the lighthouse keeper.'
 assert.equal(finish(draft,text,'Qwen2.5').line,text)
 for(const bad of ['The next morning Pip','The next morning Pip writes','The next morning Pip asks a question?','The next morning Pip clicks the button.']){
   assert.equal(finish(draft,bad,'Qwen2.5').engine,'Story desk')
 }
 assert.deepEqual(script(end,'Pat',{}),before)
})

test('afterwords reject malformed continuations and pronoun drift',()=>{
 const [,mid]=resumeScene('bell','regular',false,'dry')
 const d=afterword(turn('call',mid))
 for(const text of [' , who is a girl, to fetch him.', ' his missing keys.', ' a mysterious object.'])
   assert.equal(finish(d,d.lead+text,'Qwen2.5').engine,'Story desk')
})

test('afterword uses a fresh generated detail and keeps the chosen resolution',()=>{
 const [,mid]=resumeScene('lamp','regular',false,'dry')
 const end=turn('sail',mid)
 const draft=afterword(end)
 const before=end.payoff
 assert.equal(finish(draft,'A fox.','Qwen2.5').line,'The next morning Pip pours tea for a fox. Three wet paw prints mark the saucer.')
 for(const raw of ['A small woodland animal.','A little.','A bear','A person.','A weapon.','A monster.']){
   assert.equal(finish(draft,raw,'Qwen2.5').engine,'Story desk')
 }
 assert.equal(finish({...draft,recent:['Pip sees a fox.']},'A fox.','Qwen2.5').engine,'Story desk')
 assert.equal(end.payoff,before)
})
