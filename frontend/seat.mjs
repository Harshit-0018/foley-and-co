import score from '../seat.json' with {type:'json'}
export const parts=score.roles
// 10 ms frames at telephone rate. These describe texture, not object identity.
export function suggest(samples){
 if(!samples?.length)return 'steps'
 const frames=[]
 for(let i=0;i<samples.length;i+=80){
   let energy=0,cross=0
   for(let j=i;j<Math.min(i+80,samples.length);j++){
     energy+=samples[j]**2
     if(j>i&&(samples[j]<0)!==(samples[j-1]<0))cross++
   }
   frames.push([energy,cross])
 }
 const peak=Math.max(...frames.map(x=>x[0]))
 if(!peak)return null
 let count=0,edges=0,bursts=0,last=-10
 frames.forEach(([power,changes],i)=>{
   if(power<peak*.05)return
   if(i-last>5)bursts++
   last=i;count++;edges+=changes
 })
 if(bursts>=2)return 'steps'
 if(count<=12)return 'ticket'
 if(edges/count>=30)return count>42?'rain':'wire'
 return edges/count>=10?'bell':'engine'
}
export function seat(key,end=''){
 const part=parts.find(x=>x[0]===key)
 if(!part||!['','home','stay'].includes(end))return
 const bridge='Listen. That is '+part[2]+'. '+part[3]
 const payoff=end?score[end]:score.ask
 return {seat:key,end,actor:'nell',title:'The Last Seat · '+key,idea:'The Last Seat',opening:score.opening,
   bridge,payoff,line:bridge+' '+payoff,engine:'Radio play'}
}
export function restoreSeat(q){
 const cast=/^cast (\w+)$/i.exec(q.trim())
 if(cast)return seat(/^(step|footsteps)$/i.test(cast[1])?'steps':cast[1].toLowerCase())
 const m=/^seat (\w+)(?: (home|stay))?$/i.exec(q.trim())
 return m&&seat(m[1].toLowerCase(),m[2]?.toLowerCase())
}
