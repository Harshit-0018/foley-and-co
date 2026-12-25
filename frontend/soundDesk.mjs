// Mono 8 kHz. Infer a useful treatment, never an object's identity.
export const treatments={
 dry:'Original sound',rain:'Rainstorm',sparks:'Magic sparks',
 applause:'Applause',footsteps:'Footsteps',silence:'Dramatic pause'
}
export const notes={
 rain:'Hear that texture? Rain on the studio roof.',
 sparks:'One bright flash. I’ll scatter it into sparks.',
 applause:'Give that burst a whole audience.',
 footsteps:'Those beats are getting closer. Footsteps!',
 silence:'Hold your breath. Let the silence do the work.'
}
export function choose(audio,rhythm){
 if(rhythm!=='unclear')return 'dry'
 let peak=0,active=0,flips=0,total=0,groups=0,last=-10
 const levels=[]
 for(let i=0;i+80<=audio.length;i+=80){
   let power=0
   for(let j=i;j<i+80;j++)power+=audio[j]**2
   levels.push(Math.sqrt(power/80))
   peak=Math.max(peak,levels.at(-1))
 }
 if(peak<.012)return 'dry'
 for(let t=0;t<levels.length;t++){
   if(levels[t]<peak*.20)continue
   if(t-last>=6)groups++
   active++;last=t
   for(let j=t*80+1;j<(t+1)*80;j++){
     if((audio[j]<0)!==(audio[j-1]<0))flips++
     total++
   }
 }
 const bright=flips/total>=.30
 if(groups>=4&&active<=groups*10)return bright?'applause':'footsteps'
 if(!bright||active>levels.length*.88)return 'dry'
 if(active>=40)return 'rain'
 if(groups===1&&active<=5)return 'sparks'
 if(groups<=2&&active>=6&&active<=24)return 'applause'
 return 'dry'
}

// Build short echoes from the loudest part of the take. Bound the render to the cue.
export function printEffect(input,mode){
 if(!mode||mode==='dry')return input
 const out=new Float32Array(input.length)
 if(mode==='silence')return out
 let at=0
 for(let i=1;i<input.length;i++)if(Math.abs(input[i])>Math.abs(input[at]))at=i
 const start=Math.max(0,at-64)
 for(let i=0;i<input.length;i++)out[i]=input[i]*(mode==='rain'?.68:.40)
 const [count,length]=({rain:[72,400],sparks:[5,700],applause:[36,800],footsteps:[4,1300]})[mode]
 for(let k=0;k<count;k++){
   const offset=Math.floor((mode==='footsteps'?k/count:(k*.618034)%1)*out.length)
   const speed=mode==='footsteps'?.68:mode==='sparks'?1+k*.23:.8+(k%7)*.065
   let low=0
   for(let j=0;j<length&&offset+j<out.length;j++){
     const i=start+Math.floor(j*speed)
     if(i>=input.length)break
     low+=.35*(input[i]-low)
     const grain=mode==='footsteps'?low*(.7+k*.35):mode==='rain'?input[i]-low:input[i]
     out[offset+j]+=grain*Math.min(1,j/20)*(1-j/length)*(count>5?.24:.75)
   }
 }
 for(let i=0;i<out.length;i++)out[i]=Math.max(-.94,Math.min(.94,out[i]))*Math.min(1,(out.length-i)/32)
 return out
}
