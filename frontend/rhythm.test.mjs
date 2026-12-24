import test from 'node:test'
import assert from 'node:assert/strict'
import {timing} from './rhythm.mjs'
for(const [expected,points] of [['held',[200,430,1140]],['regular',[150,570,970]],['unclear',[]],['unclear',[110,180]],['unclear',[150,410,700,1100]]]){
 test(expected+' '+points,()=>{
   for(const rate of [8000,24000,44100]){
     const x=new Float32Array(rate*2)
     for(const t of points)x.fill(.4,Math.floor(rate*t/1000),Math.floor(rate*(t+35)/1000))
     assert.equal(timing(x,rate),expected)
   }
 })
}
