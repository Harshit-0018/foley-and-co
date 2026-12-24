import {improv} from './improv.mjs'
// Authored radio beats. Each scene has its own cast, sound motif and two endings.
const plays=[
 ['the pianist','Ivy Ivory','Finch Keyes',
  'runs a finger along the keys. Every note is silent except the one under the lock.',
  'Under that key is a photograph of this room, taken tomorrow. Look closely. We’re both in it.',
  'The photograph curls at the edges. From inside the piano, my own voice whispers, “Don’t let me out twice.”',
  'I tape the photograph above the keys. By morning there’s a third person in it, waving a tiny tuning fork.',
  'The knocks are a duet. Someone on the other side has been waiting for you to play the next three notes.',
  'the last piano key'],
 ['the mayor','Mayor Benedict Scramble','Mayor Yolanda Yolk',
  'bangs a teaspoon like a gavel. A bit of toast falls out of the official hat.',
  'The smallest hen pecks the toast three times. Under the butter is the missing breakfast receipt.',
  'The receipt lists two breakfasts. The chair beside the mayor is empty, but somebody is still chewing.',
  'The jury sentences the mayor to a month of washing up. Twelve hens slide their plates forward at once.',
  'The mayor ate the eggs, but the cook hid the receipt. The hens paid her in advance for a really good trial.',
  'the breakfast receipt'],
 ['the knight','Sir Steep','Dame Earl Grey',
  'raises a teaspoon for a lance. The dragon lowers one enormous eyelid for a shield.',
  'Three taps on porcelain. A tiny voice inside the sugar bowl calls, “Second round!”',
  'The dragon stops smiling. Across the table, a hundred teacups start to rattle.',
  'The dragon blows a bubble big enough to carry the knight home. It smells faintly of peppermint.',
  'The knight picked a fight to keep the tea warm. One polite sneeze from a dragon should do it.',
  'the sugar bowl'],
 ['the conductor','Nell Noon','Dusty Bell',
  'punches a hole in my ticket. Sunlight comes through it, though the station is dark.',
  'Three clicks from the ticket punch. Outside, the station sign turns back into a sapling.',
  'I check the date on my ticket. The ink is fresh, and I’m due to be born in ten years.',
  'I step onto the platform ten years early. Dad is still there, saving me the window seat.',
  'The train didn’t run late. The station clock jumped ten years every time the conductor punched a ticket.',
  'the ticket punch'],
 ['the courier','Pip Orbit','Comet Jones',
  'holds the parcel to the window. For a second the moon outside looks whole.',
  'Three taps from the parcel. A matching set comes back through the glass, half a second late.',
  'We peel off the stamp. Behind it is a tiny window looking straight back into our room.',
  'We send the parcel up on a kite. The two halves click together, and the tide comes in to applause.',
  'The moon posted half of itself to get a closer look at the sea. The return address is a tide pool.',
  'the moon parcel']
]
export function rehearsal(index){
 const [role,first,second,action,clue,dark,warm,why,prop]=plays[index]
 let name=first,beat=0,tone='',last='',named=false
 const finish=()=>tone==='dark'?dark:warm
 const subplot=improv(index)
 function answer(raw,rhythm){
   const q=raw.toLowerCase().trim().replace(/[.!?]+$/,'')
   const custom=raw.match(/^(?:let.s )?(?:call|name|rename) (?:him|her|them|the \w+) ([\p{L}][\p{L} ’'-]{0,34})[.!]?$/iu)
   if(custom){name=custom[1].trim();named=true;beat=0;return 'Right, '+name+' it is. Let’s hear what happens after the knocks.'}
   if(/^(hi|hello|hey|hiya)( felix)?$|^who are you$/.test(q))return 'Felix here. I’ve got '+role+' on standby. Shall we give '+role+' a name or go straight to the next scene?'
   if(/\b(name|named|called)\b/.test(q)&&!/\b(my|your) name\b/.test(q)&&(!/\b(mayor|knight|conductor|pianist|courier)\b/.test(q)||q.includes(role.slice(4)))){
     if(named&&/different|another|new |funny|else/.test(q))name=name===first?second:first
     named=true
     return name+'. '+['Even the piano calls for an encore.','That’s the name on the breakfast receipt.','The kettle whistles whenever I say it.','Listen for that name over the station speaker.','It’s written on the stamp in silver ink.'][index]
   }
   const line=subplot.respond(q,name,rhythm)
   if(line)return line
   if(/\b(ending|end it|twist|scarier|spooky|spookier|scary|darker|creepy|eerie|sinister|happier|happy|gentler|warmer|lighter|sweet|cheerful)\b/.test(q))subplot.reset()
   if(/^(why|how come)\b|\b(explain the (twist|ending)|who .*stole|who .*stolen|what do the knocks mean)\b/.test(q))return why
   if(/\bless scary\b/.test(q)){tone='warm';beat=3;return warm}
   if(/\b(scarier|spooky|spookier|scary|darker|creepy|eerie|sinister)\b/.test(q)){tone='dark';beat=3;return dark}
   if(/\b(happier|happy|gentler|warmer|lighter|sweet|funnier|less scary|cheerful)\b/.test(q)){tone='warm';beat=3;return warm}
   if(/\b(ending|end it|twist|alternate end|how does .*end)\b/.test(q)){
     tone=tone==='warm'?'dark':'warm';beat=3;return finish()
   }
   if(/^(again|repeat|say that again|what did you say)$/.test(q)&&last)return last
   if(/\b(continue|next|investigate|go on|then what|and then|what happens|keep going|tell me (a|the) story|carry on)\b/.test(q)){
     if(beat===0){beat++;return name+' '+action}
     if(beat===1){beat++;return clue}
     if(beat===2){beat++;tone=tone||'warm';return finish()}
     beat=0
     return 'That’s our curtain. Want another take? We can change the ending or give '+role+' a different name.'
   }
   return null
 }
 return {
   options:subplot.options,
   details:()=>({name,...subplot.details()}),
   respond(raw,rhythm){const text=answer(raw,rhythm);if(text)last=text;return text},
   context:()=>role+' is '+name+'. The key prop is '+prop+'. '+(tone?'The ending is '+tone+'. ':'')+(last?'Last direction: '+last:'')+subplot.context(),
   fallback:()=>'Let’s try a close-up of '+prop+'. Should '+name+' investigate, or shall we cut to a darker ending?'
 }
}

// A small model sometimes echoes the question, role labels or an unfinished line.
export function review(raw,question,previous=[],lead=''){
 const clean=s=>s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()
 const answer=raw.trim().replace(/^Felix:\s*/i,'')
 const sentences=answer.match(/^.*?[.!?]+["’”']?(?=\s|$)(?:\s+.*?[.!?]+["’”']?(?=\s|$))?/s)
 const line=sentences?.[0]||''
 if(lead&&clean(lead).startsWith(clean(line)))return null
 if(/^(what happens next|continue|go on|then what|and then)[?.!]?$/i.test(question)&&line.includes('?'))return null
 if(line.length<10||line.length>320||/\.\.\.|…|\b(?:user|assistant|system):|as an ai|language model|i (?:heard|can hear) your|\b(\w+)(?:\s+\1){2}/i.test(line))return null
 if([question,...previous].some(s=>clean(s)===clean(line)))return null
 const words=clean(line).split(' ')
 // Match short loops even when the model switches between singular and plural.
 const stems=words.map(w=>w.length>4?w.replace(/s$/,''):w)
 const seen=new Set()
 for(let i=2;i<stems.length;i++){
   const phrase=stems.slice(i-2,i+1).join(' ')
   if(seen.has(phrase))return null
   seen.add(phrase)
 }
 if(words.length>9&&new Set(words).size<words.length*.55)return null
 return line
}
