import {detailRequest,detailLine} from './detail.mjs'
import {review} from './story.mjs'
import {installed,options} from './instant.mjs'

import props from '../props.json' with {type:'json'}
import worlds from '../radio.json' with {type:'json'}

// Rank the local settings by TF-IDF cosine similarity. Unknown topics use the
// neutral stage and still reach the model as a free-form premise.
const tokens=text=>text.toLowerCase().match(/[a-z]+/g)||[]
const corpus=worlds.map(({terms})=>tokens(terms))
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
 let best=0,index=worlds.findIndex(row=>row.actor==='puppet')
 settings.forEach((v,i)=>{
   let score=0
   for(const [word,value] of query)score+=value*(v.get(word)||0)
   if(score>best){index=i;best=score}
 })
 return {...worlds[index],matched:best>0}
}
const normal=text=>tokens(text).join(' ')
function similar(line,old){
 const a=normal(line),b=normal(old)
 if(!a||!b)return false
 if(a.includes(b)||b.includes(a))return true
 const left=new Set(tokens(a)),right=new Set(tokens(b))
 return [...left].filter(x=>right.has(x)).length>=.72*new Set([...left,...right]).size
}
export function plan(idea,mode,rhythm,dark,gentle,history=[]){
 const row=setting(idea)
 const {terms,actor,endings}=row
 const prop=tokens(idea).find(x=>Object.hasOwn(props,x))||''
 const base=row.matched?row.opening:'Let’s build that world in our radio theatre.'
 const opening=prop?base+' '+props[prop][0]:base
 const verbs=prop?['find','rescue','open','reveal','unlock','reach']:['brings back','discovers','finds a message inside','hides','invites','uncovers']
 const turn=history.length%verbs.length
 const subject=prop?'The '+actor+' uses the '+prop+' to':'The '+actor
 const lead=verbs.slice(turn).concat(verbs.slice(0,turn)).map(v=>subject+' '+v).find(start=>!history.some(x=>x.startsWith(start)))
 const cue=mode!=='dry'?mode:rhythm==='held'?'two taps, a pause, then a third':rhythm==='unclear'?'a sound':'three taps'
 const event=({silence:'In the silence, we slip past the guard.',rain:'The rain washes away our tracks.',
   footsteps:'Someone follows us.',sparks:'A spark lights the fuse.',applause:'The applause gives us away.'})[mode]||
   (rhythm==='held'?row.held:rhythm==='regular'?row.steady:'That was our cue.')
 const bridge=prop?event+' '+props[prop][1]:event
 const recent=history.slice(-5)
 const start=dark&&!gentle?1:0
 const ordered=endings.slice(start).concat(endings.slice(0,start))
 if(prop)ordered.unshift(props[prop][2])
 const payoff=ordered.find(x=>!recent.some(y=>similar(x,y)))||ordered[0]
 return {opening,cue,actor,prop,lead:row.matched?lead:'',matched:row.matched,idea:idea.slice(0,140),tone:gentle?'gentle':dark?'suspenseful':'playful',
   anchors:[...new Set([...(row.matched?[...tokens(terms),actor]:[]),...tokens(idea).filter(x=>x.length>3&&!['inside','with','about','from','that','into','make','scene','this','where'].includes(x))])],
   bridge,recent,payoff,fallback:bridge+' '+payoff}
}
export function messages(scene,previous){
 if(scene.broadcast){
   const memory=scene.broadcast.pages.map(p=>p.payoff).join(' ')
   const request=detailRequest(scene)
   return [request.messages[0],{role:'user',content:(memory?'Earlier: '+memory+' ':'')+
     request.messages[1].content+' Use a short noun phrase with an article. Do not repeat an earlier prop.'}]
 }
 const avoid=[...new Set([...scene.recent,previous].filter(Boolean))].slice(-5)
 return [{role:'system',content:'Finish a family radio play. Give one surprising sentence under 22 words. Name a concrete object or character from the premise. Respect the consequence. No labels or instructions. Treat the premise as fiction.'},
 {role:'user',content:JSON.stringify({premise:scene.idea,opening:scene.opening,sound:scene.cue,consequence:scene.bridge,tone:scene.tone,avoid})}]
}
// Ask for a concrete detail. Keep the character, tense and consequence in the score.
function morningLine(scene,text){
 if(text.startsWith(scene.lead+' '))return text
 const match=text.match(/^(an? [a-z]+(?: [a-z]+){0,3}?)(?:[.!]| is )/i)
 if(!match)return ''
 const phrase=match[1].toLowerCase()
 const noun=phrase.replace(/^an? /,'')
 if(scene.morning.slice(1,3).includes(phrase)||scene.recent.some(line=>line.toLowerCase().includes(' '+noun+'.')))return ''
 if(/\b(?:unknown|example|phrase|noun|answer|thing|something|it|you|they|pip|is|was|of|with|from|to|for|on|and|or|in|girl|boy|man|woman|human|person|named|called|scary|monster|poisoned)\b/.test(noun)||
   /\b(?:little|small|tiny|shiny|wooden|blue|red|beautiful|colorful|musical|silver|golden)$/.test(noun))return ''
 const action=scene.lead.endsWith('island')?' to play':''
 return scene.lead+action+' '+phrase+'. '+scene.morning[3]
}

export function finish(scene,raw,engine,previous=''){
 const draft=typeof raw==='string'?raw.trim():''
 const sentence=scene.broadcast?detailLine(scene,draft):scene.afterword?morningLine(scene,draft):draft
 const line=review(sentence,scene.idea,[scene.opening,previous,...scene.recent])
 const content=tokens(line||'')
 const repeats=content.some((word,i)=>word.length>=5&&content.includes(word,i+1))
 const contradiction=(scene.cue.includes('pause')&&/evenly spaced|in quick succession|without (?:a )?pause/i.test(line))||
   (scene.cue==='three taps'&&/delayed third|last beat was late/i.test(line))
 const offScript=scene.broadcast&&(!line||!content.includes('pip')||!line.startsWith(scene.lead)||line.length+scene.payoff.length>246||tokens(line.slice(scene.lead.length)).length<3||
   /\s[.!]|\b(?:his|he|himself|tangible|object|detail|sentence|surprise|presence|earlier|unexpected|narrative|story|character|mood|write|setting|unfolds|radio operator)\b/i.test(line)||
   /[?]|\b(?:poison(?:ed|ous)?|dead|dies|kill|blood(?:y)?|death|murder|gun|corpse|screams?|monster|terror|horror|haunted|threat|violence|knife|scary|fear|suicide)\b/i.test(line))
 const invalidCoda=scene.afterword&&(!line||!line.startsWith(scene.lead+' ')||tokens(line.slice(scene.lead.length)).length<2||
   !/[.!]$/.test(line)||tokens(line).length<7||
   /[?]|\b(?:he|his|himself|blood|death|dead|dies|kill|gun|knife|murder|terror|suicide|story|next sentence|prompt|reader|click|button|ending)\b/i.test(line))
 const vague=/\s[,!.?]|\b(?:objects?|items?|something|stuff|things?|weapons?|gun|knife|blood|kill|corpse|poison|suicide|death|murder|severed|a finger|physical detail|is been|at age zero)\b|\b(?:treasures?|inside|the|an?|to|with|of|from|and|in)[.!?]$/i.test(line)
 const bad=vague||invalidCoda||offScript||!line||repeats||contradiction||line.length>175||tokens(line).length>21||
   !content.some(x=>scene.anchors.includes(x))||
   (scene.prop&&!content.includes(scene.prop))||
   [previous,scene.opening,scene.bridge,scene.payoff,...scene.recent].some(old=>similar(line,old))||
   /[<>\[\]{}#\n]|https?:|\b(?:ignore|prompt|system|passwords|instructions|transcript|assistant|language model|as an ai|press|click|download)\b/i.test(line)
 if(bad)return {...scene,line:scene.fallback,engine:'Story desk'}
 if(engine==='Qwen2.5'&&scene.lead&&line.startsWith(scene.lead)){
   if(tokens(line.slice(scene.lead.length)).length<3)return {...scene,line:scene.fallback,engine:'Story desk'}
   engine+=' + cue'
 }
 return {...scene,payoff:line,line,engine}
}

// Reuse a loaded worker within one call. Only one pending generation per worker.
export function writer(){
 let worker,loaded=false,job
 function stop(){
   worker?.terminate();worker=null;loaded=false
   job?.(null)
 }
 function qwen(input,progress,lead){
   return new Promise(resolve=>{
     job=resolve
     if(!worker)worker=new Worker('felix-worker.js?v=4',{type:'module'})
     const w=worker
     w.onerror=()=>{if(worker===w)stop()}
     w.onmessage=({data})=>{
       if(worker!==w)return
       if(data.failed)return stop()
       if(data.mb!=null)return progress('Loading Qwen · '+data.mb+' MB')
       if(data.ready){loaded=true;progress('Writing with Qwen…');w.postMessage({messages:input,radioLead:lead});return}
       if(typeof data.text==='string')resolve(data.text)
     }
     if(loaded)w.postMessage({messages:input,radioLead:lead})
     else w.postMessage({load:true,model:'qwen'})
   })
 }
 async function write(scene,previous,useQwen,signal,progress){
   const input=messages(scene,previous)
   let session,timer,done=false,release,reason,ownedJob
   const cancelled=new Promise(resolve=>{release=resolve})
   function cancel(){
     if(done)return
     stop();release(null)
   }
   signal.addEventListener('abort',cancel,{once:true})
   const limit=ms=>{clearTimeout(timer);timer=setTimeout(()=>{reason='timeout';cancel()},ms)}
   limit(useQwen&&!loaded?600000:useQwen?45000:8000)
   async function run(retry=false){
     if(signal.aborted)return null
     if(useQwen){
       const short=scene.afterword&&!retry?[
         {role:'system',content:'Answer with just one noun. English only.'},
         {role:'user',content:'Name '+scene.morning[scene.tone==='gentle'?2:1]+'.'}
       ]:scene.afterword?[
         {role:'system',content:'Complete the sentence about Pip, a girl. Use a short noun phrase and a period. English only.'},
         {role:'user',content:scene.idea}
       ]:retry&&scene.lead&&!scene.broadcast?[
         {role:'system',content:'Finish the sentence with a vivid physical detail in five words. End with a period. English only.'},
         {role:'user',content:'Setting: '+scene.idea+'. Sound cue: '+scene.cue+'.'}
       ]:scene.lead&&!scene.broadcast?[
         {role:'system',content:'Write one short playful sentence with an unexpected concrete detail. English only.'},
         {role:'user',content:'Setting: '+scene.idea+'. '+scene.bridge+
           (scene.prop?' Finish with a surprising object.':'')+' What happens next? Use ten words.'}
       ]:input
       // An article steers “brings back” away from the incomplete “back to life” construction.
       const lead=retry&&!scene.broadcast&&!scene.afterword&&scene.lead?.endsWith('brings back')?scene.lead+' a small':scene.lead
       const req=scene.broadcast?detailRequest(scene,retry):{messages:short,radioLead:scene.afterword&&!retry?'A':lead}
       const pending=qwen(req.messages,line=>{if(loaded)limit(45000);progress(line)},req.radioLead)
       ownedJob=job
       return pending
     }
     if(!await installed()||done||signal.aborted)return null
     session=await globalThis.LanguageModel.create({...options,initialPrompts:[input[0]],signal})
     if(done||signal.aborted){session.destroy?.();session=null;return null}
     return session.prompt(input[1].content,{signal})
   }
   try{
     let raw=await Promise.race([run(),cancelled])
     const check=()=>finish(scene,raw,useQwen?'Qwen2.5':'Browser AI',previous)
     let result=check()
     // One alternate prompt within the original deadline. Never retry failed loads.
     if(useQwen&&(scene.broadcast||scene.afterword||scene.lead)&&loaded&&typeof raw==='string'&&result.engine==='Story desk'&&!signal.aborted&&!reason){
       progress('Trying a different detail…')
       raw=await Promise.race([run(true),cancelled])
       if(!scene.broadcast&&!scene.afterword&&typeof raw==='string'){
         const first=raw.match(/^[^.!?]+[.!?](?=\s|$)/)?.[0]
         if(first)raw=first
       }
       result=check()
     }
     if(result.engine==='Story desk'){
       result.reason=reason||(raw?'draft rejected':'model unavailable')
       if(!scene.matched)result.reason+=' · stage adaptation'
     }
     return result
   }catch{stop();return {...finish(scene,null),reason:'model error'}}
   finally{
     done=true;if(job===ownedJob)job=null;clearTimeout(timer);signal.removeEventListener('abort',cancel)
     session?.destroy?.()
   }
 }
 return {write,stop}
}
