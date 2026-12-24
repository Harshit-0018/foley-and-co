import test from 'node:test'
import assert from 'node:assert/strict'
import {encode,decode,rate,phoneTrack,analyze,renderCall} from './phoneAudio.mjs'

function taps(times){
 const samples=new Float32Array(rate*2)
 for(const start of times){
   for(let i=0;i<400;i++)samples[start*8+i]=Math.sin(i*.44)*Math.exp(-i/105)*.8
 }
 return samples
}
test('G.711 reference values and clipping',()=>{
 for(const [value,byte] of [[0,255],[-1,126],[32767,128],[-32768,0],[1000,206],[-1000,78]])assert.equal(encode(value),byte)
 assert.equal(decode(0),-32124)
 assert.equal(decode(128),32124)
 assert.equal(decode(255),0)
 assert.deepEqual(phoneTrack([2,-2]),phoneTrack([1,-1]))
})
test('regular, delayed and unclear takes survive phone playback',()=>{
 for(const [times,expected] of [[[150,450,750],'regular'],[[150,350,930],'held'],[[150,400],'unclear']]){
   const take=analyze(taps(times))
   assert.equal(take.rhythm,expected)
   assert.equal(take.clip.length,rate)
 }
 assert.throws(()=>analyze(taps([])),/quiet/)
})
test('reuse a take without overwriting the original recording',()=>{
 const track=new Float32Array(rate*3),take=analyze(taps([150,450,750]))
 const context={createBuffer:(channels,length,hz)=>{
   assert.deepEqual([channels,length,hz],[1,rate*3,rate])
   return {copyToChannel(data){this.data=data}}
 }}
 const {data}=renderCall(context,track,take,1)
 assert.ok(data.slice(rate,2*rate).some(Boolean))
 assert.ok(!data.slice(0,rate).some(Boolean)&&!data.slice(2*rate).some(Boolean))
 assert.ok(!track.some(Boolean))
})
