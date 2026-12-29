import {answer} from './answer.mjs'
import {speak} from './voice.mjs'
import {mix,script,slots,rate} from './episode.mjs'
import {wav} from './recording.js'

async function voice(){
 const expected='f975276f4f2a6de78613f197533aac2167d181b77020866d142d594bcc2a0e80'
 for(const host of ['https://cdn.jsdelivr.net/npm','https://unpkg.com']){
   try{
     const result=await fetch(host+'/@echogarden/flite-wasi@0.1.1/flite.wasm',
       {credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(45000)})
     if(!result.ok)continue
     const bytes=await result.arrayBuffer()
     const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))
     if(Array.from(hash,v=>v.toString(16).padStart(2,'0')).join('')===expected)
       return await WebAssembly.compile(bytes)
   }catch{}
 }
 throw Error('Voice download failed. Check your connection and retry.')
}
self.onmessage=async({data:{scene,artist,clips,mode,pronunciation,personal}})=>{
 try{
   const module=await voice()
   const {title,who,lines}=script(scene,artist,clips,pronunciation)
   const reply=scene.seat&&scene.end?answer(scene.end,personal,clips.lead):null
   if(reply)lines.splice(lines.indexOf('echo'),0,reply.label)
   const parts=[]
   for(const line of lines){
     postMessage({progress:'Scoring sound '+(parts.length+1)+' of '+lines.length})
     parts.push(slots.includes(line)||line==='echo'?line:await speak(module,line))
   }
   const track=mix(parts,clips,mode,reply)
   const filename=(title+' by '+who).toLowerCase().replace(/[^a-z0-9]+/g,'-')+'.wav'
   postMessage({blob:wav(track,rate),filename,title,who,duration:track.length/rate})
 }catch(e){
   postMessage({error:e.message.startsWith('Voice download')?e.message:'Could not render this episode. Please retry.'})
 }
}
