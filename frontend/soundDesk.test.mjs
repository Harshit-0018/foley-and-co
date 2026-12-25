import test from 'node:test'
import assert from 'node:assert/strict'
import {analyze,renderCall,rate} from './phoneAudio.mjs'
import {printEffect,treatments} from './soundDesk.mjs'

function fixture(starts,duration,bright=true){
 const pcm=new Float32Array(rate*2)
 let seed=19
 for(const time of starts)for(let j=0;j<duration*8;j++){
   seed=seed*16807%2147483647
   pcm[time*8+j]=.55*(bright?seed/1073741824-1:Math.sin(j*.35))
 }
 return pcm
}
test('suggest treatments after telephone encoding and keep ambiguous cues dry',()=>{
 for(const [mode,times,len,bright] of [
   ['sparks',[200],30,true],['applause',[200,700],90,true],
   ['rain',[300],900,true],['footsteps',[100,400,720,1020],40,false],
   ['dry',[100,400,1050],40,false],['dry',[0],2000,true],['dry',[500],750,false]
 ])assert.equal(analyze(fixture(times,len,bright)).suggestion,mode)
})
test('render six bounded, distinct treatments without overwriting a clip',()=>{
 const {clip}=analyze(fixture([150],45))
 const original=clip.slice()
 const renders=Object.keys(treatments).map(mode=>printEffect(clip,mode))
 assert.deepEqual(original,clip)
 for(const [i,render] of renders.entries()){
   assert.equal(render.length,rate)
   assert.ok(render.every(v=>Math.abs(v)<=1))
   for(const other of renders.slice(0,i))assert.notDeepEqual(render,other)
 }
 assert.ok(!printEffect(clip,'silence').some(Boolean))
})
test('audition on studio audio without changing adjacent narration',()=>{
 const track=fixture([100,1100,1700],80),original=track.slice()
 const ctx={createBuffer:()=>({copyToChannel(data){this.data=data}})}
 const render=mode=>renderCall(ctx,track,null,.5,mode).data
 const a=render('dry'),b=render('rain')
 assert.notDeepEqual(a,b)
 assert.deepEqual(a.slice(0,4000),b.slice(0,4000))
 assert.deepEqual(a.slice(12000),b.slice(12000))
 assert.deepEqual(a,render('dry'))
 assert.deepEqual(track,original)
})
