import test from 'node:test'
import assert from 'node:assert/strict'
import {mix,script,rate,credit} from './episode.mjs'
import {analyze} from './phoneAudio.mjs'
import {plan,finish} from './improvise.mjs'
const scene=plan('a submarine with a compass','dry','held',false,false)
test('keep the chosen prop and disallow contradictory timing',()=>{
 assert.equal(scene.prop,'compass')
 assert.match(scene.bridge,/compass/i)
 for(const line of ['The submarine returns without its captain.','The compass spins as the taps sound in quick succession.']){
   assert.equal(finish(scene,line,'Browser AI').engine,'Story desk')
 }
 assert.equal(finish(scene,'A compass needle points to a tiny submarine.','Browser AI').engine,'Browser AI')
})
test('actual ending and spoken credits travel into the production',()=>{
 const accepted=finish(scene,'A compass needle points to a tiny submarine.','Browser AI')
 const {lines,title}=script(accepted,'Ravi',{bed:true,accent:true})
 assert.equal(title,'The Last Echo')
 assert.ok(lines.includes(accepted.payoff))
 assert.match(lines.join(' '),/Sound design by Ravi/)
 assert.deepEqual(lines.filter(x=>['lead','bed','accent'].includes(x)),['bed','lead','accent'])
 assert.equal(credit('<>!'),'our guest artist')
 assert.equal(credit('x'.repeat(100)).length,32)
})
test('preserve two-second pitch and include all three tracks without clipping',()=>{
 const clips={}
 for(const [i,slot] of ['lead','bed','accent'].entries()){
   const freq=[320,520,760][i]
   const input=Float32Array.from({length:16000},(_,j)=>.6*Math.sin(j*2*Math.PI*freq/8000))
   const take=analyze(input)
   assert.equal(take.natural.length,input.length)
   clips[slot]=take.natural
 }
 const out=mix(['bed','lead','accent','echo'],clips,'dry')
 assert.ok(out.every(x=>Math.abs(x)<=.941))
 for(const [freq,start] of [[520,.4],[320,2.7],[760,5.1]]){
   let real=0,imag=0
   for(let j=0;j<rate;j++){
     const sample=out[Math.round(start*rate)+j],phase=j*2*Math.PI*freq/rate
     real+=sample*Math.cos(phase)
     imag+=sample*Math.sin(phase)
   }
   assert.ok(Math.hypot(real,imag)>rate*.1,'missing '+freq)
 }
})
test('silent cue is still audible in the closing credits callback',()=>{
 const lead=new Float32Array(8000).fill(.5)
 const out=mix(['lead','echo'],{lead},'silence')
 assert.ok(!out.slice(0,rate).some(Boolean))
 assert.ok(out.slice(2*rate).some(Boolean))
})
test('spoken spelling is separate from the written billing',()=>{
 const data=script(scene,'Maya',{},'My ah')
 assert.equal(data.who,'Maya')
 assert.ok(data.lines.some(x=>x.includes('My ah')))
})
