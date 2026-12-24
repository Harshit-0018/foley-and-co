import test from 'node:test'
import assert from 'node:assert/strict'
import {direction,performance,playScore} from './performance.mjs'

test('spoken choices resolve against the current scene',()=>{
 const choices=['Board the train','Stop the clock']
 for(const q of ['Felix, first choice.', 'Hey Felix, option 1 please','The first one'])assert.equal(direction(q,choices),choices[0])
 for(const q of ['second choice','Option two','The second one!'])assert.equal(direction(q,choices),choices[1])
 assert.equal(direction('Felix, could you knock back?',choices),'knock back')
 assert.equal(direction('Call them June.',choices),'Call them June')
 assert.equal(direction('Can you make it more suspenseful?',choices),'Darker ending')
 assert.equal(direction('Lighten things up.',choices),'Less scary')
})
test('each genre has a distinct score and immediate tone changes',()=>{
 const scores=new Set()
 for(let i=0;i<5;i++){
   const normal=performance(i,'Go on',false)
   const dark=performance(i,'Darker ending',false)
   const joke=performance(i,'Make it funny',true)
   assert.ok(dark.rate<normal.rate&&joke.rate>normal.rate)
   assert.ok(dark.pitch<normal.pitch&&joke.pitch>normal.pitch)
   assert.ok(dark.times[2]>normal.times[2])
   scores.add(normal.notes.join(','))
 }
 assert.equal(scores.size,5)
})
test('cut disconnects all three scheduled notes, including future notes',()=>{
 const starts=[],stops=[],cuts=[]
 const context={currentTime:1,destination:{},
  createOscillator:()=>({frequency:{},connect:g=>g,start:t=>starts.push(t),stop:t=>stops.push(t)}),
  createGain:()=>({gain:{setValueAtTime(){},linearRampToValueAtTime(){},exponentialRampToValueAtTime(){}},connect(){},disconnect:()=>cuts.push(1)})}
 const cut=playScore(context,performance(0,'Darker ending',false))
 assert.equal(starts.length,3)
 assert.ok(starts[0]<starts[1]&&starts[1]<starts[2])
 assert.ok(stops.every((end,i)=>end>starts[i]&&end<2))
 cut()
 assert.equal(cuts.length,3)
})
