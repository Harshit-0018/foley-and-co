import test from 'node:test'
import assert from 'node:assert/strict'
import {callStory} from './callStory.mjs'
import {direction} from './performance.mjs'

const paths=[
 ['What if time stops?','warms your palm','lands tomorrow','applause'],
 ['What if the lights go out?','keyhole','spotlight','electrician'],
 ['What if we disappear?','zipper','bows','speaking part']
]
for(let i=0;i<5;i++)test('both outcomes of every twist stay in scene '+i,()=>{
 for(const [question,first,second,why] of paths){
   for(const n of [0,1]){
     const story=callStory(5)
     const ask=q=>story.reply(i,direction(q,story.options(i)))
     ask('Call them June')
     ask('Add a brass bell')
     const intro=ask(question)
     const choices=story.options(i)
     assert.ok(choices.every(x=>intro.includes(x)))
     const answer=ask(n?'second choice':'first choice')
     assert.ok(answer.includes(n?second:first))
     assert.match(answer,/June.*brass bell/)
     assert.equal(ask('repeat'),answer)
     assert.ok(ask('why?').includes(why))
     assert.ok(story.resume(i).includes(choices[n].toLowerCase()))
     assert.doesNotMatch(story.reply((i+1)%5,'Recap'),/June|brass bell/)
   }
 }
})
test('artist nickname spans scenes, lead and choice do not',()=>{
 const s=callStory(5)
 s.reply(0,'Call me Ash')
 s.reply(0,'Name them June')
 s.reply(0,'Follow the knocks')
 s.reply(0,'Knock back')
 assert.match(s.reply(0,'Recap'),/Ash.*June.*knock back/)
 assert.match(s.reply(1,'Recap'),/Ash.*Mayor/)
 assert.doesNotMatch(s.reply(1,'Recap'),/June|knock back/)
 s.reply(1,'Forget my name')
 assert.doesNotMatch(s.reply(0,'Repeat'),/Ash/)
 assert.match(s.reply(0,'Recap'),/June/)
 s.reply(0,'Forget me')
 assert.doesNotMatch(s.reply(0,'Recap'),/June|knock back/)
 assert.doesNotMatch(callStory(5).reply(0,'Recap'),/Ash|June/)
})
test('no fabricated recording details, caller identity or material',()=>{
 const s=callStory(5)
 assert.match(s.reply(2,'What did I record?','held'),/pause/)
 assert.match(s.reply(2,'What did I record?','unclear'),/couldn’t separate/)
 s.forgetLines()
 assert.doesNotMatch(s.reply(2,'Repeat'),/pause|separate/)
 assert.match(s.reply(2,'What did I record?'),/studio/)
 assert.match(s.reply(2,'Who am I?'),/nickname/)
})
test('reassurance, local clues and unknown topics do not overwrite an open choice',()=>{
 const s=callStory(5)
 s.reply(3,'What if time stops?')
 const choices=s.options(3)
 assert.match(s.reply(3,'I’m nervous'),/take it slowly/)
 assert.match(s.reply(3,'Where are we?'),/platform/)
 assert.match(s.reply(3,'What if the sun is purple?'),/haven’t written/)
 const q='Is the sky made of jam?'
 assert.notEqual(s.reply(3,q),s.reply(3,q))
 assert.deepEqual(s.options(3),choices)
 assert.match(s.reply(3,'Catch the sound'),/palm/)
})
test('an unsupported turn keeps the current prop and accepts a short spoken choice',()=>{
 const s=callStory(5)
 s.reply(0,'Add a brass bell')
 s.reply(0,'What if time stops?')
 assert.match(s.reply(0,'What if we fly?'),/brass bell.*Catch the sound/)
 assert.match(s.reply(0,'I want to catch'),/palm/)
})
