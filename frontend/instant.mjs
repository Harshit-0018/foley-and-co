// Small local word classifier with authored props. Never calls a network service.
const library=[
 ['hide hidden inside pocket contains box bag secret find found clue',[
  'A piano key wrapped in yesterday’s newspaper. The headline says I go missing tonight.',
  'A warm egg wearing a tiny powdered wig. Quiet, I think it’s about to overrule the judge.',
  'A thimble full of seawater. There’s a very small ship still trying to dock.',
  'A brass ticket punched with tomorrow’s date, still warm from the machine.',
  'A return stamp addressed to the bottom of the sea. It smells of salt.']],
 ['villain suspect thief culprit guilty behind trouble enemy',[
  'The piano tuner left one note sharp. That’s where I’d start looking.',
  'I’d question the chef. Every time someone says “alibi,” he whisks a little faster.',
  'The sugar merchant. Count those cubes again. One of them has a door.',
  'The station clock has two hands and no alibi.',
  'Our courier’s shadow signed for the parcel an hour before it arrived.']],
 ['where setting place location city town room world',[
  'An empty concert hall above a bakery. You can hear the bread tins cooling downstairs.',
  'The town hall doubles as a chicken coop. Court starts at the first crow.',
  'We’re inside a chipped blue cup on the dragon’s breakfast table.',
  'The last platform in a desert town. The clock throws the only patch of shade.',
  'A sorting office on the moon. Every envelope has to be tied down.']],
 ['sound music score soundtrack background ambience mood atmosphere',[
  'Let one low note fade right out. Wait a beat before you knock. That silence does half the work.',
  'Give each hen a squeak from a different chair. Now the whole jury can argue at once.',
  'Run a finger along the teeth of a comb. That’s our little knight climbing a ladder.',
  'Brush a sleeve across the table for the desert wind. Tap a pencil for the approaching train.',
  'Hum into an empty mug, then slowly lift it away. Hear the spaceship take off?']]
]
const words=s=>s.toLowerCase().match(/[a-z]+/g)||[]
export function instant(i,q,previous=''){
 const tokens=new Set(words(q))
 if(/^(help|what can you do|how do i play)/i.test(q))return 'Try “What’s hidden inside?”, then “Go on.” You can name the lead, change the ending, or ask for a sound tip.'
 if(/^(thanks|thank you|nice|great|awesome)\b/i.test(q))return 'I’ll keep the tape rolling. One more take?'
 if(/^(who|what) (is|are) (felix|you)/i.test(q))return 'I’m Felix, your radio director. You make the sounds, I’ll make trouble for our characters.'
 const prop=q.match(/^(?:add|use|include|bring in) (?:an? |the )?([a-z][a-z -]{1,26})[.!]?$/i)
 if(prop)return 'Let’s put the '+prop[1].toLowerCase()+' beside '+['the piano','the witness stand','the teacup','the ticket booth','the parcel'][i]+'. On the third knock, it starts ticking. Who set the timer?'
 let best=0,line=''
 for(const [example,lines] of library){
   const score=words(example).reduce((n,w)=>n+Number(tokens.has(w)),0)
   if(score>best){best=score;line=lines[i]}
 }
 if(line&&line!==previous)return line
 return null
}
export const options={expectedInputs:[{type:'text',languages:['en']}],expectedOutputs:[{type:'text',languages:['en']}]}
export async function installed(){
 try{return await globalThis.LanguageModel?.availability(options)==='available'}catch{return false}
}
