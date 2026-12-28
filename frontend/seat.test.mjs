import test from 'node:test'
import assert from 'node:assert/strict'
import {suggest,seat,restoreSeat,seatAside,parts} from './seat.mjs'
import {cover} from './pressing.mjs'
import {script} from './episode.mjs'
test('telephone-rate texture suggestions include silence and repeated impacts',()=>{
 const tone=(hz,ms)=>Float32Array.from({length:8*ms},(_,i)=>.5*Math.sin(i*hz*Math.PI/4000))
 const tap=tone(120,80)
 const clips=[tap,tone(800,500),tone(2000,600),tone(130,600),[...tap,...new Float32Array(1200),...tap],tone(2000,220)]
 assert.deepEqual(clips.map(suggest),parts.map(r=>r[0]))
 assert.equal(suggest(new Float32Array(800)),null)
})
test('bookmarks restore just the chosen fiction and preserve the final credit',()=>{
 for(const [key] of parts)for(const end of ['home','stay']){
   const scene=seat(key,end)
   assert.deepEqual(restoreSeat('seat '+key+' '+end),scene)
   const edition=script(scene,'Nia',{})
   assert.ok(edition.lines.includes(scene.payoff))
   assert.match(edition.title,new RegExp(key))
   assert.ok(edition.lines.join(' ').includes('Sound design by Nia'))
 }
 assert.ok(!restoreSeat('seat wire erase'))
 assert.ok(!restoreSeat('seat unknown home'))
 assert.doesNotMatch(cover({title:'<script>',who:'<img>'},[.2,.3]),/<script>|<img>|NaN/)
})
test('spoken casting accepts only explicit roles and step synonyms',()=>{
 for(const [role] of parts)assert.deepEqual(restoreSeat('cast '+role),seat(role))
 for(const q of ['cast step','cast footsteps','CAST STEPS'])assert.deepEqual(restoreSeat(q),seat('steps'))
 for(const q of ['do not cast steps','cast cast','cast steps home','cast nothing'])assert.ok(!restoreSeat(q))
})
test('Felix remembers the current role and reacts to the chosen ending',()=>{
 for(const [key,,sound] of parts){
   const scene=seat(key)
   assert.ok(seatAside(scene,'What did you hear?').includes(sound))
   const replies=['','home','stay'].map(end=>seatAside(seat(key,end),'how do you feel'))
   assert.equal(new Set(replies).size,3)
   assert.ok(seatAside(scene,'make me laugh'))
   assert.equal(seatAside(scene,'do not make me laugh'),undefined)
 }
 assert.equal(seatAside(null,'what did you hear'),undefined)
})
