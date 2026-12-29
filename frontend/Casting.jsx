import {parts} from './seat.mjs'
export default function Casting({view,send,session}){
 const key=view.seat||view.suggestion
 const part=parts.find(p=>p[0]===key)
 return <section className="casting" aria-label="The Last Seat">
   <small>SOUNDCASTING · THE LAST SEAT</small>
   <p>{view.take?'Your take':'Studio knocks'} · {view.texture}. {view.seat?'On tape':'Try it as'} {part[2]}.</p>
   {!view.seat&&<button className="pick" onClick={()=>send('seat '+key)}>Play The Last Seat</button>}
   <details><summary>Change the sound’s role</summary>
    {parts.map(p=><button key={p[0]} onClick={()=>send('seat '+p[0])}>{p[2]}</button>)}
   </details>
   {view.take&&<><button onClick={()=>session.current.preview('lead')}>Before</button>
    <button onClick={()=>session.current.preview('treated')}>After effect</button></>}
   {view.seat&&<>
     <p>Home for the platform bell, or stay for the transmitter clicks?</p>
     <button className="pick" onClick={()=>send('home')}>Go home</button>
     <button className="pick" onClick={()=>send('stay')}>Stay on air</button>
     <details><summary>Ask Felix about this take</summary>
       <button onClick={()=>send('what did you hear')}>What did you hear?</button>
       <button onClick={()=>send('how do you feel')}>How do you feel?</button>
       <button onClick={()=>send('make me laugh')}>Make me laugh</button>
     </details>
     <p>Story code · seat {key} {view.ending}<br/>Type it on another call to restage with a new sound. No audio is saved.</p>
   </>}
 </section>
}
