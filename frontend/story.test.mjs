import test from 'node:test'
import assert from 'node:assert/strict'
import {review,rehearsal} from './story.mjs'
for(const [i,name] of ['Ivy Ivory','Mayor Benedict Scramble','Sir Steep','Nell Noon','Pip Orbit'].entries()){
 test(name+' keeps a name across a three-turn scene',()=>{
   const play=rehearsal(i)
   assert.ok(play.respond('Give them a name').startsWith(name))
   assert.ok(play.respond('What happens next?').startsWith(name))
   const clue=play.respond('Go on')
   assert.ok(clue)
   assert.equal(play.respond('Say that again'),clue)
   assert.notEqual(play.respond('Then what?'),clue)
   assert.ok(play.respond('Call them June').includes('June'))
   assert.ok(play.respond('Continue').startsWith('June '))
   assert.match(play.context(),/June/)
   assert.ok(!rehearsal(i).context().includes('June'))
 })
 test(name+' changes the ending on direction',()=>{
   const play=rehearsal(i)
   const dark=play.respond('Darker ending')
   const warm=play.respond('Less scary')
   assert.ok(dark&&warm&&dark!==warm)
   assert.equal(play.respond('Another ending'),dark)
   assert.equal(play.respond('How big is the stage?'),null)
 })
}
test('quality check preserves finished sentences',()=>{
 assert.equal(review('A silver key drops. Then I','Why?'),'A silver key drops.')
 assert.equal(review('Felix: Wait for the bell!','Who?'),'Wait for the bell!')
})
test('rejects echoes, role leakage, fragments, repeats and false hearing',()=>{
 for(const line of ['What is on the table?', 'User: Open the door.', 'I heard your recording.', 'The room was', 'Very very very old.', 'A door swings open.', 'It goes on…'])
   assert.equal(review(line,'What is on the table?',['A door swings open.']),null,line)
})
