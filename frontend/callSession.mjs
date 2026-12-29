import {answer,exchange} from './answer.mjs'
import {parts,seat,suggest,restoreSeat,seatAside} from './seat.mjs'
import {cover,editionFile} from './pressing.mjs'
import {reading,takeNote} from './takeNotes.mjs'
import {decide,chapter,stage,recall,motivation,revision,resumeScene,afterword} from './broadcast.mjs'
import script from '../line13.json'
import {ending,splice} from './line13.mjs'
import {wav} from './recording.js'
import {roles} from './episode.mjs'
import {plan,writer} from './improvise.mjs'
import {notes,printEffect} from './soundDesk.mjs'
import {production,beatNote,feedback,casting,recast} from './director.mjs'
import {analyze,mono,renderCall} from './phoneAudio.mjs'
import {callStory} from './callStory.mjs'
import {direction,performance as delivery} from './performance.mjs'

const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
export const hasVoice=!!(Recognition&&window.speechSynthesis&&window.SpeechSynthesisUtterance)
export const canRecord=!!(navigator.mediaDevices?.getUserMedia&&window.MediaRecorder)

export function createCall(ctx,scenes,index,update,hangup){
 let id=0,closed=false,rec=null,stream=null,recorder=null,source=null,timer,watchdog,listenLimit
 let mode='dry'
 let take=null,dark=false,voice=false,muted=false,speaking=false,started=false
 // Only unmodified studio samples live here. Never cache a caller's mix.
 const studio=new Map()
 let loading=null
 const showbook=production()
 const author=writer()
 const recent=[],savedScenes=[]
 function forgetScenes(){clearFork();unpublish();recent.length=0;savedScenes.length=0;lastScene=null}
 let lastScene=null,useQwen=false
 let cueAt=Infinity,playingGenre
 function rememberCue(){
   if(source&&ctx.currentTime>=cueAt)showbook.register(playingGenre)
   cueAt=Infinity
 }
 const story=callStory(scenes.length)
 const valid=n=>n===id&&!closed
 const show=patch=>{if(!closed)update({seat:lastScene?.seat,ending:lastScene?.end,suggestion:take?.role||"steps",texture:parts.find(p=>p[0]===(take?.role||"steps"))[1],broadcast:lastScene?.broadcast,gentle:showbook.gentle,fork,edition,master,artist:story.artist,bed:!!sounds.bed,accent:!!sounds.accent,hasScene:!!lastScene,canRestore:savedScenes.length>1,mode,index,dark,voice,muted,take:take?.rhythm,note:notes[mode]||(take&&feedback(scenes[index].genre,take)),choices:story.options(index),...patch})}
 let sounds={},master=null,renderer=null,edition=0
 function cancelRender(){
   if(renderer){
     renderer.terminate()
     renderer=null
     show({rendering:''})
   }
 }
 function unpublish(){
   cancelRender()
   if(master){URL.revokeObjectURL(master.url);URL.revokeObjectURL(master.cover)}
   master=null
   edition++
 }
 function clearLayer(slot){
   if(!['bed','accent'].includes(slot))return
   unpublish()
   delete sounds[slot]
   idle(roles[slot]+' cleared.')
 }
 function preview(slot){
   const clip=slot==='treated'&&take?printEffect(take.natural,mode):slot==='lead'?take?.natural:sounds[slot]
   if(!clip)return
   const n=cut()
   const node=ctx.createBufferSource()
   node.buffer=ctx.createBuffer(1,clip.length,8000)
   node.buffer.copyToChannel(clip,0)
   node.connect(ctx.destination)
   node.onended=()=>{if(valid(n)){source=null;idle('Ready for your next sound.')}}
   source=node
   node.start()
   show({status:'Solo',line:slot==='treated'?(mode==='dry'?'Original sound · choose an effect to compare':'After effect'):roles[slot],notice:'',listening:false})
 }
 async function studioSignal(signal){
   const res=await fetch('mystery.mp3?v=10',{signal})
   if(!res.ok)throw Error('Missing studio cue')
   const data=await mono(await res.arrayBuffer())
   const start=Math.round(scenes[0].times[1]*8000)
   return data.slice(start,start+8000)
 }
 async function render(artist,pronunciation){
   if(!lastScene||renderer)return
   const n=cut()
   unpublish()
   const revision=edition
   const request=loading=new AbortController()
   const current=()=>valid(n)&&revision===edition&&!request.signal.aborted
   const fail=message=>{
     if(!current())return
     cancelRender()
     idle(message)
     show({rendering:'',notice:message})
   }
   watchdog=setTimeout(()=>fail('Rendering timed out. Please try again.'),110000)
   show({status:'Production',line:'Making your radio edition…',notice:'',listening:false,rendering:'Loading the voice…'})
   try{
     const lead=take?.natural||await studioSignal(request.signal)
     if(!current())return
     const w=renderer=new Worker('episode-worker.js?v=4')
     w.onmessage=({data})=>{
       if(!current()||w!==renderer)return
       if(data.progress)return show({rendering:data.progress})
       if(data.error)return fail(data.error)
       const art=cover(data,lead)
       master={...data,art,cover:URL.createObjectURL(new Blob([art],{type:'image/svg+xml'})),url:URL.createObjectURL(data.blob)}
       cancelRender()
       idle(data.title+' is ready. Listen below or save the WAV.')
     }
     w.onerror=()=>fail('Voice engine unavailable. Please retry.')
     w.postMessage({scene:lastScene,pronunciation,artist:artist||story.artist,clips:{...sounds,lead},personal:!!take,mode})
   }catch{fail('Could not start production. Please retry.')}
 }
 function stopMic(){
   clearTimeout(listenLimit)
   const old=rec
   rec=null
   old?.abort()
   if(recorder?.state==='recording')recorder.stop()
   recorder=null
   stream?.getTracks().forEach(t=>t.stop())
   stream=null
 }
 // Stop output without dropping the first words of a new direction.
 function stopOutput(){
   cancelRender()
   clearTimeout(watchdog)
   loading?.abort();loading=null
   rememberCue()
   if(source){source.onended=null;source.stop();source=null}
   if(speaking){speaking=false;window.speechSynthesis?.cancel()}
 }
 function cut(){
   id++
   clearTimeout(timer)
   stopOutput()
   show({rendering:''})
   stopMic()
   return id
 }
 function tone(freq,delay,length){
   const osc=ctx.createOscillator(),level=ctx.createGain(),at=ctx.currentTime+delay
   osc.frequency.value=freq
   level.gain.setValueAtTime(0,at)
   level.gain.linearRampToValueAtTime(.055,at+.02)
   level.gain.linearRampToValueAtTime(0,at+length)
   osc.connect(level).connect(ctx.destination)
   osc.start(at);osc.stop(at+length)
   return osc
 }
 let bells=[]
 function ring(){
   if(started||closed)return
   bells=[tone(440,0,.36),tone(480,0,.36),tone(440,.48,.36),tone(480,.48,.36)]
   timer=setTimeout(ring,3200)
 }
 function stopRing(){bells.forEach(b=>b.stop());bells=[]}
 function idle(message){
   cut()
   show({status:'Ready',listening:false,line:message})
 }
 function listen(n,retry=true){
   if(!valid(n)||!voice||muted||rec)return
   try{
     const r=new Recognition()
     rec=r
     r.lang='en-US';r.interimResults=false;r.continuous=false
     const current=()=>valid(n)&&rec===r
     let noSpeech=false
     r.onspeechstart=()=>{
       if(!current()||(!speaking&&!source&&!loading))return
       stopOutput()
       show({status:'Your turn',line:'Go ahead. I’m listening.',notice:''})
     }
     r.onresult=e=>{
       if(!current())return
       const q=e.results[0][0].transcript.trim()
       if(q)command(q)
     }
     r.onerror=e=>{
       if(!current())return
       if(e.error==='no-speech'){noSpeech=true;return}
       if(!speaking&&!source&&!loading)show({status:'Ready'})
       voice=false;rec=null
       show({listening:false,notice:'Voice unavailable. Use the buttons or type a direction.'})
     }
     r.onend=()=>{
       if(!current())return
       rec=null
       show({listening:false})
       // A single recognition window can expire before a scene finishes.
       if(noSpeech&&retry&&(speaking||source)){
         timer=setTimeout(()=>listen(n,false),120)
         return
       }
       if(!speaking&&!source&&!loading)show({status:'Ready',notice:'No direction caught. Tap Talk to try again.'})
     }
     r.start()
     listenLimit=setTimeout(()=>{
       if(current()){
         stopMic()
         show({listening:false,notice:'Listening paused. Tap Talk when ready.'})
       }
     },22000)
     show({listening:true})
   }catch{
     rec=null;voice=false
     show({listening:false,notice:'Speech input unavailable. Use the buttons or type.'})
   }
 }
 function ready(n){
   if(!valid(n))return
   clearTimeout(timer)
   show({status:'Ready',listening:!!rec})
   // Keep recognition in progress if the caller started just as the line ended.
   if(!rec)listen(n)
 }
 function say(line,after,cue=''){
   const n=cut()
   show({line,status:'Felix speaking',notice:'',listening:false})
   if(!voice||muted){show({status:'Ready'});return}
   const done=()=>{
     if(!valid(n)||!speaking)return
     speaking=false;clearTimeout(watchdog)
     if(after)after()
     else ready(n)
   }
   try{
     const u=new SpeechSynthesisUtterance(line)
     const gentle=showbook.gentle||/nervous|scared|worried|afraid|gentler|too scary|go easy/i.test(cue)
     const style=delivery(index,/surprise me|give me a scare|make it tense/i.test(cue)?'darker':/joke|cheer me up|bored/i.test(cue)?'funny':cue,dark)
     const read=reading(style,cue,gentle,dark)
     u.lang='en-US';u.rate=read.rate;u.pitch=read.pitch
     u.onend=done
     u.onerror=()=>{if(valid(n)&&speaking){voice=false;idle(line);show({notice:'Read-aloud unavailable. Use the controls below.'})}}
     speaking=true
     watchdog=setTimeout(()=>{if(valid(n))idle('Speech timed out. Try Talk or use the buttons.')},24000)
     speechSynthesis.speak(u)
     if((!after||cue==='recast')&&valid(n)&&speaking)listen(n)
   }catch{voice=false;idle(line)}
 }
 async function play(caption,step=0,preview=false){
   const n=cut(),scene=scenes[index]
   let request
   show({status:'Cueing',line:scene.title+' · '+(dark?'After dark':'Original'),notice:'',listening:false})
   try{
     const url=scene.genre+(dark?'-dark':'')+'.mp3?v=10'
     let samples=studio.get(url)
     if(!samples){
       request=new AbortController()
       loading=request
       listen(n)
       const res=await fetch(url,{signal:request.signal})
       if(!res.ok)throw Error()
       const bytes=await res.arrayBuffer()
       if(!valid(n)||request.signal.aborted)return
       samples=await mono(bytes)
       if(!valid(n)||request.signal.aborted)return
       loading=null
       if(studio.size===2)studio.delete(studio.keys().next().value)
       studio.set(url,samples)
     }
     const node=ctx.createBufferSource()
     node.buffer=renderCall(ctx,samples,take,scene.times[1],mode)
     node.connect(ctx.destination)
     node.onended=()=>{
       if(!valid(n)||source!==node)return
       showbook.register(scene.genre)
       source=null
       if(step===1){
         const from=scene.genre
         index=from==='comedy'?4:1
         const line=recast(from,scenes[index].genre,take)
         if(voice&&!muted)say(mode==='silence'?'Keep the pause. New scene.':line,()=>play(null,2),'recast')
         else play(mode==='silence'?notes.silence:line,2)
         return
       }
       if(step===2)return credits()
       say(story.resume(index,take?.rhythm))
     }
     const offset=preview?Math.max(0,scene.times[1]-.15):0
     node.start(0,offset)
     source=node
     playingGenre=scene.genre
     cueAt=ctx.currentTime+scene.times[1]-offset
     show({status:step?'On air · '+step+' of 2':'On air',line:caption||notes[mode]||((take?(take.rhythm==='unclear'?'Your sound':'Your knocks'):'Studio knocks')+' · '+scene.title+' · '+(dark?'After dark':'Original'))})
     listen(n)
   }catch{if(valid(n)&&!request?.signal.aborted)idle('Couldn’t load the scene. Tap Replay to retry.')}
 }
 async function record(slot='lead',seconds=2){
   if(muted||!canRecord)return
   const n=cut()
   show({status:'Microphone',line:'Allow microphone access. Knock, clap, snap or rustle paper after the beep.',listening:false,notice:''})
   try{
     watchdog=setTimeout(()=>{if(valid(n))idle('Microphone timed out. Tap Record knocks to retry.')},20000)
     const input=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:false}})
     if(!valid(n)){input.getTracks().forEach(t=>t.stop());return}
     clearTimeout(watchdog)
     stream=input
     const chunks=[],r=new MediaRecorder(stream)
     recorder=r
     r.ondataavailable=e=>{if(valid(n))chunks.push(e.data)}
     r.onerror=()=>{if(valid(n))idle('Recording failed. Try again or use studio knocks.')}
     r.onstop=async()=>{
       if(!valid(n))return
       stopMic()
       show({status:'Mixing',line:'Checking the timing of your knocks…'})
       try{
         const samples=await mono(await new Blob(chunks,{type:r.mimeType}).arrayBuffer())
         if(!valid(n))return
         const next=analyze(samples,seconds)
         unpublish()
         if(slot==='bed'||slot==='accent'){
           sounds[slot]=next.natural
           idle(roles[slot]+' saved. Play it solo or hear it in the episode.')
           return
         }
         next.role=suggest(next.natural)
         next.beat=beatNote(next,take)
         showbook.reset()
         forgetScenes()
         mode=next.suggestion
         take=next
         story.forgetLines()
         dark=take.rhythm==='held'
         if(voice)say(notes[mode]||feedback(scenes[index].genre,take),play)
         else play()
       }catch(e){if(valid(n))idle(e.message.startsWith('Too quiet')?e.message:'Try another recording or use studio knocks.')}
     }
     tone(780,0,.12)
     timer=setTimeout(()=>{
       if(!valid(n))return
       try{
         r.start()
         show({status:'Recording',line:slot==='lead'?'Knock, snap, clap or rustle paper now.':roles[slot]+' · Make your sound now.'})
         timer=setTimeout(()=>{if(valid(n))stopMic()},seconds*1000)
       }catch{idle('Couldn’t start recording. Try studio knocks.')}
     },220)
   }catch{if(valid(n))idle('Microphone unavailable. Tap Studio knocks to play without recording.')}
 }
 // The model supplies prose only. The actual cue always comes from the audio desk.
 let dialogue
 async function loadDialogue(request){
   if(!dialogue){
     const res=await fetch('broadcast.json?v=2',{signal:request.signal})
     if(!res.ok)throw Error()
     const pack=await res.json()
     if(request.signal.aborted)return null
     dialogue=pack
   }
   return dialogue
 }
 async function broadcastTrack(scene,signal,pack){
   if(!pack)throw Error('Missing dialogue')
   const {pages,choices}=scene.broadcast
   const {resolution}=pages.at(-1)
   const keys=[scene.opening,scene.bridge,resolution]
   if(choices.length)keys.push(choices.join(' or ')+'?')
   const parts=await Promise.all(keys.map(line=>mono(Uint8Array.from(atob(pack[line]),c=>c.charCodeAt(0)).buffer)))
   parts.splice(1,0,signal)
   const length=parts.reduce((sum,a)=>sum+a.length+1200,0)
   const out=ctx.createBuffer(1,length,8000)
   let offset=0
   for(const part of parts){
     out.copyToChannel(part,0,offset)
     offset+=part.length+1200
   }
   return out
 }
 async function performScene(scene,decision=false){
   const n=cut()
   show({status:scene.engine,line:scene.opening,notice:'',listening:false})
   const request=loading=new AbortController()
   watchdog=setTimeout(()=>{if(valid(n))idle(scene.opening+' '+scene.line)},12000)
   try{
     // Start both audio downloads together. A cut cancels both requests.
     const narrated=scene.broadcast&&(!voice||muted)
     const [samples,pack]=await Promise.all([
       take?new Float32Array(8000):studioSignal(request.signal),
       narrated?loadDialogue(request):null
     ])
     if(!valid(n)||request.signal.aborted)return
     const node=ctx.createBufferSource()
     let buffer
     const primary=renderCall(ctx,samples,take,0,mode)
     if(sounds.bed||sounds.accent||take){
       const intro=sounds.bed?Math.round(sounds.bed.length*.8):0
       const signal=take?printEffect(take.natural,mode):primary.getChannelData(0)
       const offset=intro+signal.length+1200
       const track=new Float32Array(Math.max(sounds.bed?.length||0,sounds.accent?offset+sounds.accent.length:intro+signal.length))
       if(sounds.bed)track.set(sounds.bed.map(v=>v*.42))
       signal.forEach((v,i)=>{track[intro+i]=Math.max(-1,Math.min(1,v+track[intro+i]))})
       if(sounds.accent)track.set(sounds.accent,offset)
       buffer=ctx.createBuffer(1,track.length,8000)
       buffer.copyToChannel(track,0)
     }else buffer=primary
     let reply
     if(scene.seat&&scene.end){
       const lead=take?.natural||samples
       reply=answer(scene.end,!!take,lead)
       const pair=exchange(lead,reply)
       buffer=ctx.createBuffer(1,pair.length,8000)
       buffer.copyToChannel(pair,0)
     }
     if(narrated){
       buffer=await broadcastTrack(scene,buffer.getChannelData(0),pack)
       if(!valid(n)||request.signal.aborted)return
     }
     loading=null
     clearTimeout(watchdog)
     node.buffer=buffer
     node.connect(ctx.destination)
     const startCue=()=>{
       const turn=id
       source=node;cueAt=Infinity
       show({line:narrated?scene.opening+' '+scene.line:scene.opening,notice:narrated&&scene.engine!=='Story desk'?'AI detail in captions and WAV. Studio narration plays the scripted lines.':'',status:scene.engine+' · '+(mode==='silence'?'Pause':take?'Your take':'Studio take')})
       node.onended=()=>{
         if(!valid(turn)||source!==node)return
         source=null
         if(reply){
           const line=reply.label+' '+(decision?scene.payoff:scene.line)
           say(line,null,'reveal')
           if(!voice||muted)show({line:decision?line:scene.opening+' '+line})
         }else if(scene.broadcast){
           const notice=scene.engine+(scene.reason?' · '+scene.reason:'')+(narrated&&scene.engine!=='Story desk'?' · AI detail in captions and WAV':'')
           if(voice&&!muted)say(scene.line,null,scene.line.endsWith('?')?'question':'reveal')
           else idle(scene.opening+' '+scene.line)
           show({notice})
         }else if(voice&&!muted){
           say(scene.line,null,scene.line.endsWith('?')?'question':'reveal')
           show({notice:scene.engine+(scene.reason?' · '+scene.reason:'')+' · Say “another take” or “replay”.'})
         }else{
           idle(scene.opening+' '+scene.line)
           show({notice:scene.engine+(scene.reason?' · '+scene.reason:'')+' · Try another take or replay.'})
         }
       }
       if(reply)show({status:'Nell answers',line:reply.label,notice:'Listen for the original sound, then the reply.'})
       node.start();listen(turn)
     }
     if(!decision&&voice&&!muted)say(scene.opening,startCue,'recast')
     else startCue()
   }catch{if(valid(n)&&!request.signal.aborted)idle('Audio unavailable. '+scene.opening+' '+scene.line)}
 }
 async function improvise(idea,key){
   clearFork()
   const n=cut()
   const request=loading=new AbortController()
   const progress=line=>{if(valid(n)&&!request.signal.aborted)show({line})}
   unpublish()
   show({status:'Improvising',line:useQwen?'Preparing Qwen…':'Checking for an installed language model…',notice:'',listening:false})
   listen(n)
   const draft=key?chapter(key,lastScene,take?.rhythm,showbook.gentle,mode):plan(idea,mode,take?.rhythm,dark,showbook.gentle,recent)
   let scene=await author.write(draft,lastScene?.line||'',useQwen,request.signal,progress)
   if(!valid(n)||request.signal.aborted)return
   loading=null
   recent.push(scene.payoff)
   if(recent.length>5)recent.shift()
   if(key)scene=stage(scene)
   else if(scene.engine!=='Story desk')scene.line=scene.bridge+' '+scene.line
   savedScenes.push({scene,mode})
   if(savedScenes.length>5)savedScenes.shift()
   lastScene=scene
   return performScene(scene)
 }
 async function tomorrow(){
   const draft=afterword(lastScene)
   if(!draft)return say('We have a choice to make first. '+lastScene.broadcast.choices.join(' or ')+'?')
   const n=cut()
   const request=loading=new AbortController()
   show({status:'Improvising',line:'One morning later…',notice:''})
   listen(n)
   const reply=await author.write(draft,lastScene.line,useQwen,request.signal,line=>{
     if(valid(n))show({line})
   })
   if(!valid(n)||request.signal.aborted)return
   loading=null
   say(reply.line)
   show({notice:reply.engine+' · Afterword only. Your recording is unchanged.'})
 }
 function credits(){
   if(mode==='silence')return say('That’s a wrap! A moment of silence, directed by '+(story.artist||'you')+'.')
   say(showbook.credits(story.artist,!!take))
 }
 let fork=null
 function clearFork(){
   if(fork?.url)URL.revokeObjectURL(fork.url)
   fork=null
 }
 async function mystery(choice){
   const n=cut()
   clearFork()
   lastScene=null;unpublish()
   const rhythm=take?.rhythm||'regular'
   const key=ending(rhythm,choice)
   const request=loading=new AbortController()
   show({status:'Line 13',line:'Connecting to the lighthouse…',notice:'',listening:false})
   watchdog=setTimeout(()=>{if(valid(n))idle('Line busy. Try Line 13 again.')},15000)
   try{
     const res=await fetch('line13.json?v=1',{signal:request.signal})
     if(!res.ok)throw Error()
     const clips=await res.json()
     const lines=await Promise.all(['opening',rhythm,key].map(k=>
       mono(Uint8Array.from(atob(clips[k]),c=>c.charCodeAt(0)).buffer)))
     const signal=take?.natural||await studioSignal(request.signal)
     if(!valid(n))return
     clearTimeout(watchdog)
     loading=null
     const {track,decision}=splice(lines,signal)
     const node=ctx.createBufferSource()
     node.buffer=ctx.createBuffer(1,track.length,8000)
     node.buffer.copyToChannel(track,0)
     node.connect(ctx.destination)
     const line=choice?script[key]:[script.opening,script[rhythm],script.choice].join(' ')
     fork={choice,rhythm,line,url:choice?URL.createObjectURL(wav(track,8000)):null}
     node.onended=()=>{
       if(!valid(n))return
       source=null
       ready(n)
     }
     source=node
     node.start(0,choice?decision/8000:0)
     show({status:'Line 13',line,notice:choice?'The full play is ready to save.':'Choose the next move.'})
     if(voice&&!muted)listen(n)
   }catch{
     if(valid(n)){clearFork();idle('The lighthouse is offline. Retry Line 13.')}
   }
 }
 function command(raw){
   if(closed||!started||!raw.trim())return
   rememberCue()
   const branch=lastScene?.broadcast?.choices
   const q=direction(revision(raw.slice(0,180)),branch?.length?branch:story.options(index))
     .replace(/^(?:wait|hold on|actually|stop|cut)[, .!]+(?=switch to |play |try |replay|make |go on|change to |record again|after dark|original|turn |take me to |follow the knocks)/i,'')
   show({notice:''})
   if(/^(?:start |play )?(?:the )?last broadcast$/i.test(q))return improvise('', 'start')
   const aside=seatAside(lastScene,q,!!take)
   if(aside)return say(aside,null,/laugh|joke|mood/i.test(q)?'joke':'recast')
   const restore=restoreSeat(q)
   const ending=lastScene?.seat&&/^(?:go home|go home please|home|stay|stay on air)$/i.test(q)
   if(restore||ending||/^(?:the last seat|soundcast|cast my sound)$/i.test(q)){
     const scene=restore||seat(ending?lastScene.seat:take?.role||'steps',ending?(/home/i.test(q)?'home':'stay'):'')
     clearFork();unpublish()
     if(!ending)mode=({rain:'rain',wire:'sparks',steps:'footsteps'})[scene.seat]||'dry'
     savedScenes.push({scene,mode})
     if(savedScenes.length>5)savedScenes.shift()
     lastScene=scene
     return performScene(scene,!!ending)
   }
   const note=takeNote(savedScenes,q)
   if(note&&lastScene===savedScenes.at(-1)?.scene)return say(note)
   const bookmark=q.match(/^resume (?:at )?(lamp|bell)$/i)
   if(bookmark){
     forgetScenes()
     for(const scene of resumeScene(bookmark[1].toLowerCase(),take?.rhythm,showbook.gentle,mode)){
       savedScenes.push({scene,mode})
       lastScene=scene
     }
     return performScene(lastScene)
   }
   if(lastScene?.broadcast){
     if(/^(?:what happens next|the next morning|one day later|tomorrow|and then|afterword)$/i.test(q))return tomorrow()
     if(/^(?:bookmark|save my place|remember this place)$/i.test(q)){
       const route=lastScene.broadcast.path[0]
       return say(route?'Next time, say resume '+(route.includes('lamp')?'lamp':'bell')+'. That brings back act two. Your sounds stay private.':'Choose the lamp or bell first.')
     }
     if(/^(?:help|what are my options|what can i do|say that again)$/i.test(q))
       return say(lastScene.broadcast.choices.length?'Your cue. '+lastScene.broadcast.choices.join(' or ')+'?':'That is a wrap. Say rewind to change the ending.')

     if(/^(?:first|second|first one|second one|one|two)$/i.test(raw.trim())&&!lastScene.broadcast.choices.length)return say('That was the last act. Rewind to try a different ending.')
     if(/^(?:call me |my name is |forget my name|who am i|what.s my name|do you remember me)/i.test(q)){
       unpublish()
       return say(story.reply(index,q,take?.rhythm))
     }
     if(/^(?:rewind|go back)$/i.test(q)&&lastScene.broadcast.path.length)return command('Previous take')
     const next=decide(lastScene,raw.replace(/^(?:hey )?felix[, ]+/i,''))||decide(lastScene,q)
     if(next)return improvise('',next)
     if(/^(?:why|what changed|why did that happen|how does pip feel|what does pip want|what should i do|i don.t know)$/i.test(q))return say(motivation(lastScene))
     if(/^(?:what do you remember|who is pip|recap|what happened|remember my choices)$/i.test(q))return say(recall(lastScene))
     if(/^(?:make it gentler|go easy on me|too scary|i.m scared|i am scared|make it tense|i.m brave)$/i.test(q)){
       const soft=!/brave|tense/i.test(q)
       showbook.react(soft?'make it gentler':'make it tense')
       return say(soft?'We can slow down. I’ll stay with you and Pip.':'All right. Let’s see what Pip does next.')
     }
     if(/^(?:go on|help|what now|what are my choices)$/i.test(q)){
       const options=lastScene.broadcast.choices
       return say(options.length?'Say '+options.join(' or ')+'.':'That’s our ending. Rewind, or produce all three acts.')
     }
     if(/^(?:another take|improvise again)$/i.test(q))return performScene(lastScene)
     if(/^(?:who|what|why|when|where|how)\b/i.test(q)&&!/^what if we were in /i.test(q))
       return say(motivation(lastScene))
   }
   if(/^(?:play |start )?line (?:13|thirteen)[.!?]?$/i.test(q))return mystery()
   const pick=q.match(/^(answer|trace)(?: it| the call)?[.!?]?$/i)
   if(fork&&pick)return mystery(pick[1].toLowerCase())
   const layer=q.match(/^(record|play|clear) (?:my )?(atmosphere|reply)$/i)
   if(layer){
     const slot=layer[2].toLowerCase()==='reply'?'accent':'bed'
     if(layer[1].toLowerCase()==='play')return preview(slot)
     if(layer[1].toLowerCase()==='record')return record(slot)
     return clearLayer(slot)
   }
   if(/^(?:previous take|undo take|go back one take)$/i.test(q)){
     if(savedScenes.length<2)return say('Give me another take first.')
     unpublish()
     savedScenes.pop()
     recent.splice(0,recent.length,...savedScenes.map(entry=>entry.scene.payoff))
     const saved=savedScenes.at(-1)
     mode=saved.mode
     clearFork()
     lastScene=saved.scene
     return performScene(lastScene)
   }
   if(lastScene?.seat&&/^(?:another take|improvise again)$/i.test(q))return command('seat '+lastScene.seat)
   if(lastScene&&/^(?:another take|improvise again)$/i.test(q))return improvise(lastScene.idea)
   if(lastScene&&/^(?:recap|what happened|what just happened|what did we make)[?.!]?$/i.test(q)){
     return say([lastScene.opening,lastScene.bridge,lastScene.payoff].join(' '))
   }
   const keep=q.match(/^keep (?:the |my )?([a-z]+)(?:,? (?:but )?(?:move|switch|take us|go|set it) (?:to|in) (.+))?[.!?]?$/i)
   if(lastScene?.prop&&keep&&keep[1].toLowerCase()===lastScene.prop)
     return improvise(keep[2]?keep[2]+' with a '+lastScene.prop:lastScene.idea)
   const unexpected=q.match(/^(?:make it about|imagine|what if we were in|put us in|move us to) (.{2,120})$/i)
   if(unexpected)return improvise(unexpected[1])
   const pitch=q.replace(/^(?:wait|actually|hold on)[, ]+/i,'').match(/^(?:improvise|make (?:it|this) a scene|set (?:it|this) in|take us to|rewrite)(?: +(.+))?$/i)
   if(pitch||/\bmake (?:this|it) a scene (?:inside|in) /i.test(q))return improvise(pitch?(pitch[1]||'a submarine'):q)
   if(lastScene&&/^(?:replay|play it again|play again)$/i.test(q))return performScene(lastScene)
   if(!/^(?:stop|pause|wait|cut|hold on|mute|hang on)$/i.test(q)){
     unpublish()
     lastScene=null
   }
   const effect=q.match(/^(?:sound effect |make it |add |use )(rain|sparks|footsteps|applause|silence|dry|original sound)$/i)
   if(effect){
     mode=effect[1].toLowerCase().replace('original sound','dry')
     return play(null,0,true)
   }
   if(/^forget me$/i.test(q)){forgetScenes();showbook.clear()}
   showbook.react(q)
   if(/^(?:roll (?:the )?credits|credits|wrap it up|that.s a wrap)$/i.test(q))return credits()
   if(/^(?:quick show|start the show|show me how)$/i.test(q))return play(null,1)
   if(/^(?:bring it back|connect the scenes|what was that sound|remember that sound)$/i.test(q))return say(showbook.callback(scenes[index].genre,story.artist))
   if(/^i(?:’m|'m| am) (?:ready|excited|brave)$/i.test(q))return say('Places, everyone! '+story.options(index).join(' or ')+'?')
   if(/^(hang up|end call|goodbye)$/i.test(q))return hangup()
   if(/^(stop|pause|cut|hold on|wait|one second|hang on)$/i.test(q)){
     idle('Cut. Give me a new direction.')
     ready(id)
     return
   }
   if(/^mute( mic)?$/i.test(q))return mute()
   if(/^(record|record again|record knocks|my knocks)$/i.test(q)){
     if(!canRecord||muted)return idle('Recording unavailable. Try studio knocks or unmute the microphone.')
     return record()
   }
   if(/^(erase|erase take|erase my take)$/i.test(q)){
     sounds={};forgetScenes();showbook.reset();story.forgetLines();take=null;mode='dry';dark=false
     return say('Your take is erased. Say replay for the studio knocks.')
   }
   if(/^(studio knocks|use yours)$/i.test(q)){forgetScenes();showbook.reset();story.forgetLines();take=null;mode='dry';dark=false;return play()}
   if(/^(play|replay|play again|play it again|play the scene)$/i.test(q))return play()
   if(/^(after dark|darker ending|make it darker|original|original ending|less scary)$/i.test(q)){
     dark=!/original|less scary/i.test(q);return play()
   }
   if(notes[mode]&&/^(?:what did you hear|how did i do|what did i record)$/i.test(q))return say(notes[mode])
   if(/^(?:how did i do|what did you hear|director['’]s note|what changed)$/i.test(q)){
     return say(take?feedback(scenes[index].genre,take):'Give me three knocks and I’ll listen for the pause. Say “record knocks”.')
   }
   const role=casting(q)
   if(role){
     const from=scenes[index].genre
     index=scenes.findIndex(s=>s.genre===role)
     if(from===role)return play()
     const line=mode==='silence'?notes.silence:recast(from,role,take)
     if(voice&&!muted)return say(line,play,'recast')
     return play(line)
   }
   const target=scenes.findIndex(s=>new RegExp('^(?:(?:switch to|play|try|change to) )?'+s.genre+'$','i').test(q))
   if(target>=0){index=target;return play()}
   say(story.reply(index,q,take?.rhythm),null,q)
 }
 function keypad(key){
   if(!started||closed||!/^([0-9*#])$/.test(key))return
   cut()
   const pos='123456789*0#'.indexOf(key)
   tone([697,770,852,941][Math.floor(pos/3)],0,.075)
   tone([1209,1336,1477][pos%3],0,.075)
   if(key==='1')return record('lead',3)
   if(key==='0'){
     voice=false
     story.clear()
     return command('Erase take')
   }
   if(key==='#'){
     if(!hasVoice||muted)return
     voice=!voice
     idle(voice?'Listening. Try “improvise a submarine rescue”.':'Voice off. Use the keypad or type a direction.')
     if(voice)listen(id)
     return
   }
   if(key==='2'){
     sounds={}
     return command('Studio knocks')
   }
   if(key==='3')return command('Replay')
   if(key==='*')return command('Cut')
   if(key==='9')return command(dark?'Original':'After dark')
   return command(['mystery','comedy','fantasy','western','space'][Number(key)-4])
 }
 function mute(){
   muted=!muted
   if(muted&&source){stopMic();show({listening:false,notice:'Microphone muted.'});return}
   if(!muted&&source){show({notice:''});listen(id);return}
   idle(muted?'Microphone muted. The controls still work.':'Microphone available. Tap Talk or Record knocks.')
 }
 return {
   ring,command,keypad,mute,record,render,clearLayer,preview,
   saveEdition(){if(master&&lastScene)editionFile(master,lastScene,master.art)},
   resetMix(){if(loading)idle('Ready.');unpublish();show({rendering:''})},
   pauseForPlayer(){cut();show({status:'Playback',listening:false})},
   setQwen(enabled){
     useQwen=enabled
     if(!enabled){idle('Qwen off. Installed browser AI or the story desk will take the next scene.');author.stop()}
   },
   answer(withVoice,quick=false){
     if(started)return
     started=true;stopRing();cut();voice=withVoice
     show({started:Date.now()})
     if(quick==='broadcast')return improvise('', 'start')
     if(quick)return play(null,1)
     if(voice)say('Felix here. You’re my sound artist. After the beep, knock three times or rustle paper for rain. Delay the last knock for a darker ending.',record)
     else idle('Felix here. Try three knocks, one snap, a clap or rustling paper. Or choose an effect for my studio take.')
   },
   talk(){if(!muted&&hasVoice){voice=true;idle('Your turn. Try “switch to space” or “replay”.');listen(id)}},
   close(){closed=true;cut();author.stop();sounds={};forgetScenes();studio.clear();stopRing();take=null;showbook.clear();story.clear();ctx.close().catch(()=>{})}
 }
}
