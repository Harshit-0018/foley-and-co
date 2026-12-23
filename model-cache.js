// One atomic write per asset. Small records avoid a single huge Cache API entry.
const dbName='foley-model-assets-v1'
const weights=key=>key.endsWith('.onnx')
const range=key=>IDBKeyRange.bound([key,0],[key,Number.MAX_SAFE_INTEGER])
function open(){
 return new Promise((resolve,reject)=>{
   const req=indexedDB.open(dbName,1)
   req.onupgradeneeded=()=>req.result.createObjectStore('parts')
   req.onsuccess=()=>resolve(req.result)
   req.onerror=()=>reject(req.error)
 })
}
async function transaction(mode,run){
 const db=await open()
 try{
   return await new Promise((resolve,reject)=>{
     const tx=db.transaction('parts',mode)
     tx.onabort=()=>reject(tx.error)
     tx.oncomplete=()=>resolve(req?.result)
     const req=run(tx.objectStore('parts'))
   })
 }finally{db.close()}
}
export async function clearModels(){
 await transaction('readwrite',s=>s.clear())
}
export function modelCache(report){
 return {
  async match(key){
   if(!key.startsWith('https://'))return
   try{
    const parts=await transaction('readonly',s=>s.getAll(range(key)))
    if(!parts.length)return
    const blob=new Blob(parts)
    if(weights(key))report('reused')
    return new Response(blob,{headers:{'Content-Length':String(blob.size)}})
   }catch{return}
  },
  async put(key,response){
   try{
    const blob=await response.blob()
    if(!blob.size)return
    await transaction('readwrite',s=>{
     s.delete(range(key))
     const size=4*1024*1024
     for(let i=0;i<blob.size;i+=size)s.put(blob.slice(i,i+size),[key,i])
    })
    if(weights(key))report('saved')
   }catch{if(weights(key))report('temporary')}
  }
 }
}
