// Rebuild public dialogue only, never microphone clips or model output.
import {chapter,stage} from './broadcast.mjs'
import {execFileSync} from 'node:child_process'
import {writeFileSync} from 'node:fs'
const audio={}
function add(line){
 if(!line||audio[line])return
 audio[line]=execFileSync('ffmpeg',['-v','error','-f','lavfi','-i',
   "flite=text='"+line+"':voice=rms",'-af','highpass=f=100,lowpass=f=3600',
   '-ar','8000','-b:a','24k','-f','mp3','-']).toString('base64')
}
function visit(key,prev,gentle,rhythm,mode){
 const scene=stage({...chapter(key,prev,rhythm,gentle,mode),engine:'Story desk'})
 add(scene.opening);add(scene.bridge);add(scene.payoff)
 if(scene.broadcast.choices.length)add(scene.broadcast.choices.join(' or ')+'?')
 for(const child of ({start:['lamp','bell'],lamp:['sail','shore'],bell:['call','listen']}[key]||[]))
   visit(child,scene,gentle,rhythm,mode)
}
for(const gentle of [true,false])for(const rhythm of ['held','regular','unclear'])
 for(const mode of ['dry','rain','silence'])visit('start',null,gentle,rhythm,mode)
writeFileSync(new URL('../demo/broadcast.json',import.meta.url),JSON.stringify(audio)+'\n')
