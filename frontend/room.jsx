import Call from './Call'
import Felix from "./Felix"
import {useState,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import ClickSpark from './ClickSpark'
import Sleeve from './Sleeve'
import peaks from './peaks.json'
import {record,remix} from './recording'

const hooks=['A locked piano. A familiar signal from inside.','The eggs are gone. The jury is clucking.','A dragon takes a sip. His tea fights back.','A clock starts ticking after ten silent years.','Somebody forgot to put air holes in the parcel.']
const clock=t=>'0:'+String(Math.floor(t)).padStart(2,'0')
const paths={play:'M6 3L21 12 6 21Z',pause:'M5 3h5v18H5ZM14 3h5v18h-5Z',next:'M4 5l11 7-11 7ZM16 5h3v14h-3Z',prev:'M20 5L9 12l11 7ZM8 5H5v14h3Z',sound:'M2 9H6L12 4V20L6 15H2ZM15 8Q19 12 15 16L16 18Q22 12 16 6ZM19 4Q26 12 19 20L18 18Q23 12 18 6Z',mute:'M2 9H6L12 4V20L6 15H2ZM15 8L22 15 21 16 14 9ZM21 8L14 15 15 16 22 9Z'}
function Icon({name}){return <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d={paths[name]}/></svg>}
function Room(){
 const [calling,call]=useState(false)
 const [i,select]=useState(0), [time,tick]=useState(0), [playing,run]=useState(false),[muted,mute]=useState(false)
 const [mix,setMix]=useState(null),[busy,status]=useState(''),[error,warn]=useState('')
 const player=useRef(null),dialog=useRef(null)
 const [dark,change]=useState(false)
 const resume=useRef(null)
 const {genre,title,times}=scenes[i], lines=[...scenes[i].lines]
 if(dark)lines[2]=scenes[i].alternate
 const key=genre+(dark?'-dark':''), [duration,bars]=peaks[key]
 const src=mix?mix.urls[i+(dark?scenes.length:0)]:key+'.mp3?v=10'
 function direct(next){
   if(next===dark||busy)return
   const a=player.current
   const at=a.currentTime>=times[3]?times[3]:a.currentTime
   resume.current={at,rolling:!a.paused}
   a.pause();run(false);change(next)
 }
 useEffect(()=>{
   if(!resume.current)return
   const {at,rolling}=resume.current
   resume.current=null
   player.current.currentTime=at;tick(at)
   if(rolling)play(at)
 },[dark])
 const active=times.filter(t=>t<=time+.01).length-1
 const choose=n=>{player.current.pause();run(false);tick(0);warn('');select((n+5)%5);player.current.currentTime=0}
 const play=(at)=>{
   if(busy)return
   const a=player.current
   if(at!=null)a.currentTime=at
   a.play().catch(e=>{if(e.name!=='AbortError')warn('Press play to retry. Check that the audio files are available.')})
 }
 const toggle=()=>player.current.paused?play():player.current.pause()
 useEffect(()=>()=>mix?.urls.forEach(url=>URL.revokeObjectURL(url)),[mix])
 useEffect(()=>{
   function key(e){
     if(calling||e.metaKey||e.ctrlKey||e.altKey||busy||dialog.current.open||e.target.tagName==='INPUT')return
     const actions={' ':toggle,k:()=>play(times[1]),m:()=>mute(!muted),ArrowRight:()=>choose(i+1),ArrowLeft:()=>choose(i-1),'?':()=>dialog.current.showModal()}
     if(e.key===' '&&e.target.closest('a,button,summary'))return
     if(actions[e.key]){e.preventDefault();actions[e.key]()}
   }
   window.addEventListener('keydown',key)
   return ()=>window.removeEventListener('keydown',key)
 })
 async function capture(){
   player.current.pause();warn('');status('Allow microphone access…')
   try{
     const take=await record(status)
     status('Cutting your record…')
     const result=await remix(take)
     setMix(result);change(result.rhythm==='held');tick(0);run(false)
   }catch(e){warn(e.name==='NotAllowedError'?'Microphone blocked. Allow access or use the studio knocks.':e.message)}
   finally{status('')}
 }
 return <>
 <header><strong><b>◉</b> Foley &amp; Co.</strong><a className="talk" href="#felix">Talk to Felix</a><a className="mic" href="#record">Record your own</a>
 <button onClick={()=>dialog.current.showModal()}>Shortcuts <kbd>?</kbd></button>
 <a href="https://github.com/Harshit-0018/foley-and-co">GitHub</a></header>
 <main>
 <Call i={i} disabled={!!busy} onOpen={()=>{player.current.pause();call(true)}} onClose={()=>call(false)}/>
 <section className="deck">
 <div className="album"><div className={'disc '+(playing?'spin':'')}/><div className="print"><Sleeve i={i}/></div></div>
 <div className="desk">
 <small><b>● &nbsp; {genre}</b>　 /　 Track 0{i+1} of 05</small>
 <h1 id="name" aria-live="polite">{title}</h1><p>{hooks[i]}</p>
 <div className="cuts" role="group" aria-label="Choose the recorded ending">
 <button disabled={!!busy} aria-pressed={!dark} onClick={()=>direct(false)}>A · Original</button>
 <button disabled={!!busy} aria-pressed={dark} onClick={()=>direct(true)}>B · After dark</button>
 <button disabled={!!busy} onClick={()=>play(times[3])}>Hear ending</button></div>
 <audio id="player" ref={player} src={src} muted={muted} preload="auto"
 onTimeUpdate={e=>tick(e.target.currentTime)} onSeeked={e=>tick(e.target.currentTime)}
 onPlay={()=>run(true)} onPause={()=>run(false)} onError={()=>warn('Track unavailable. Reload the page or extract the whole demo folder.')}/>
 <div className="wave">
 {bars.map((v,j)=><i key={j} className={j/110*duration<time?'past':''} style={{height:Math.max(5,100*Math.sqrt(v/32768))+'%'}}/>)}
 <u style={{left:100*times[1]/duration+'%'}}/>
 <input aria-label="Seek in story" type="range" value={time} min="0" max={duration} step=".01" onChange={e=>player.current.currentTime=+e.target.value}/>
 </div>
 <div className="scale">{clock(time)}<button id="jump" onClick={()=>play(times[1])}>Jump to the knocks</button>{clock(duration)}</div>
 <div className="transport">
 <button aria-label={muted?'Unmute':'Mute'} onClick={()=>mute(!muted)}><Icon name={muted?'mute':'sound'}/></button>
 <button aria-label="Previous story" onClick={()=>choose(i-1)}><Icon name="prev"/></button>
 <ClickSpark sparkColor="#c44225" sparkRadius={43} disabled={matchMedia('(prefers-reduced-motion: reduce)').matches} style={{width:68,height:68}}>
 <button className="play" disabled={!!busy} onClick={toggle} aria-label={playing?'Pause':'Play'}><Icon name={playing?'pause':'play'}/></button></ClickSpark>
 <button aria-label="Next story" id="next" onClick={()=>choose(i+1)}><Icon name="next"/></button>
 <a aria-label="Download track" href={src} download={key+(mix?'.wav':'.mp3')}><svg width="22" height="22" viewBox="0 0 24 24"><path d="M12 3V17M5 10L12 17 19 10M3 21H21" fill="none" stroke="currentColor" strokeWidth="2"/></svg></a></div>
 </div></section>
 <div className="heading"><h2>Three knocks. Five stories.</h2><em>Same sound, different ending!</em></div>
 <nav aria-label="Choose a genre">{scenes.map((s,n)=><button key={n} aria-pressed={i===n} onClick={()=>choose(n)}><Sleeve i={n}/><span>{s.genre}<small>0{n+1} / {clock(peaks[s.genre+(dark?'-dark':'')][0])}</small></span></button>)}</nav>
 <section className="notes"><div>
 <h2>Felix’s script</h2>
 <ol>{[lines[0],mix?'Your recording':'Three studio knocks',...lines.slice(1)].map((line,n)=><li key={n} className={active===n?'active':''}><button onClick={()=>play(times[n])}><small>{['Opening','Cue','Reaction','Reveal'][n]}</small>{line}</button></li>)}</ol></div>
 <aside><small>From the sound desk</small><h2>{mix?'Your take is in.':'Try your own knocks'}</h2>
 <p>{mix?({held:'That pause before your third knock cued After dark.',regular:'Three taps cued the original take.',unclear:'Your sound is in. I couldn’t separate three taps, so you can choose A or B.'})[mix.rhythm]:'Three knocks in two seconds. Keep them even for the original, or pause before the third to unlock After dark.'}</p>
 <button disabled={!!busy} id="record" onClick={capture}>{busy|| (mix?'Record again':'●　Record my knocks')}</button>
 {mix&&<button disabled={!!busy} onClick={()=>{choose(i);change(false);setMix(null)}}>Restore original</button>}
 <p>Audio stays in this tab. No upload.</p></aside></section>
 <output role="status">{error||busy}</output>
 <Felix suspended={calling} playCut={()=>play(0)} hear={()=>play(times[3])} direct={direct} dark={dark} i={i} choose={choose} mix={mix} player={player} busy={busy} muted={muted} playing={playing}/>
 <details><summary>More recordings from the studio</summary>
 <a href="three-knocks.mp3">35-second reel</a><a href="midnight.mp3">Piano with echo</a>
 <a href="felix.mp3">Making rain</a><a href="ai-375.mp3">Red umbrella</a><a href="ai-1280.mp3">Singing key</a></details>
 <footer>Recorded radio plays · AI voice cast <a href="NOTICE.txt">Credits &amp; licenses</a></footer>
 </main>
 <dialog ref={dialog}><h2>Keyboard shortcuts</h2><p>Space　 Play / pause</p><p>← →　 Change story</p><p>K　 Jump to knocks</p><p>M　 Mute / unmute</p><button onClick={()=>dialog.current.close()}>Close</button></dialog>
 </>
}
createRoot(document.querySelector('#root')).render(<Room/>)
