// Offsets use 10 ms ticks at telephone rate. Keep the source and reply apart.
export function pattern(samples){
 if(!samples)return []
 const levels=[]
 for(let i=0;i<samples.length;i+=80){
   let power=0
   const end=Math.min(i+80,samples.length)
   for(let j=i;j<end;j++)power+=samples[j]**2
   levels.push(Math.sqrt(power/(end-i)))
 }
 const peak=Math.max(0,...levels)
 if(peak<.012)return []
 let quiet=20,span=0
 const beats=[]
 for(const [t,x] of levels.entries()){
   if(x<Math.max(.003,.12*peak)){quiet++;span=0}
   else if(x>=.27*peak){
     if(quiet>=5){
       if(beats.length&&t-beats.at(-1)<13)return []
       beats.push(t)
     }
     if(++span>24)return []
     quiet=0
   }
 }
 return beats.length>=2&&beats.length<=4?beats.map(t=>t-beats[0]):[]
}
export function answer(end,personal,lead){
 const beats=pattern(lead)
 const matched=personal&&beats.length>0
 const ticks=beats.length?beats:[0,30,60]
 const held=matched&&ticks.length===3&&ticks[2]-ticks[1]>=Math.max(35,1.55*ticks[1])
 const cue=end==='home'?'platform bell':'transmitter clicks'
 const label=matched?(held?'That pause before your last tap. ':'')+'Nell answers your rhythm with the '+cue+'.':
   (personal?'I couldn’t separate the taps. Try again with two to four. ':'')+'Nell uses the studio rhythm on the '+cue+'.'
 return {ticks,end,label,matched}
}
export function exchange(lead,{ticks,end}){
 const start=lead.length+1440
 const out=new Float32Array(start+ticks.at(-1)*80+2880)
 for(let i=0;i<lead.length;i++)out[i]=Math.max(-.8,Math.min(.8,lead[i]))
 for(const [j,beat] of ticks.entries()){
   const bell=end==='home'
   const size=Math.min(bell?2560:560,((ticks[j+1]??beat+40)-beat)*80-480)
   for(let i=0;i<size;i++){
     const t=i/8000,w=2*Math.PI*t
     const x=bell?Math.sin(w*830)+.38*Math.sin(w*1723)+.17*Math.sin(w*2470):
       Math.sin(w*460)+.46*Math.sin(w*1980)+.26*Math.sin(w*960)
     out[start+beat*80+i]=.45*x*Math.exp(-(bell?11:61)*t)*Math.min(1,i/10,(size-i)/64)
   }
 }
 return out
}
