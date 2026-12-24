import test from 'node:test'
import assert from 'node:assert/strict'
import {rehearsal} from './story.mjs'

for(const [i,genre] of ['mystery','comedy','fantasy','western','space'].entries()){
 test(genre+' gives the director two distinct paths and a reason',()=>{
   const desk=rehearsal(i)
   const intro=desk.respond('Follow the knocks','held')
   const [a,b]=desk.options()
   assert.ok(intro.includes(a)&&intro.toLowerCase().includes(b.toLowerCase()))
   const first=desk.respond(a)
   assert.equal(desk.options()[1],b)
   const other=desk.respond(b)
   assert.ok(first&&other&&first!==other)
   assert.equal(desk.respond('Say that again'),other)
   assert.ok(desk.respond('Why?'))
   assert.notEqual(desk.respond('Follow the knocks','regular'),intro)
   assert.match(desk.respond('Follow the knocks','unclear'),/another take/)
 })
 test(genre+' remembers a prop and a performer inside one rehearsal',()=>{
   const desk=rehearsal(i)
   desk.respond('Call them June')
   assert.match(desk.respond('Add a red bell'),/red bell/)
   assert.match(desk.respond('Who set the timer?'),/June picks up the red bell/)
   assert.match(desk.respond('Go on'),/June sets down the red bell/)
   assert.match(desk.respond('What did I add?'),/red bell/)
   assert.match(desk.context(),/red bell/)
   assert.doesNotMatch(rehearsal(i).context(),/red bell|June/)
   desk.respond('Use a lantern')
   assert.match(desk.respond('What is my prop?'),/lantern/)
 })
}
test('the pianist can change tone without forgetting the brother',()=>{
 const desk=rehearsal(0)
 assert.match(desk.respond('What if it’s my brother?'),/brother/)
 const joke=desk.respond('Make it funny instead')
 assert.match(joke,/brother/)
 assert.notEqual(desk.respond('Make it funny instead'),joke)
 assert.ok(desk.respond('Darker ending'))
 assert.equal(desk.options()[0],'Follow the knocks')
})
