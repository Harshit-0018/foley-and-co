export function Marquee({start,disabled}){
 return <section className="marquee" aria-label="Featured radio play">
   <svg viewBox="0 0 152 118" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2">
     <circle cx="76" cy="44" r="40" fill="#edb560" stroke="none"/>
     {[0,1,2].map(i=><g key={i}><path d={`M${62-i*9} ${37-i*6} q-9 10 0 ${20+i*12}`}/><path d={`M${90+i*9} ${37-i*6} q9 10 0 ${20+i*12}`}/></g>)}
     <path d="M51 95L76 46l25 49M66 67l28 19H58l28-19z" strokeWidth="3"/>
     <circle cx="76" cy="46" r="5" fill="#163931"/>
     {[0,1,2].map(i=><path key={i} transform={'translate(0 '+i*8+')'} d="M2 95q9-7 18 0t18 0t18 0t18 0t18 0t18 0t18 0t18 0"/>)}
   </svg>
   <div><small>FEATURED PLAY · 3 ACTS</small><h2>The Last Broadcast</h2>
     <p>A parcel arrives at a radio station with no address. Choose where Pip goes next. No mic needed.</p></div>
   <button disabled={disabled} onClick={start}>Direct the story <span aria-hidden="true">→</span></button>
 </section>
}
export function Act({view,send,produce}){
 const {choices,pages,path}=view.broadcast
 const busy=view.status==='Improvising'
 return <section className="act" aria-label="Story direction">
   <div><small>ACT {pages.length} OF 3</small>{pages.map((_,i)=><i key={i}/>)}<span>{choices.length?'Your move':'On tape'}</span></div>
   {path.length>0&&<p>{path.join(' → ')}</p>}
   {choices.map(q=><button className="pick" key={q} disabled={busy} onClick={()=>send(q)}>{q}</button>)}
   {!choices.length&&<button className="pick" onClick={produce}>Produce all three acts</button>}
   {path.length>0&&<small>Return to act two · Say or type “resume {path[0].includes('lamp')?'lamp':'bell'}”</small>}
   <footer>
     {!choices.length&&<button disabled={busy} onClick={()=>send('Tomorrow')}>The next morning</button>}
     {path.length>0&&<button aria-label="Rewind" onClick={()=>send('Previous take')}>↶ Rewind</button>}
     <button onClick={()=>send('Recap')}>Story so far</button>
     <button onClick={()=>send('Why')}>Why?</button>
     <button onClick={()=>send(view.gentle?'Make it tense':'Make it gentler')}>{view.gentle?'More suspense':'Softer tone'}</button>
   </footer>
 </section>
}
