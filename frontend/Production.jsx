import {useRef,useState,useEffect} from 'react'
import {slots,roles,credit} from './episode.mjs'

const prompts={lead:'Tap a desk',bed:'Rustle paper',accent:'Jingle keys'}
export default function Production({session,view,enabled}){
 const [by,setBy]=useState('')
 const [phonetic,setPhonetic]=useState('')
 const player=useRef()
 const {master,rendering,artist,hasScene}=view
 useEffect(()=>{
   if(master)player.current?.scrollIntoView({block:'nearest'})
 },[master])
 useEffect(()=>{
   if(view.status!=='Playback')player.current?.pause()
 },[view.status])
 const call=()=>session.current
 return <details className="production">
   <summary>Produce a radio episode <span>WAV</span></summary>
   <p>Make a signal, a backdrop and an answer. Each recording lasts two seconds. Use studio knocks if you prefer.</p>
   {['Microphone','Recording','Mixing','Solo'].includes(view.status)&&<div role="status">{view.line}</div>}
   {slots.map((slot,i)=>{
     const ready=slot==='lead'?view.take:view[slot]
     const title=roles[slot]
     return <div key={slot} className="strip">
       <div><b>0{i+1} · {title}</b><small>{ready?'Recorded':prompts[slot]}</small></div>
       {ready&&<button onClick={()=>call().preview(slot)} aria-label={'Solo '+title}>Solo</button>}
       <button disabled={!enabled||!!rendering} aria-label={(ready?'Replace ':'Record ')+title}
          onClick={()=>call().record(slot)}>{ready?'Retake':'Record'}</button>
       {ready&&slot!=='lead'&&<button aria-label={'Remove '+title} onClick={()=>call().clearLayer(slot)}>×</button>}
     </div>
   })}
   {!hasScene?<><p>Choose a story or type your direction below.</p>
     <button className="answer" onClick={()=>call().command('Improvise a submarine rescue with a compass')}>Start a submarine rescue</button></>:
     <>
       <label>Sound artist
        <input aria-label="Sound artist" placeholder={artist||'Guest artist'} value={by} maxLength={32}
         disabled={!!rendering} onChange={e=>{setBy(e.target.value);call().resetMix()}}/>
       </label>
       <label>Pronunciation (optional)
        <input aria-label="Pronunciation" placeholder="Spell it as it sounds" value={phonetic} maxLength={32}
         disabled={!!rendering} onChange={e=>{setPhonetic(e.target.value);call().resetMix()}}/>
       </label>
       <p>Spoken credit · {credit(phonetic.trim()||by||artist)}. The first render fetches Flite (21.5 MB). Audio and credits are mixed on this device.</p>
       {rendering?<div role="status">{rendering} <button onClick={()=>call().command('Cut')}>Cancel render</button></div>:
         master?<div className="master">
           <img src={master.cover} alt="Episode sleeve" style={{width:'100%',maxWidth:240}}/>
           <button onClick={()=>{
             const link=document.createElement('a')
             link.download='sleeve.svg';link.href=master.cover;link.click()
           }}>Save sleeve</button>
           <button onClick={()=>call().saveEdition()}>Save offline edition</button>
           <strong>{master.title}</strong><small>{Math.round(master.duration)} seconds · {master.who}</small>
           <audio aria-label="Episode player" controls ref={player} src={master.url} onPlay={()=>call()?.pauseForPlayer()}/>
           <a download={master.filename} href={master.url}>Download WAV ↓</a>
         </div>:<button className="answer" onClick={()=>call().render(by,phonetic)}>Render episode</button>}
     </>}
   {(view.take||view.bed||view.accent||master)&&<button onClick={()=>{setBy('');setPhonetic('');call().command('Erase take')}}>Clear recordings</button>}
 </details>
}
