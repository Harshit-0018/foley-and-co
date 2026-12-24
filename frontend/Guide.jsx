import {useEffect,useRef,useState} from 'react'
import {guidedScene,interpret} from './guide.mjs'
import {performance as delivery} from './performance.mjs'

const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition

export default function Guide({i,mix,player,play,direct,playing,muted,dark,exit}){
 const [picks,update]=useState([]),[hands,setHands]=useState(false)
 const [note,notify]=useState('Tap a choice to begin, or turn on hands-free mode.')
 const state=useRef({id:0}),panel=useRef()
 const {line,choices}=guidedScene(i,mix?.rhythm,picks)
 const final=!choices.length
 const changed=final&&dark!==(picks[2]==='After dark')
 const supported=Recognition&&window.speechSynthesis&&window.SpeechSynthesisUtterance
 function cancel(){
   const s=state.current
   s.id++
   clearTimeout(s.timer)
   const mic=s.mic
   s.mic=null
   mic?.abort()
   if(s.speaking){s.speaking=false;window.speechSynthesis.cancel()}
 }
 function stop(message='Voice off. Tap a choice to continue.'){
   cancel()
   setHands(false)
   notify(message)
 }
 function pick(answer){
   cancel()
   if(picks.length===2)direct(answer==='After dark')
   update([...picks,answer])
   notify('')
 }
 function speak(retry=false){
   cancel()
   const s=state.current,id=s.id
   const valid=()=>s.id===id
   function fallback(){if(valid())stop('Voice unavailable. Continue with the buttons.')}
   function missed(){
     if(!valid())return
     if(retry)stop('I missed that. Your place is saved. Tap a choice or restart voice.')
     else speak(true)
   }
   function listen(){
     if(!valid())return
     if(document.hidden||!player.current?.paused)return stop()
     try{
       const mic=new Recognition()
       s.mic=mic
       mic.lang='en-US'
       mic.continuous=false
       mic.interimResults=false
       mic.onresult=e=>{
         if(!valid())return
         const answer=interpret(e.results[0][0].transcript,choices)
         if(answer==='stop')stop()
         else if(answer==='repeat')speak()
         else if(answer)pick(answer)
         else missed()
       }
       mic.onend=missed
       mic.onerror=e=>{
         if(!valid())return
         if(e.error==='no-speech')missed()
         else stop(e.error==='not-allowed'?'Microphone blocked. Tap a choice instead.':'Voice input unavailable. Tap a choice instead.')
       }
       notify('Listening… Say a choice, “repeat” or “stop”.')
       s.timer=setTimeout(missed,9000)
       mic.start()
     }catch{fallback()}
   }
   try{
     const intro=picks.length===0?'I’m Felix. Say the choice or its number after each prompt. ':''
     const text=retry?'I missed that. Say one for '+choices[0]+', or two for '+choices[1]+'.':intro+line
     const utterance=new SpeechSynthesisUtterance(text)
     const tone=delivery(i,'',dark)
     utterance.lang='en-US'
     utterance.rate=tone.rate
     utterance.pitch=tone.pitch
     utterance.onerror=fallback
     utterance.onend=()=>{
       if(!valid())return
       s.speaking=false
       clearTimeout(s.timer)
       if(final){
         stop('Voice off. If playback is blocked, press Play my cut.')
         play()
       }else s.timer=setTimeout(listen,250)
     }
     s.speaking=true
     notify(retry?'One more try…':'Felix is speaking…')
     s.timer=setTimeout(fallback,24000)
     window.speechSynthesis.speak(utterance)
   }catch{fallback()}
 }
 useEffect(()=>{
   panel.current.focus({preventScroll:true})
   panel.current.scrollIntoView({block:'nearest'})
   if(hands)speak()
   return cancel
 },[picks,hands])
 useEffect(()=>{
   if(hands&&(muted||playing||changed))stop('Voice off.')
 },[playing,muted,hands,changed])
 useEffect(()=>{
   function hide(){if(document.hidden)stop('Voice paused. Resume when you’re ready.')}
   document.addEventListener('visibilitychange',hide)
   return ()=>document.removeEventListener('visibilitychange',hide)
 },[])
 return <section id="felix" className="guided" aria-label="Guided rehearsal" ref={panel} tabIndex={-1}>
   <div>
     <small>On the air / {scenes[i].genre}</small>
     <h2>{scenes[i].title}</h2>
     <ol className="cueSheet">{['Prop','Direction','Ending'].map((label,n)=>
       <li key={label} aria-current={n===picks.length?'step':undefined}><small>0{n+1}　{label}</small>{picks[n]||'—'}</li>)}</ol>
     <button onClick={()=>{cancel();player.current.pause();exit()}}>Exit rehearsal</button>
   </div>
   <div className="promptCard">
     <small>{final?'Ready to play':'Felix / '+(picks.length+1)+' of 3'}</small>
     <p aria-live="polite">{line}</p>
     {choices.map((choice,n)=><button className="pick" key={choice} onClick={()=>pick(choice)}>{n+1} · {choice}</button>)}
     {final&&<button className="pick" disabled={changed&&!playing} onClick={()=>{stop('');playing?player.current.pause():play()}}>{playing?'Pause my cut':'Play my cut'}</button>}
     <p role="status">{muted?'Player muted. Unmute above to hear your cut.':changed?'The player changed. Select '+picks[2]+' above to hear your cut.':note}</p>
     {hands?<button onClick={()=>stop()}>Stop hands-free</button>:!final&&supported?
       <><button disabled={muted||playing} onClick={()=>setHands(true)}>Start hands-free</button>
       <p className="fine">{muted||playing?'Pause playback and unmute to start. ':''}Felix speaks, then listens after each prompt. Browser speech services may process audio online. Stop at any time.</p></>:null}
     <p className="fine">{final?'Your direction shaped the rehearsal. Playback uses the recorded ending and your selected sound.':'Your choices shape the rehearsal. The last choice selects the recorded ending.'}</p>
   </div>
 </section>
}
