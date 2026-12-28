import Casting from './Casting'
import {Marquee,Act} from './Broadcast'
import Keypad from './Keypad'
import Production from './Production'
import {treatments} from './soundDesk.mjs'
import {useEffect,useRef,useState} from 'react'
import {createCall,canRecord,hasVoice} from './callSession.mjs'

function receiver(){
 return <svg aria-hidden="true" viewBox="0 0 24 24" width="23" height="23" fill="currentColor"><path d="M4 2h4l2 6-3 2q2 5 7 7l2-3 6 2v4q0 2-3 2C10 22 2 14 2 5q0-3 2-3Z"/></svg>
}
function Clock({start}){
 const [seconds,tick]=useState(0)
 useEffect(()=>{
   const timer=setInterval(()=>tick(Math.floor((Date.now()-start)/1000)),1000)
   return ()=>clearInterval(timer)
 },[start])
 return <span>{[Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,'0')).join(':')}</span>
}
export default function Call({i,onOpen,onClose,disabled}){
 const modal=useRef(),session=useRef(),opener=useRef()
 const [view,set]=useState({index:i}),[input,edit]=useState('')
 const {index,started,status,muted,listening,choices,line,notice,take,voice}=view
 function end(){
   session.current?.close()
   session.current=null
   modal.current.close()
   set({index:i});edit('');onClose()
   opener.current.focus()
 }
 useEffect(()=>{
   const hide=()=>{if(document.hidden&&session.current)end()}
   document.addEventListener('visibilitychange',hide)
   window.addEventListener('pagehide',hide)
   return ()=>{
     document.removeEventListener('visibilitychange',hide)
     window.removeEventListener('pagehide',hide)
     session.current?.close()
   }
 },[])
 useEffect(()=>{
   if(view.hasScene||status==='Improvising')modal.current?.querySelector('.callScript')?.scrollIntoView({block:'nearest'})
 },[view.hasScene,status])
 useEffect(()=>{if(view.open)modal.current.showModal()},[view.open])
 async function open(event,feature=false){
   opener.current=event.currentTarget
   onOpen()
   set({index:i,open:true})
   try{
     const ctx=new AudioContext()
     const call=createCall(ctx,scenes,i,patch=>set(v=>({...v,...patch})),end)
     session.current=call
     await ctx.resume()
     if(session.current===call){
       if(feature)call.answer(false,'broadcast')
       else call.ring()
     }
   }catch{if(modal.current)set({index:i,open:true,error:true})}
 }
 const send=q=>session.current?.command(q)
 return <>
 <Marquee disabled={disabled} start={e=>open(e,true)}/>
 <div className="callBanner">
   <div><small>Browser call simulator</small><span>Turn three sounds into a radio episode with Felix.</span></div>
   <button disabled={disabled} onClick={open}>{receiver()} Call Felix</button>
 </div>
 {view.open&&<dialog className="phone" ref={modal} aria-labelledby="caller" onCancel={e=>{e.preventDefault();end()}}>
   <div className="callMeta"><small>Browser simulation</small>{started?<Clock start={started}/>:<small>Incoming call</small>}</div>
   <div className={'receiver '+(started?'connected':'ringing')}>{receiver()}</div>
   <h2 id="caller">Felix</h2>
   <div className="callTitle">{view.broadcast?'The Last Broadcast':view.fork?'Line 13':view.hasScene?'Improvised scene':scenes[index].title+' · '+scenes[index].genre}</div>
   {!started?<>{view.error?<p>Audio unavailable. Please try a browser with Web Audio.</p>:<>
    <p>No phone number or Twilio call. This rehearsal runs in your browser.</p>
    {hasVoice&&canRecord&&<>
     <button className="answer" onClick={()=>session.current.answer(true)}>Answer with voice</button>
     <p className="callFine">Use headphones. Voice mode records two seconds of sound after the beep, then listens for directions during playback and replies. Browser speech services may process audio online.</p>
    </>}
    {(!hasVoice||!canRecord)&&<p className="callFine">Hands-free voice is unavailable in this browser. Use the controls below.</p>}
    <button className="answer" onClick={()=>session.current.answer(false,true)}>Quick show · No mic</button>
    <button onClick={()=>session.current.answer(false)}>Use buttons only</button>
    <p className="callFine">No microphone until you choose to record. The take and story memory last only for this call. Say “forget me” to clear the story.</p>
   </>}<button className="hang" onClick={end}>Decline</button></>:<>
    <div className="callScript" aria-live="polite">
     <small>{status}{listening?' · Listening':''}{muted?' · Mic muted':''}</small>
     <p>{line}</p>
     {notice&&<div>{notice}</div>}
    </div>
    {!view.broadcast&&!view.fork&&<Casting view={view} send={send} session={session}/>}
    {view.broadcast&&<Act view={view} send={send} produce={()=>{
      const panel=modal.current.querySelector('.production')
      panel.open=true
      panel.querySelector('summary').focus()
      panel.scrollIntoView({block:'start'})
    }}/>}
    {take&&<small className="takeLabel">{({held:'Delayed third tap',regular:'Three taps',unclear:'Sound take'})[take]} · Take saved in call<br/>{view.note}</small>}
    <label className="callFine" style={{display:'block'}}>Sound effect · <select style={{font:'inherit',padding:6,borderRadius:8,background:'#fff9eb',color:'#183630'}} value={view.mode} onChange={e=>send('Sound effect '+e.target.value)}>
     {Object.entries(treatments).map(([id,title])=><option key={id} value={id}>{title}</option>)}
    </select></label>
    <div className="callActions">
     <button disabled={muted||!canRecord} onClick={()=>session.current.record()}>{take?'Record again':'Record knocks'}</button>
     <button onClick={()=>send(take?'Erase take':'Studio knocks')}>{take?'Erase take':'Studio knocks'}</button>
     <button onClick={()=>send('Replay')}>Replay</button>
     <button onClick={()=>send(view.dark?'Original':'After dark')}>{view.dark?'Original':'After dark'}</button>
    </div>
    {!view.broadcast&&<button onClick={()=>send('The Last Broadcast')}>Start The Last Broadcast</button>}
    <section className="line13"  aria-label="Line 13">
      <small>INTERACTIVE MYSTERY · LINE 13</small>
      <p>{view.fork?'Answer the phone or follow the wire.':take?'Your recording is the clue.':'A disconnected phone rings. Try studio knocks or record three of your own above.'}</p>
      <button onClick={()=>send('Line 13')}>{view.fork?'Restart mystery':'Play Line 13'}</button>
      {view.fork&&<>
        {['Answer','Trace'].map(q=><button key={q} aria-pressed={view.fork.choice===q.toLowerCase()} onClick={()=>send(q)}>{q} the call</button>)}
        {view.fork.url&&<a download={'line-13-'+view.fork.choice+'.wav'} href={view.fork.url}>Save full play · WAV ↓</a>}
      </>}
    </section>
    <Keypad session={session} voice={voice} muted={muted} canRecord={canRecord} canTalk={hasVoice}/>
    <Production session={session} view={view} enabled={canRecord&&!muted}/>
    {!view.broadcast&&<div className="callIdeas"><button onClick={()=>send('Recap')}>Recap</button><button onClick={()=>send(index===1?'Launch code':'Gavel')}>{index===1?'Make it a launch code':'Make it a gavel'}</button>{choices?.map(q=><button key={q} onClick={()=>send(q)}>{q}</button>)}</div>}
    <div className="callIdeas">{take&&<button onClick={()=>send('Quick show')}>Quick show with my take</button>}<button onClick={()=>send('Bring it back')}>Connect scenes</button><button onClick={()=>send('Credits')}>Roll credits</button></div>
    <details className="callFine">
     <summary style={{cursor:'pointer',color:'#a5e4bf',fontWeight:700}}>Improvise a scene</summary>
     <p>Knock three times. Then try Submarine. Record again and wait before the last knock to change what opens underwater. Or use studio knocks.</p>
     <label><input type="checkbox" onChange={e=>session.current.setQwen(e.target.checked)}/> Use Qwen2.5 on this device · ~540 MB on first scene</label>
     <p>Off by default. Uses installed browser AI if available, otherwise an authored scene labeled Story desk. Qwen downloads from Hugging Face and jsDelivr. Cut cancels a pending scene.</p>
     <button onClick={()=>send('Improvise a submarine rescue')}>Submarine</button>
     <button onClick={()=>send('Improvise a midnight train')}>Midnight train</button>
     <button onClick={()=>send('Improvise a forest secret')}>Forest</button>
     <button onClick={()=>send('Improvise a dragon tower')}>Dragon tower</button>
    </details>
    {view.hasScene&&!view.broadcast&&!view.seat&&<button onClick={()=>send('Another take')}>Another take</button>}
    {view.hasScene&&!view.broadcast&&view.canRestore&&<button onClick={()=>send('Compare takes')}>Compare takes</button>}
    {view.canRestore&&<button onClick={()=>send('Previous take')}>Previous take</button>}
    <form onSubmit={e=>{e.preventDefault();send(input);edit('')}}>
     <input aria-label="Direct the call" value={input} placeholder="What if time stops?" maxLength={180} onChange={e=>edit(e.target.value)}/>
     <button disabled={!input.trim()}>Send</button>
    </form>
    <p className="callFine">{voice?'Interrupt with “wait, switch to space” or tap Cut. Say “hang up” to finish.':'Try “call me Ash” and “roll credits”. Scene audio · 8 kHz μ-law.'}</p>
    <div className="callControls">
     <button disabled={!canRecord&&!voice} aria-pressed={muted} onClick={()=>session.current.mute()}>{muted?'Unmute mic':'Mute mic'}</button>
     {hasVoice&&voice&&<button disabled={muted} onClick={()=>session.current.talk()}>Talk</button>}
     <button onClick={()=>send('Cut')}>Cut</button>
     <button className="hang" onClick={end}>End call</button>
    </div>
   </>}
 </dialog>}
 </>
}
