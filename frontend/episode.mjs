import {exchange} from './answer.mjs'
import {printEffect} from './soundDesk.mjs'

export const rate=16000
export const slots=['lead','bed','accent']
export const roles={lead:'Signal',bed:'Atmosphere',accent:'Reply'}
const titles={pip:'The Last Broadcast',submarine:'The Last Echo',conductor:'Platform Zero',fox:'The Door in the Oak',
 judge:'A Feather in Evidence',astronaut:'The Other Earth',dragon:'The Last Candle',
 puppet:'An Empty House',baker:'The Floating Bakery'}
export function credit(text){
 return text.replace(/[^a-zA-Z0-9 '-]/g,'').trim().slice(0,32)||'our guest artist'
}
export function script(scene,artist,clips,pronunciation=""){
 const title=scene.title||titles[scene.actor]||'The Hidden Signal'
 const who=credit(artist)
 const spoken=credit(pronunciation.trim()||who)
 const lines=['Foley and Company presents, '+title+'.','I am Felix. Keep your ears open. Every sound has a part to play.',
   ...(clips.bed?['Listen closely. This is where our story begins.','bed']:[]),
   ...(scene.broadcast?scene.broadcast.pages.slice(0,-1).flatMap(p=>[p.opening,'lead',p.bridge,p.payoff]):[]),
   scene.opening,'lead',scene.bridge,
   ...(clips.accent?['And then, something answers.','accent']:[]),
   scene.payoff,'echo','Sound design by '+spoken+'. Directed and performed by Felix.','Until next time, keep listening.']
 return {title,who,lines}
}
// An isolated signal, a low ambient bed under the opening and a dry reply.
// Retain the recording even when the director chose a dramatic pause.
export function mix(parts,clips,mode,reply){
 const layers=[]
 let at=rate*.22
 function place(samples,gain=1,offset=0){
   layers.push({at:Math.round(at+offset*rate),samples,gain})
 }
 const cue=slot=>cueFrom8k(clips[slot])
 function cueFrom8k(source){
   if(!source?.length)throw Error('Missing cue')
   const out=new Float32Array(source.length*2)
   for(let i=0;i<source.length;i++){
     out[i*2]=source[i]
     out[i*2+1]=(source[i]+(source[i+1]??0))*.5
   }
   return out
 }
 for(const part of parts){
   if(part==='echo'&&reply){
     const pair=cueFrom8k(exchange(clips.lead,reply))
     place(pair)
     at+=pair.length+rate*.32
   }else if(part==='echo'){
     const signal=cue('lead')
     place(signal,.55)
     place(signal,.22,.32)
     at+=signal.length+rate*.65
   }else if(typeof part==='string'){
     const dry=cue(part)
     if(part==='bed'){
       place(dry,.72)
       for(let i=1;i<=3;i++)place(dry,.115,i*dry.length/rate)
     }else if(part==='lead'&&mode!=='dry'){
       const wet=printEffect(clips.lead,mode)
       place(cueFrom8k(wet),.9)
     }else place(dry,.9)
     at+=dry.length+rate*.32
   }else{
     place(part)
     at+=part.length+rate*.2
   }
 }
 const track=new Float32Array(Math.ceil(Math.max(at,...layers.map(x=>x.at+x.samples.length))))
 for(const {samples,gain,at} of layers){
   for(let i=0;i<samples.length;i++)track[at+i]+=samples[i]*gain
 }
 let peak=.96
 for(const sample of track)peak=Math.max(peak,Math.abs(sample))
 for(let i=0;i<track.length;i++)track[i]*=.94/peak
 return track
}
