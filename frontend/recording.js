import {timing} from './rhythm.mjs'
// Keep the original timecodes. Replace only the one-second Foley stem.
export async function remix(blob){
  const context=new AudioContext({sampleRate:24000})
  try{
    const samples=(await context.decodeAudioData(await blob.arrayBuffer())).getChannelData(0)
    let peak=0
    for(const v of samples) peak=Math.max(peak,Math.abs(v))
    if(peak<.006) throw Error('That take was too quiet. Try tapping closer to the mic.')
    const mixes=await Promise.all([...scenes,...scenes].map(async (scene,index)=>{
      const res=await fetch(scene.genre+(index>=scenes.length?'-dark':'')+'.mp3?v=10')
      if(!res.ok) throw Error('Could not load this track. Please try again.')
      const audio=await context.decodeAudioData(await res.arrayBuffer())
      const track=audio.getChannelData(0)
      const start=Math.round(scene.times[1]*audio.sampleRate)
      const size=audio.sampleRate
      const offset=Math.max(0,samples.findIndex(v=>Math.abs(v)>peak*.1)-720)
      const length=Math.min(samples.length-offset,2*size)
      for(let i=0;i<size;i++){
        const sample=samples[offset+Math.floor(i*length/size)]
        track[start+i]=sample*.72/peak*Math.min(1,i/80,(size-i)/80)
      }
      return wav(track,size)
    }))
    return {urls:mixes.map(b=>URL.createObjectURL(b)),rhythm:timing(samples,context.sampleRate)}
  }finally{await context.close()}
}
export function wav(track,rate){
  const buf=new ArrayBuffer(44+2*track.length), d=new DataView(buf)
  const tag=(at,s)=>[...s].forEach((c,i)=>d.setUint8(at+i,c.charCodeAt(0)))
  tag(0,'RIFF');tag(8,'WAVEfmt ');tag(36,'data')
  for(const [pos,v] of [[4,buf.byteLength-8],[16,16],[24,rate],[28,rate*2],[40,track.length*2]])d.setUint32(pos,v,true)
  for(const [pos,v] of [[20,1],[22,1],[32,2],[34,16]])d.setUint16(pos,v,true)
  track.forEach((v,i)=>d.setInt16(44+i*2,Math.min(1,Math.max(-1,v))*32767,true))
  return new Blob([buf],{type:'audio/wav'})
}
export async function record(status){
  if(location.protocol==='file:'||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)
    throw Error('Recording needs a supported browser on HTTPS or localhost. You can still play every story.')
  const mic=await navigator.mediaDevices.getUserMedia({audio:{noiseSuppression:false,echoCancellation:false}})
  try{
    return await new Promise((resolve,reject)=>{
      const recorder=new MediaRecorder(mic),chunks=[]
      recorder.ondataavailable=e=>chunks.push(e.data)
      recorder.onerror=()=>reject(Error('Recording failed. Please try another microphone.'))
      recorder.onstop=()=>resolve(new Blob(chunks,{type:recorder.mimeType}))
      recorder.start()
      status('Knock three times now…')
      setTimeout(()=>{if(recorder.state==='recording')recorder.stop()},2000)
    })
  }finally{mic.getTracks().forEach(t=>t.stop())}
}
