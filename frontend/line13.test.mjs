import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {ending,splice} from './line13.mjs'
const read=name=>JSON.parse(readFileSync(new URL('../'+name,import.meta.url)))
test('each timing and choice has its own recorded ending',()=>{
 const script=read('line13.json'),voices=read('demo/line13.json')
 const branches=['held','regular','unclear'].flatMap(r=>['answer','trace'].map(c=>ending(r,c)))
 assert.equal(new Set(branches.map(k=>script[k])).size,6)
 for(const key of Object.keys(script))assert.ok(voices[key].length>100)
 assert.equal(ending('unclear'),'choice')
})
test('preserves cue spacing and separates the reveal',()=>{
 const cue=new Float32Array(22000)
 cue[0]=cue[18700]=1
 const {track,decision}=splice([[1],[.5],[.25]],cue)
 assert.equal(track[1601],track[20301])
 assert.ok(track[1601]>.79)
 assert.ok(track[4101]>0)
 assert.equal(track[decision],.25)
 assert.ok(Math.max(...track)<=1)
})
