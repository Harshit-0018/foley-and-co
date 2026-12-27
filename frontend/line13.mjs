export function ending(rhythm,choice){
 if(!['answer','trace'].includes(choice))return 'choice'
 return rhythm==='regular'?choice:rhythm+choice[0].toUpperCase()+choice.slice(1)
}

// Leave the original intervals intact. The echo is part of the clue.
export function splice(lines,signal){
 const [opening,clue,reveal]=lines
 const track=new Float32Array(opening.length+signal.length+clue.length+reveal.length+12000)
 let at=0
 function put(samples,gain=1){
   for(let i=0;i<samples.length;i++)track[at+i]+=samples[i]*gain
   at+=samples.length
 }
 put(opening)
 at+=1600
 const start=at
 put(signal,.8)
 for(let i=0;i<signal.length;i++)track[start+2500+i]+=signal[i]*.18
 at+=4800
 put(clue)
 at+=3200
 const decision=at
 put(reveal)
 return {track,decision}
}
