import {choose,printEffect} from './soundDesk.mjs'
import {measure} from './rhythm.mjs'

export const rate=8000
// G.711 mu-law round trip, including the negative PCM rounding step.
export function encode(sample){
 const sign=sample<0?128:0
 const value=Math.min(32635,Math.abs(sample>>2)*4)+132
 const exponent=24-Math.clz32(value)
 return 255^(sign|(exponent<<4)|((value>>(exponent+3))&15))
}
export function decode(byte){
 const code=255^byte
 const n=(((code&15)*8+132)<<((code>>4)&7))-132
 return code&128?-n:n
}
export function phoneTrack(samples){
 const out=new Float32Array(samples.length)
 for(let i=0;i<samples.length;i++){
   const pcm=Math.max(-32768,Math.min(32767,Math.round(samples[i]*32768)))
   out[i]=decode(encode(pcm))/32768
 }
 return out
}
export function analyze(samples,seconds=2){
 const audio=phoneTrack(samples)
 let peak=0,first=-1
 for(const x of audio)peak=Math.max(peak,Math.abs(x))
 if(peak<.006)throw Error('Too quiet. Try a closer tap or use studio knocks.')
 first=audio.findIndex(x=>Math.abs(x)>peak*.1)
 const start=Math.max(0,first-240)
 const size=Math.min(rate*seconds,audio.length-start)
 const clip=new Float32Array(rate)
 for(let i=0;i<rate;i++)clip[i]=audio[start+Math.floor(i*size/rate)]*.72/peak*Math.min(1,i/40,(rate-i)/40)
 // The fixed-duration radio plays need a fitted insert. An original episode
 // can keep every interval and pitch from the input, trimming only silence.
 let end=start+size
 while(end>start&&Math.abs(audio[end-1])<peak*.012)end--
 const natural=audio.slice(start,Math.min(start+size,end+240))
 for(let i=0;i<natural.length;i++)
   natural[i]*=.72/peak*Math.min(1,i/40,(natural.length-i)/40)
 const timing=measure(audio,rate)
 return {clip,natural,...timing,suggestion:choose(audio,timing.rhythm)}
}
export async function mono(bytes){
 const ctx=new OfflineAudioContext(1,1,rate)
 const buffer=await ctx.decodeAudioData(bytes)
 const samples=new Float32Array(buffer.length)
 for(let c=0;c<buffer.numberOfChannels;c++){
   const channel=buffer.getChannelData(c)
   for(let i=0;i<samples.length;i++)samples[i]+=channel[i]/buffer.numberOfChannels
 }
 return samples
}
export function renderCall(context,samples,take,offset,mode='dry'){
 const track=samples.slice()
 const start=Math.round(offset*rate)
 if(take||mode!=='dry'){
   const cue=take?.clip||samples.slice(start,start+rate)
   track.set(printEffect(cue,mode),start)
 }
 const buffer=context.createBuffer(1,track.length,rate)
 buffer.copyToChannel(phoneTrack(track),0)
 return buffer
}
