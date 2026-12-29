import test from 'node:test'
import assert from 'node:assert/strict'
import {pattern,answer,exchange} from './answer.mjs'
import {phoneTrack} from './phoneAudio.mjs'
import {mix} from './episode.mjs'

function taps(ms){
 const clip=new Float32Array(8*(ms.at(-1)+120))
 for(const t of ms)for(let i=0;i<480;i++)clip[8*t+i]=.63*Math.sin(i*.44)*Math.exp(-i/150)
 return phoneTrack(clip)
}
test('Nell answers actual telephone intervals in both endings and WAV',()=>{
 for(const ms of [[0,180,820],[0,600,820],[0,130],[0,160,410,800]]){
   const lead=taps(ms),replies=[]
   for(const end of ['home','stay']){
     const info=answer(end,true,lead)
     assert.equal(info.matched,true)
     assert.equal(info.label.includes('pause'),ms[1]===180)
     const pair=exchange(lead,info)
     assert.deepEqual(pair.slice(0,lead.length),lead)
     const reply=phoneTrack(pair.slice(lead.length+1440))
     assert.deepEqual(pattern(reply),ms.map(t=>t/10))
     assert.ok(pair.every(v=>Math.abs(v)<.9))
     const wav=mix(['echo'],{lead},'dry',info)
     const returned=wav.slice(3520+2*(lead.length+1440)).filter((_,i)=>i%2===0)
     assert.deepEqual(pattern(returned),info.ticks)
     replies.push(reply)
   }
   assert.notDeepEqual(...replies)
 }
})
test('only a reliable personal take gets credit',()=>{
 for(const clip of [taps([0]),taps([0,100,400]),taps([0,160,330,540,780]),new Float32Array(8000).fill(.1)]){
   const info=answer('home',true,clip)
   assert.equal(info.matched,false)
   assert.match(info.label,/studio rhythm/)
 }
 assert.match(answer('stay',false,taps([0,180,820])).label,/studio rhythm/)
})
