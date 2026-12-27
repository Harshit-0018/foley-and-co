// The director owns the plot. A model can add one detail, never rewrite a choice.
export const acts={
 start:['Pip, the last radio operator on the island, has a parcel addressed to a sound.',
   'The parcel ticks against the desk.','Pip unfolds a map of the harbor. Home is a blank space.',
   ['Light the lamp','Ring the bell'],'parcel','Inside the parcel Pip finds'],
 lamp:['You light the lamp. A paper boat slips out of the parcel.',
   'Each pulse of light draws a window on the water.','Pip recognizes the crooked window of her old kitchen.',
   ['Board the boat','Stay ashore'],'lamp','In the light of the lamp Pip spots'],
 bell:['You ring the bell. The parcel opens like a little brass mouth.',
   'Across the bay, a second bell answers.','Pip knows that uneven chime. Her brother made it with a teaspoon.',
   ['Call him back','Listen quietly'],'bell','Beside the bell Pip finds'],
 sail:['Pip steps into the paper boat, still holding the lamp.',
   'The paper unfolds into a kitchen floor.','Two mugs are waiting. For the first time in years, the tea is still warm.',
   [],'boat','At the bottom of the boat Pip finds'],
 shore:['Pip plants the lamp in the sand and lets the boat go.',
   'A hundred small windows flicker on across the bay.','By breakfast the beach has a street name. Pip paints it on the parcel.',
   [],'lamp','Beneath the lamp Pip discovers'],
 call:['Pip calls her brother on the radio. The bell stops.',
   'A spoon clinks against a cup at the other end.','He asks if she still takes two sugars. Pip misses the button twice before she can say yes.',
   [],'radio','Next to the radio Pip notices'],
 listen:['Pip rests her cheek against the silent bell.',
   'Her brother taps out their old bedtime signal from inside the brass.','Pip taps goodnight. Tonight the island leaves its radio on.',
   [],'bell','Inside the bell Pip discovers']
}
const soft={
 start:'Pip keeps the radio on for anyone who feels lonely. A little parcel arrives.',
 lamp:'By the warm glow of the lamp, Pip unpacks a tiny paper boat.',
 bell:'Pip gives the bell a soft nudge. The parcel opens like a flower.',
 sail:'The paper boat rocks gently as Pip climbs aboard with the lamp.',
 shore:'Pip sets the lamp on the sand. The boat sails away in its glow.',
 call:'Pip takes a breath and calls her brother. The bell goes quiet.',
 listen:'Pip hugs the bell and waits. She has all night.'
}
const routes={start:['lamp','bell'],lamp:['sail','shore'],bell:['call','listen']}
export function motivation(scene){
 return {
   start:'Pip is trying to find the sound of home. The lamp can show us a place. The bell might reach someone.',
   lamp:'You chose the lamp. Now Pip can see home. Would you step into the boat or let the light guide others?',
   bell:'You rang the bell and her brother answered. Pip wants to speak, but she’s afraid he won’t recognize her voice.',
   sail:'You boarded the boat. Pip was looking for a house. Two warm cups told her somebody was waiting.',
   shore:'You stayed ashore. Pip has made a home for everyone who can see her lamp.',
   call:'You called him back. After all those years, he still remembers how she takes her tea.',
   listen:'You chose to listen. That little rhythm is the private language Pip shares with her brother.'
 }[scene.broadcast.key]
}
const clean=s=>s.toLowerCase().replace(/[^a-z ]/g,'').replace(/\b(?:the|please|i|lets|choose|to|want)\b/g,'').replace(/\s+/g,' ').trim()
export function decide(scene,words){
 const b=scene?.broadcast
 if(!b?.choices.length)return
 const q=clean(words)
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
 const signal=mode==='silence'?'Pip counts a quiet second.':mode!=='dry'?'Pip marks the sound on her map.':
   rhythm==='held'?'Pip waits through the long gap. On the third knock she smiles.':
   rhythm==='unclear'?'Pip cups one ear to catch that sound.':'Pip taps three dots onto the map.'
 const bridge=key==='start'?signal:beat
 const memory=key==='start'?[]:before.pages
 const tone=gentle?'gentle':'curious'
 const intro=gentle?soft[key]:opening
 const idea='Pip is an island radio operator. '+path.join('. ')+'. '+intro+' '+bridge
 const fallback=bridge+' '+payoff
 return {actor:'pip',opening:intro,bridge,prop,lead,idea,matched:true,tone,cue:mode!=='dry'?mode:rhythm==='held'?'two taps, a pause, then a third':rhythm==='unclear'?'a sound':'three taps',
   anchors:['pip',prop],recent:memory.map(x=>x.detail),payoff,fallback,
   broadcast:{key,path,choices,pages:memory}}
}
export function stage(scene){
 const b=scene.broadcast
 const detail=scene.engine==='Story desk'?'':scene.payoff
 // Keep the same resolution in captions, the next prompt and the exported script.
 const resolution=acts[b.key][2]
 const payoff=[detail,resolution].filter(Boolean).join(' ')
 const page={opening:scene.opening,bridge:scene.bridge,payoff,resolution,detail,engine:scene.engine}
 const question=b.choices.length?' '+b.choices.join(' or ')+'?':''
 return {...scene,payoff,line:scene.bridge+' '+payoff+question,
   broadcast:{...b,pages:[...b.pages,page]}}
}
export function recall(scene){
 const {path,pages}=scene.broadcast
 return ['Pip is the island radio operator.',path.length?'You chose to '+path.join(', then ').toLowerCase()+'.':'We’re deciding how to find home.',pages.at(-1).payoff].join(' ')
}
