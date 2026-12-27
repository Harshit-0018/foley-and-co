import test from 'node:test'
import assert from 'node:assert/strict'
import {takeNote,reading} from './takeNotes.mjs'

test('a recap follows the current take and never repeats the raw pitch',()=>{
 const stack=[{scene:{idea:'private pitch',bridge:'A tap.',payoff:'The train stops.'}}]
 assert.equal(takeNote(stack,'Recap'),'Here’s the bit I’d keep. A tap. The train stops.')
 stack.push({scene:{bridge:'A pause.',payoff:'The fox runs.'}})
 assert.match(takeNote(stack,'Compare takes'),/train stops.*fox runs/)
 stack.pop()
 assert.doesNotMatch(takeNote(stack,'What happened'),/fox|private/)
 stack.length=0
 assert.equal(takeNote(stack,'Recap'),undefined)
 assert.equal(takeNote([{scene:{broadcast:{}}}],'Recap'),undefined)
})
test('the reveal lifts after the setup and gentle direction overrides suspense',()=>{
 const tone=reading({},'recast',false,false)
 assert.ok(reading({},'reveal',false,false).pitch>tone.pitch)
 assert.deepEqual(reading({},'reveal',true,true),{rate:.88,pitch:1})
 assert.equal(reading({},'question',false,true).rate,.96)
})
