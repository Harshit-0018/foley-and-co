import Guide from './Guide'
import {direction,performance as delivery,playScore} from './performance.mjs'
import {instant,installed,options} from './instant.mjs'
import {clearModels} from '../demo/model-cache.js'
import {rehearsal,review} from './story.mjs'
import {useEffect,useRef,useState} from 'react'

const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition
const guidance=[
 'Tap the underside of a wooden table. Leave a breath before the last knock, as if someone inside is waiting for an answer.',
 'Use a spoon against an empty egg carton. Give the last tap a little extra weight. That’s the judge’s gavel.',
 'Tap a teacup lightly with a teaspoon. Stop the ringing with your finger. Our knight just shut his visor.',
 'Tap a cardboard tube with two fingers. Speed up the rhythm until you can almost see the train pulling in.',
 'Knock on an empty shoebox, then cover it with a towel and try again. Which sounds more like a parcel in orbit?'
]
export default function Felix({suspended,playCut,hear,direct,dark,i,choose,mix,busy,player,muted,playing}){
 const [guided,guide]=useState(false)
 useEffect(()=>guide(false),[i,busy,mix])
 const [native,available]=useState(false),[saved,cache]=useState('')
 const local=useRef(null)
 useEffect(()=>{installed().then(available);return ()=>local.current?.abort()},[])
 const [model,pick]=useState('qwen')
 const [phase,set]=useState('off'),[progress,report]=useState(''),[input,edit]=useState('')
 const [log,show]=useState([]),[voice,talk]=useState(false)
 const [listening,listen]=useState(false),[note,notify]=useState('')
 const worker=useRef(),timer=useRef(),mic=useRef(),history=useRef([]),box=useRef(),audible=useRef(false)
 const [effects,setEffects]=useState(false)
 const audio=useRef(null),cutMusic=useRef(null),speechTimer=useRef(),switching=useRef(null)
 const locked=busy||listening||phase==='thinking'
 const scene=scenes[i]
 const takes=useRef(null),pending=useRef(null),current=useRef(i)
 if(!takes.current)takes.current=scenes.map((_,n)=>rehearsal(n))
 current.current=i
 useEffect(()=>{
   if(switching.current!==i)silence()
   switching.current=null
   if(pending.current&&pending.current.index!==i)stop('Scene changed. Enable AI again for open questions.')
 },[i])
 useEffect(()=>{if(location.hash==='#felix')document.getElementById('felix').scrollIntoView()},[])
 audible.current=voice&&!muted&&!playing&&!busy&&!listening
 function silence(){
   cutMusic.current?.();cutMusic.current=null
   clearTimeout(speechTimer.current)
   if(mic.current){const r=mic.current;mic.current=null;listen(false);r.abort()}
   window.speechSynthesis?.cancel()
 }
 useEffect(()=>{if(playing||busy||muted)silence()},[playing,busy,muted])
 useEffect(()=>()=>{silence();audio.current?.close();clearTimeout(timer.current);worker.current?.terminate()},[])
 useEffect(()=>{if(box.current)box.current.scrollTop=box.current.scrollHeight},[log,guided])
 async function toggleScore(){
   if(effects){cutMusic.current?.();setEffects(false);return}
   try{
     audio.current??=new AudioContext()
     await audio.current.resume()
     setEffects(true);notify('')
   }catch{notify('Music unavailable. You can still use the story desk.')}
 }
 function say(text,index,label){
   const question=history.current.at(-2)?.content||''
   const score=delivery(index,question,dark)
   const music=effects&&audio.current?.state==='running'&&!muted&&!busy&&player.current.paused&&label!=='Felix · studio guide'
   if(music){
     cutMusic.current?.()
     cutMusic.current=playScore(audio.current,score)
   }
   if(!voice||muted||busy||!player.current.paused||!window.speechSynthesis)return
   const synth=window.speechSynthesis
   synth.cancel()
   const line=new SpeechSynthesisUtterance(text)
   line.lang='en-US'
   line.rate=score.rate
   line.pitch=score.pitch
   line.voice=synth.getVoices().find(v=>v.localService&&v.lang.startsWith('en'))||null
   line.onerror=e=>{if(!['interrupted','canceled'].includes(e.error))notify('Read-aloud unavailable. Follow the text here.')}
   if(music)speechTimer.current=setTimeout(()=>{if(audible.current)synth.speak(line)},score.times[2]*1000+130)
   else synth.speak(line)
 }
 function add(role,text,label,index=current.current,cued=false,engine=''){
   const entry={role,content:text,label,index,cued,engine:engine||(label==='Felix · AI'?(model==='light'?'SmolLM2':'Qwen2.5'):null)}
   history.current=[...history.current.slice(-11),entry]
   show(history.current)
   if(role==='assistant')say(text,index,label)
 }
 function stop(message=''){
   local.current?.abort();local.current=null
   clearTimeout(timer.current);worker.current?.terminate();worker.current=null
   pending.current=null;set('off');report('');notify(message)
 }
 function recover(message){
   const job=pending.current
   stop(message)
   if(job&&job.index===current.current){
     add('assistant',instant(job.index,job.q)||takes.current[job.index].fallback(),'Felix · story desk',job.index)
   }
 }
 function enable(){
   if(location.protocol==='file:'){notify('Open the hosted demo or localhost for AI. Studio tips work offline.');return}
   set('loading');cache('');notify('');report('Loading the model…')
   const fail=()=>recover('AI unavailable. The story desk is still open.')
   try{
     const w=new Worker('felix-worker.js?v=3',{type:'module'})
     worker.current=w
     timer.current=setTimeout(fail,600000)
     w.onerror=()=>{if(worker.current===w)fail()}
     w.onmessage=({data:d})=>{
       if(worker.current!==w)return
       if(d.failed)return fail()
       if(d.cache){cache(d.cache);return}
       if(d.mb!=null){report('Loaded '+d.mb+' MB of model data');return}
       clearTimeout(timer.current);report('');set('ready');
       const job=pending.current
       pending.current=null
       if(job&&job.index===current.current){
         const text=review(d.text||'',job.q,job.previous,d.lead)
         add('assistant',text||takes.current[job.index].fallback(),text?'Felix · AI':'Felix · story desk',job.index,!!(text&&d.lead))
       }
     }
     w.postMessage({load:true,model})
   }catch{fail()}
 }
 async function useInstalled(messages,job){
   const controller=new AbortController()
   local.current=controller
   let session
   const finish=text=>{
     if(pending.current!==job)return
     clearTimeout(timer.current)
     pending.current=null;local.current=null;set('off')
     if(job.index!==current.current)return
     const line=review(text,job.q,job.previous)
     if(line)add('assistant',line,'Felix · AI',job.index,false,'Browser')
     else add('assistant',instant(job.index,job.q)||takes.current[job.index].fallback(),'Felix · story desk')
   }
   timer.current=setTimeout(()=>{controller.abort();finish('')},15000)
   try{
     if(!await installed()||controller.signal.aborted)return finish('')
     session=await globalThis.LanguageModel.create({...options,signal:controller.signal})
     if(controller.signal.aborted)return
     finish(await session.prompt(messages.map(x=>x.role+' — '+x.content).join('\n'),{signal:controller.signal}))
   }catch{finish('')}finally{session?.destroy?.()}
 }
 function ask(raw){
   const q=direction(raw.slice(0,240),takes.current[i].options())
   if(!q||locked)return
   silence();player.current.pause();edit('');notify('')
   if(/^(stop|cut|pause|hold on)[.!]?$/i.test(q)){notify('Cut. Ready for your next direction.');return}
   if(/^(?:play|hear|replay) (?:the )?ending$/i.test(q)){if(muted)notify('The player is muted.');hear();return}
   if(/^(?:repeat|say that again|repeat that)$/i.test(q)){
     const previous=history.current.findLast(m=>m.index===i&&m.role==='assistant')
     if(previous){add('user',q,'You');return add('assistant',previous.content,previous.label,i,previous.cued,previous.engine)}
   }
   const target=scenes.findIndex(s=>new RegExp('\\b'+s.genre+'\\b','i').test(q))
   const reply=t=>add('assistant',t,'Felix · studio guide')
   const prior=history.current.filter(m=>m.index===i).slice(-6)
   add('user',q,'You')
   if(target>=0&&(/^(switch|change|try|select|go|play|take|let.s|show|make)/i.test(q)||q.toLowerCase()===scenes[target].genre)){
     switching.current=target!==i?target:null;choose(target);return add('assistant','Cue '+scenes[target].title+'. '+guidance[target],'Felix · studio guide',target)
   }
   if(/^(give me a )?(sound tip|studio tip|help me with this scene)/i.test(q))return reply(guidance[i])
   if(/(how|make|create|sound).*\brain\b/i.test(q))return reply('Tilt a tray of dry rice very slowly. That’s our drizzle. Now tap the rim with two fingers for the first heavy drops.')
   if(/(how|make|create|sound).*\bthunder\b/i.test(q))return reply('Hold a baking sheet by its edges and gently flex it. Start with a long rumble, then let it settle before the next knock.')
   if(/(how|make|create|sound).*\b(footsteps|walking)\b/i.test(q))return reply('Walk two shoes across a folded towel with your hands. Alternate heel and toe. Leave a long pause right before the door.')
   if(/(how|make|create|sound).*\bwind\b/i.test(q))return reply('Blow gently across an empty bottle. Tilt the neck away as you breathe out, so the gust fades into the distance.')
   if(/^(what did i record|what.*(my cue|my recording)|did you hear)/i.test(q))return reply(mix?({held:'Two taps, a wait, then the last one. Try “Follow the knocks” to use that pause.',regular:'Three even beats. Try “Follow the knocks” to turn them into a signal.',unclear:'Your take is in the mix. I couldn’t separate three taps. Try again or choose an ending.'})[mix.rhythm]:'We’re using the studio knocks. Choose Record your own to replace them.')
   if(/^(?:play |switch to |give me |try |use )?(?:the )?(?:after dark|original ending|original take|ending [ab])[.!]?$/i.test(q)){
     const next=/after dark|ending b/i.test(q)
     direct(next)
     return reply((next?'After dark':'Original')+' is on the turntable. Press Hear ending to play it with the same cue.')
   }
   if(/(rhythm|how did i knock|how were my knocks|my timing)/i.test(q)){
     if(!mix)return reply('Give me two quick taps, leave a gap, then hit the third. I’ll cue the darker take.')
     return reply(({held:'You held back that last knock. That little wait makes the room feel much bigger.',regular:'Three clear beats. Try making me wait for the third one next time.',unclear:'I kept your take, but couldn’t separate three taps. Let’s try again on a quiet desk.'})[mix.rhythm])
   }
   const take=takes.current[i]
   const openFollowUp=(phase==='ready'||native)&&prior.at(-1)?.label==='Felix · AI'&&/^(why|what happens next|go on|continue|and then|then what)\??$/i.test(q)
   const story=!openFollowUp&&take.respond(q,mix?.rhythm)
   if(story&&/^(?:make (?:it|this|that) |give me (?:a )?)?(?:darker|scarier|spookier|creepy|sinister|less scary|lighter|happier)(?: ending| instead)?[.!?]?$/i.test(q)){
     const next=!/less scary|lighter|happier/i.test(q)
     direct(next)
     return add('assistant',(next?scene.alternate:story)+' '+(next?'After dark is ready.':'Try the original take for another twist.'),'Felix · story desk')
   }
   if(story)return add('assistant',story,'Felix · story desk')
   if(phase!=='ready'&&(!native||phase==='loading')){
     const line=instant(i,q,prior.at(-1)?.content)
     if(line)return add('assistant',line,'Felix · story desk')
     return reply('I can help with a sound, a hidden clue or a new ending. Try “Add a bell” or open the optional models for free-form questions.')
   }
   set('thinking')
   pending.current={index:i,q,previous:prior.filter(m=>m.role==='assistant').map(m=>m.content)}
   const system='You are Felix, a witty radio director speaking to a sound artist. Use one or two short sentences. Build on the last line with a fresh detail. Avoid repeating phrases or explaining the joke. Current scene: '+scene.title+'. '+[...scene.lines.slice(0,2),dark?scene.alternate:scene.lines[2]].join(' ')+' You cannot hear audio. Answer directly with a concrete detail. '+take.context()
   const context=prior.filter((m,n)=>m.role==='user'?prior[n+1]?.role==='assistant':prior[n-1]?.role==='user')
   const messages=[{role:'system',content:system},...context.map(({role,content})=>({role,content})),{role:'user',content:q}]
   if(phase!=='ready')return useInstalled(messages,pending.current)
   worker.current.postMessage({genre:scene.genre,messages})
   timer.current=setTimeout(()=>recover('The model timed out. Back to the story desk.'),45000)
 }
 function dictate(send=false){
   silence();player.current.pause();notify('')
   try{
     const r=new Recognition()
     mic.current=r;r.lang='en-US';r.maxAlternatives=1
     r.onresult=e=>{
       if(mic.current!==r||current.current!==i)return
       mic.current=null;listen(false)
       const words=e.results[0][0].transcript.trim().slice(0,240)
       if(!words)return notify('Try speaking again or type instead.')
       if(send)ask(words)
       else{edit(words);notify('Check the transcript, then press Send.')}
     }
     r.onerror=()=>{if(mic.current===r)notify('Couldn’t hear you. Check microphone permission or type instead.')}
     r.onend=()=>{if(mic.current===r){mic.current=null;listen(false);notify(n=>n.startsWith('Listening')?'No words caught. Try again.':n)}}
     listen(true);notify('Listening for one direction…');r.start()
   }catch{silence();notify('Voice input unavailable. Type your question instead.')}
 }
 useEffect(()=>{
   if(suspended){
     silence();guide(false)
     if(pending.current)stop()
   }
 },[suspended])
 if(guided&&!busy&&!suspended)return <Guide key={i} i={i} mix={mix} player={player} play={playCut} direct={direct}
   playing={playing} muted={muted} dark={dark} exit={()=>guide(false)}/>
 return <section id="felix" aria-label="Talk to Felix">
 <div className="director"><small>Studio 01 / {scene.genre}</small>
 <h2>Talk to Felix</h2>
 <div className="introTake"><small>First take · About 60 seconds</small>
 <p>Pick a prop, direct the action and hear your cut with {mix?'your own sound':'the studio knocks'}.</p>
 <button disabled={!!locked} onClick={()=>{silence();player.current.pause();notify('');guide(true)}}>Start rehearsal</button></div>
 <p>Follow the knocks and choose what happens next. Try “Add a bell” to write a prop into the scene.</p>
 <small>{native&&phase==='off'?'Browser AI available locally':'Instant story desk'}</small>
 <details className="optional"><summary>Optional AI models</summary>
 <p className="fine">For open questions. First use loads weights and runtime from Hugging Face and jsDelivr. Weights are saved here if storage allows.</p>
 <label className="model">On-device model
 <select value={model} disabled={phase!=='off'} onChange={e=>{pick(e.target.value);notify('')}}>
 <option value="qwen">Qwen2.5 · 0.5B · ~540 MB</option>
 <option value="light">SmolLM2 · 135M · ~200 MB</option>
 </select></label>
 <button disabled={!!busy} onClick={()=>phase==='off'?enable():stop()}>{phase==='off'?'Enable AI':phase==='loading'?'Cancel download':phase==='thinking'?'Stop reply':'Turn AI off'}</button>
 {phase==='off'&&<button onClick={async()=>{try{await clearModels();cache('');notify('Saved model files removed.')}catch{notify('Browser storage unavailable.')}}}>Remove saved models</button>}
 <p className="fine">{({saved:'Weights saved in this browser.',reused:'Loaded saved weights.',temporary:'Storage unavailable. This session only.'})[saved]}</p>
 </details>
 <p role="status">{progress||note}</p>
 {window.speechSynthesis&&<label><input type="checkbox" checked={voice} onChange={e=>{if(!e.target.checked)silence();talk(e.target.checked)}}/> Read replies aloud</label>}
 {window.AudioContext&&<div><button aria-pressed={effects} onClick={toggleScore}>Scene music · {effects?'On':'Off'}</button></div>}
 <p className="fine">Music adds a short three-note cue to story replies. It stays out of your exported recording.</p>
 <p className="fine">Browser voice services may process speech or text online. For local conversation, type and leave read-aloud off. Felix uses text and tap timing. Your recording stays here.</p></div>
 <div className="chat">
 <div className="log" role="log" ref={box}><p><b>Felix · studio guide</b>We’re rehearsing {scene.title}. What should we hide in this scene?</p>
 {log.map((m,n)=><p key={n}><b>{m.label}{m.engine?' / '+m.engine:''}{m.cued?' + cue':''} · {scenes[m.index].genre}</b>{m.content}</p>)}
 {phase==='thinking'&&<p><b>Felix · AI</b>Thinking…</p>}</div>
 <div className="ideas">{[...takes.current[i].options(),'What’s hidden inside?','Give them a name','What happens next?',dark?'Less scary':'Darker ending',mix?'How was my timing?':'Sound tip','Switch to '+scenes[(i+1)%5].genre].map(q=><button key={q} disabled={!!locked} onClick={()=>ask(q)}>{q}</button>)}</div>
 {(voice||effects||phase==='thinking')&&<button onClick={()=>{silence();if(phase==='thinking')stop('Reply stopped. Give me a new direction.')}}>Cut!</button>}
 <button disabled={!!busy} onClick={()=>{silence();if(phase==='thinking')stop();hear()}}>Hear {dark?'After dark':'the original'} ending</button>
 <form onSubmit={e=>{e.preventDefault();ask(input)}}>
 <input aria-label="Question for Felix" placeholder="Ask Felix…" maxLength={240} value={input} onChange={e=>edit(e.target.value)}/>
 <button disabled={!!locked||!input.trim()}>Send</button></form>
 {Recognition&&<button disabled={!!busy||phase==='thinking'} onClick={listening?()=>{silence();notify('')}:()=>dictate()}>{listening?'Stop listening':'Speak a question'}</button>}
 {Recognition&&!listening&&<button disabled={!!busy||phase==='thinking'} onClick={()=>dictate(true)}>Speak &amp; send</button>}
 <p className="fine">{Recognition?'Speak & send takes one direction immediately. ':''}Try “Felix, follow the knocks”, “second choice” or “play the ending”.</p>
 <button onClick={()=>{silence();if(phase==='thinking')stop();history.current=[];takes.current=scenes.map((_,n)=>rehearsal(n));show([]);edit('');notify('')}}>Clear chat</button>
 </div></section>
}
