import score from '../broadcast.json' with {type:'json'}
export const {acts,routes}=score
const {soft,signals,held,why}=score
export function motivation(scene){
 const key=scene.broadcast.key
 if(scene.broadcast.delayed&&held[key])return 'That pause was your signature. '+held[key]
 return why[key]
}
// Only revise artistic directions. A correction cannot authorize a control action.
export function revision(raw){
 const text=raw.trim().replace(/[.!?]+$/,'')
 const parts=text.split(/(?:^|[,; —-]+)(?:no[, ]+wait|actually|scratch that|i mean|on second thought|no|wait)[, —-]+/i)
 const last=parts.at(-1).trim()
 return /^(?:(?:the |a )?(?:first|second|one|two|lamp|bell|boat|shore|listen|call|ring|light|board|stay)|improvise|make it|take us to|set it in|switch to|try|turn my knocks into)\b/i.test(last)?last:text
}
const clean=s=>s.toLowerCase().replace(/[^a-z ]/g,'').replace(/\b(?:the|please|i|lets|choose|to|want)\b/g,'').replace(/\s+/g,' ').trim()
export function decide(scene,words){
 const b=scene?.broadcast
 if(!b?.choices.length)return
 const q=clean(revision(words))
 if(!q)return
 const index=/^(first|first one|one|left)$/.test(q)?0:/^(second|second one|two|right)$/.test(q)?1:
   b.choices.findIndex(x=>[clean(x),clean(x).split(' ')[0],clean(x).split(' ').at(-1)].includes(q))
 return routes[b.key][index]
}
export function chapter(key,previous,rhythm,gentle,mode){
 const before=previous?.broadcast
 if(key!=='start'&&!routes[before?.key]?.includes(key))throw Error('Invalid branch')
 const [opening,beat,payoff,choices,prop,lead]=acts[key]
 const path=key==='start'?[]:[...before.path,before.choices[routes[before.key].indexOf(key)]]
 const signal=signals[mode==='silence'?'silence':mode!=='dry'?'effect':rhythm==='held'||rhythm==='unclear'?rhythm:'regular']
 const delayed=before?.delayed??(rhythm==='held'&&mode!=='silence')
 const bridge=key==='start'?signal:beat
 const memory=key==='start'?[]:before.pages
 const tone=gentle?'gentle':'curious'
 const intro=gentle?soft[key]:opening
 const idea='Pip is an island radio operator. '+path.join('. ')+'. '+intro+' '+bridge
 const fallback=bridge+' '+payoff
 return {actor:'pip',opening:intro,bridge,prop,lead,idea,matched:true,tone,cue:mode!=='dry'?mode:rhythm==='held'?'two taps, a pause, then a third':rhythm==='unclear'?'a sound':'three taps',
   anchors:['pip',prop],recent:memory.map(x=>x.detail),payoff,fallback,
   broadcast:{key,path,choices,pages:memory,delayed}}
}
export function stage(scene){
 const b=scene.broadcast
 const detail=scene.engine==='Story desk'?'':scene.payoff
 // Keep the same resolution in captions, the next prompt and the exported script.
 const resolution=(b.delayed&&held[b.key])||acts[b.key][2]
 const payoff=[detail,resolution].filter(Boolean).join(' ')
 const page={opening:scene.opening,bridge:scene.bridge,payoff,resolution,detail,engine:scene.engine}
 const question=b.choices.length?' '+b.choices.join(' or ')+'?':''
 return {...scene,payoff,line:scene.bridge+' '+payoff+question,
   broadcast:{...b,pages:[...b.pages,page]}}
}
export function resumeScene(key,rhythm,gentle,mode){
 if(!routes.start.includes(key))throw Error('Unknown bookmark')
 const authored=(k,prev)=>stage({...chapter(k,prev,rhythm,gentle,mode),engine:'Story desk'})
 const first=authored('start')
 return [first,authored(key,first)]
}
export function recall(scene){
 const {path,pages}=scene.broadcast
 return ['Pip is the island radio operator.',path.length?'You chose to '+path.join(', then ').toLowerCase()+'.':'We’re deciding how to find home.',pages.at(-1).payoff].join(' ')
}

// A speculative afterword never overwrites the ending on the master recording.
export function afterword(scene){
 const {key,pages}=scene.broadcast
 if(!score.tomorrow[key])return null
 const closing=pages.at(-1).payoff
 return {idea:'The morning after this ending, what does Pip do? '+closing,
   opening:scene.opening,bridge:closing,cue:scene.cue,tone:scene.tone,
   lead:({sail:'The next morning Pip pours tea for',shore:'The next morning Pip guides a boat to',call:'The next morning Pip sends her brother',listen:'The next morning Pip teaches the island'})[key],anchors:['pip'],prop:'',matched:true,
   recent:pages.map(page=>page.payoff),actor:'pip',afterword:true,
   fallback:score.tomorrow[key],payoff:score.tomorrow[key]}
}
