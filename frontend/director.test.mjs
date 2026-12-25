import test from 'node:test'
import assert from 'node:assert/strict'
import {beatNote,feedback,casting,recast} from './director.mjs'
import {analyze} from './phoneAudio.mjs'

function record(ms,previous){
 const samples=new Float32Array(16000)
 for(const time of ms)samples.fill(.6,time*8,time*8+160)
 const take=analyze(samples)
 take.beat=beatNote(take,previous)
 return take
}
test('measure the last gap, ignoring a shifted start and small drift',()=>{
 const a=record([100,300,900])
 assert.equal(a.gapMs,600)
 assert.match(a.beat,/pause/)
 assert.equal(record([200,400,1050],a).beat,a.beat)
 const b=record([100,300,500],a)
 assert.match(b.beat,/sooner/)
 assert.match(record([100,300,900],b).beat,/longer/)
})
test('do not claim a comparison for unclear recordings',()=>{
 const a=record([100,300])
 assert.equal(a.gapMs,null)
 assert.match(feedback('western',a),/couldn’t count/)
 assert.match(record([200,400,600],a).beat,/clean/)
})
test('one take has five different roles and keeps the same samples',()=>{
 const take=record([100,300,900])
 const before=take.clip.slice()
 const roles=['piano','make it a courtroom','turn my knocks into a spoon','train','launch code'].map(casting)
 assert.deepEqual(roles,['mystery','comedy','fantasy','western','space'])
 assert.equal(new Set(roles.map(r=>feedback(r,take))).size,5)
 assert.match(recast('mystery','comedy',take),/secret knock.*gavel/)
 assert.match(recast('space','western',null),/studio/)
 assert.equal(casting('why is the train late'),undefined)
 assert.deepEqual(take.clip,before)
})

import {production} from './director.mjs'
test('credit the person only for recorded sound and forget previous takes',()=>{
 const p=production()
 p.register('mystery')
 p.register('comedy')
 assert.match(p.credits('Robin',true),/secret knock and a gavel.*Sound by Robin/)
 assert.match(p.credits('Robin',false),/Directed by Robin.*studio/)
 p.reset()
 assert.doesNotMatch(p.credits('',false),/gavel/)
})
test('carry delivery across scenes until the caller changes it or clears memory',()=>{
 const p=production()
 p.register('western')
 p.react('I am nervous')
 assert.match(p.callback('space','Ash'),/Ash.*Softly.*station clock.*lunar parcel/)
 p.react('I’m ready')
 assert.equal(p.gentle,false)
 assert.match(p.callback('space',''),/orchestra/)
 p.clear()
 assert.doesNotMatch(p.callback('space',''),/station clock/)
})
