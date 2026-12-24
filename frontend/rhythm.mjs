// Inspect onset spacing only. Avoid assigning a rhythm to unclear takes.
export function timing(samples,rate){
 const width=Math.round(rate*.01),levels=[]
 let peak=0
 for(let i=0;i<samples.length;i+=width){
   let power=0
   for(let j=i;j<Math.min(samples.length,i+width);j++)power+=samples[j]**2
   const rms=Math.sqrt(power/width)
   levels.push(rms);peak=Math.max(peak,rms)
 }
 const beats=[]
 let quiet=20
 levels.forEach((rms,t)=>{
   if(rms<Math.max(.003,peak*.12))quiet++
   else if(rms>=peak*.27){
     if(quiet>=5&&t-(beats.at(-1)??-20)>=13)beats.push(t)
     quiet=0
   }
 })
 if(beats.length!==3)return 'unclear'
 const [a,b,c]=beats
 return c-b>=Math.max(35,1.55*(b-a))?'held':'regular'
}
