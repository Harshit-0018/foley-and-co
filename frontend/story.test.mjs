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
test('rejects the original pocket repetition even with a change in number',()=>{
 const old='Inside the judge’s pocket is a small box containing a few pieces of paper and a piece of paper with a photograph of the mayor.'
 assert.equal(review(old,'What is inside the judge’s pocket?'),null)
 const good='Inside the judge’s pocket is a photograph of the mayor.'
 assert.equal(review(good,'What is inside the judge’s pocket?'),good)
})

test('a continuation must not just ask the question back',()=>{
 assert.equal(review("Just then, what's next in the story?",'What happens next?'),null)
 assert.equal(review('The hen rattles the lock.','Go on'),'The hen rattles the lock.')
})

test('a supplied cue alone cannot be displayed as an AI answer',()=>{
 const intro='A door creaks. Behind it stands'
 assert.equal(review(intro+' a guard','Continue',[],intro),null)
 assert.equal(review(intro+' a guard.','Continue',[],intro),intro+' a guard.')
})
