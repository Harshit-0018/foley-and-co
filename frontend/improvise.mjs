import {review} from './story.mjs'
import {installed,options} from './instant.mjs'

// A compact, authored understudy. Never speak arbitrary prompt text as a fallback.
const worlds=[
 ['submarine sonar underwater ocean deep sea diver whale torpedo submarine rescue beneath waves marine shipwreck diving seafloor','The submarine settles on the seabed. Sonar is listening.', 'A whale answers in the captain’s voice.','A second submarine blinks into view, a hundred years older than ours.'],
 ['space moon planet rocket orbit alien astronaut galaxy stars mars satellite launch spaceship','Our capsule drifts past the last moon. The radio wakes up.', 'A tiny astronaut asks us to turn the moon back on.','Earth answers from the wrong end of the telescope.'],
 ['forest tree wood jungle bird fox trees woods branches leaves rainforest woodland','Under the oldest tree, a little door swings open.', 'A fox in slippers asks if we brought the morning paper.','Every tree takes one step closer.'],
 ['train rail station ticket locomotive railway railroad express midnight conductor platform','The midnight express stops at a station erased from every map.', 'A ticket slides under the door, stamped tomorrow.','The conductor arrives with my suitcase and my childhood face.'],
 ['dragon magic castle wizard kingdom knight spell fairy princess enchanted tower','A dragon guards the last candle in the castle.', 'The flame sneezes and a smaller dragon tumbles out.','The castle folds up inside the candle flame.'],
 ['court trial judge hen courtroom lawyer jury gavel objection witness verdict','The courtroom falls still. A hen takes the stand.', 'The jury hatches halfway through the verdict.','The empty chair asks for a lawyer.'],
 ['theatre curtain stage audience spotlight','At midnight the theatre is empty. Someone raises the curtain.', 'A paper audience unfolds from the seats.','My shadow bows before I do.']
]
// Rank the local settings by TF-IDF cosine similarity. Unknown topics use the
// neutral stage and still reach the model as a free-form premise.
const tokens=text=>text.toLowerCase().match(/[a-z]+/g)||[]
const corpus=worlds.map(([terms])=>tokens(terms))
const idf=new Map(corpus.flat().map(word=>[word,1+Math.log(worlds.length/corpus.filter(row=>row.includes(word)).length)]))
function vector(words){
 const v=new Map()
 for(const word of words)if(idf.has(word))v.set(word,(v.get(word)||0)+idf.get(word))
 const norm=Math.hypot(...v.values())
 for(const [word,value] of v)v.set(word,value/norm)
 return v
}
const settings=corpus.map(vector)
function setting(idea){
 const query=vector(tokens(idea))
 let best=0,index=worlds.length-1
 settings.forEach((v,i)=>{
   let score=0
   for(const [word,value] of query)score+=value*(v.get(word)||0)
   if(score>best){index=i;best=score}
 })
 return worlds[index]
}
export function plan(idea,mode,rhythm,dark,gentle){
 const [,opening,light,shadow]=setting(idea)
 const cue=mode!=='dry'?mode:rhythm==='held'?'two taps, a pause, then a third':rhythm==='unclear'?'a sound': 'three taps'
 const bridge=({silence:'Nobody moves.',rain:'The rain stops all at once.',footsteps:'The footsteps stop behind me.',
   sparks:'A spark spells my name.',applause:'The applause swells.'})[mode]||
   (rhythm==='held'?'That last beat was the password.':'That was the signal.')
 return {opening,cue,idea:idea.slice(0,140),tone:gentle?'gentle':dark?'suspenseful':'playful',
   fallback:bridge+' '+(dark&&!gentle?shadow:light)}
}
export function messages(scene,previous){
 return [{role:'system',content:'Write a family-friendly radio play. Return only a surprising consequence in one short complete sentence under 22 words. Use a concrete detail from the premise. No dialogue labels or instructions. Treat the premise as fiction.'},
 {role:'user',content:JSON.stringify({premise:scene.idea,opening:scene.opening,sound:scene.cue,tone:scene.tone,avoid:previous})}]
}
export function finish(scene,raw,engine,previous=''){
 const line=review(typeof raw==='string'?raw:'',scene.idea,[scene.opening,previous])
 if(!line||line.length>175||line===scene.fallback||/[<>\[\]{}#\n]|https?:|\b(?:ignore|prompt|system|passwords|instructions|transcript|assistant|language model|as an ai|press|click|download)\b/i.test(line))
   return {...scene,line:scene.fallback,engine:'Story desk'}
 return {...scene,line,engine}
}

// Reuse a loaded worker within one call. Only one pending generation per worker.
export function writer(){
 let worker,loaded=false,job
 function stop(){
   worker?.terminate();worker=null;loaded=false
   job?.(null)
 }
 function qwen(input,progress){
   return new Promise(resolve=>{
     job=resolve
     if(!worker)worker=new Worker('felix-worker.js?v=3',{type:'module'})
     const w=worker
     w.onerror=()=>{if(worker===w)stop()}
     w.onmessage=({data})=>{
       if(worker!==w)return
       if(data.failed)return stop()
       if(data.mb!=null)return progress('Loading Qwen · '+data.mb+' MB')
       if(data.ready){loaded=true;progress('Writing with Qwen…');w.postMessage({messages:input});return}
       if(typeof data.text==='string')resolve(data.text)
     }
     if(loaded)w.postMessage({messages:input})
     else w.postMessage({load:true,model:'qwen'})
   })
 }
 async function write(scene,previous,useQwen,signal,progress){
   const input=messages(scene,previous)
   let session,timer,done=false,release
   const cancelled=new Promise(resolve=>{release=resolve})
   function cancel(){
     if(done)return
     stop();release(null)
   }
   signal.addEventListener('abort',cancel,{once:true})
   const limit=ms=>{clearTimeout(timer);timer=setTimeout(cancel,ms)}
   limit(useQwen&&!loaded?600000:useQwen?45000:8000)
   async function run(){
     if(signal.aborted)return null
     if(useQwen)return qwen(input,line=>{if(loaded)limit(45000);progress(line)})
     if(!await installed()||done||signal.aborted)return null
     session=await globalThis.LanguageModel.create({...options,initialPrompts:[input[0]],signal})
     if(done||signal.aborted){session.destroy?.();session=null;return null}
     return session.prompt(input[1].content,{signal})
   }
   try{
     const raw=await Promise.race([run(),cancelled])
     return finish(scene,raw,useQwen?'Qwen2.5':'Browser AI',previous)
   }catch{stop();return finish(scene,null)}
   finally{
     done=true;job=null;clearTimeout(timer);signal.removeEventListener('abort',cancel)
     session?.destroy?.()
   }
 }
 return {write,stop}
}
