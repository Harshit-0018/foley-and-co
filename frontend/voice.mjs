// Render one sentence at a time in a memory-only filesystem. Never expose host files.
import {WASI,File,OpenFile,PreopenDirectory} from '@bjorn3/browser_wasi_shim'
export async function speak(module,line){
 const file=new File([])
 const text=line.replace(/[‘’]/g,"'").replace(/[^a-z0-9 .,!?'-]/ig,' ').trim().slice(0,250)
 if(!text)return new Float32Array()
 const streams=[0,1,2].map(()=>new OpenFile(new File([])))
 const wasi=new WASI(['flite','-voice','rms','-t',text,'-o','out.wav'],[],
   [...streams,new PreopenDirectory('.',[['out.wav',file]])])
 const instance=await WebAssembly.instantiate(module,{wasi_snapshot_preview1:wasi.wasiImport})
 if(wasi.start(instance)!==0||file.data.length<50)throw Error('No narration')
 const data=new DataView(file.data.buffer,file.data.byteOffset,file.data.byteLength)
 if(data.getUint32(24,true)!==16000||data.getUint16(34,true)!==16)throw Error('Unsupported voice')
 const out=new Float32Array((data.byteLength-44)/2)
 let peak=.1
 for(let i=0;i<out.length;i++){
   out[i]=data.getInt16(44+2*i,true)/32768
   peak=Math.max(peak,Math.abs(out[i]))
 }
 for(let i=0;i<out.length;i++)out[i]*=.83/peak
 return out
}
