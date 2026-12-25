import {rehearsal} from './story.mjs'
import {instant} from './instant.mjs'

// Authored responses. Nothing here reads raw audio, stores transcripts or calls a model.
const settings=[
 ['the piano','One key rises on its own.','A small hand waves from the music stand.','A tuning fork sneezes in B flat.'],
 ['the witness stand','The empty chair creaks.','The smallest hen offers us a seat under her wing.','The judge bangs a crumpet instead of the gavel.'],
 ['the teacup','A second dragon stirs beneath the saucer.','The dragon curls around the cup to keep everyone warm.','A sugar cube raises a tiny white napkin.'],
 ['the ticket booth','The station bell rings thirteen times.','The conductor keeps the last train waiting for us.','A tumbleweed rolls up and asks for a return ticket.'],
 ['the parcel','A breath fogs the glass from outside.','A paper moon unfolds into a night-light.','A postage stamp sneezes and launches itself into orbit.']
]
const twists=[
 [/\b(time (?:stops|freezes)|freeze time|stop time|clock stops)\b/i,
  'Everything freezes except the sound of one knock.',['Catch the sound','Let it pass'],
  ['The knock warms your palm. You open your fingers and the whole room rushes forward one second.',
   'The knock lands tomorrow. A reply comes back before we even ask the question.'],
  'The clock runs on applause. When the audience stopped clapping, your knock was the only beat left.'],
 [/\b(lights? (?:go|goes|went) out|power (?:fails|goes out)|pitch black|darkness)\b/i,
  'The light goes out. A thin gold line appears on the floor.',['Follow the line','Stay still'],
  ['The line curls into a keyhole. A little daylight leaks through from the other side.',
   'The line draws a circle around your feet. We’re standing in a spotlight after all.'],
  'The stage electrician wired the lights to follow sound. That gold line is the path of your knock.'],
 [/\b(disappears?|disappeared|vanish(?:es|ed)?|invisible)\b/i,
  'Something vanishes, but its shadow stays behind.',['Trace the shadow','Call it back'],
  ['Your fingertip finds a zipper in the shadow. It opens onto a room full of lost things.',
   'The shadow bows, applauds and pulls its owner back on stage.'],
  'The shadow wanted a speaking part. It had to get its owner out of the way first.']
]

function sceneMemory(index){
 const desk=rehearsal(index)
 const [place,ominous,comfort,joke]=settings[index]
 let twist=null,reason='',decision='',last='',miss=0,lastClue=''
 const options=()=>twist?twist[2]:reason?['Why?','Follow the knocks']:desk.options()
 const remember=()=>decision||desk.details().choice
 function answer(raw,rhythm,artist){
   const q=raw.trim().replace(/[.!?]+$/,'')
   const {name,prop}=desk.details()
   const address=artist?artist+', ':''
   const object=prop?'the '+prop:place
   const lastChoice=remember()
   const prompt=()=>options().map(x=>'“'+x.replace(/\?$/,'')+'”').join(' or ')
   const recap=()=>address+'here’s our scene. '+name+' is by '+place+'. '+(prop?'You brought the '+prop+'. ':'')+
     (lastChoice?'You chose to '+lastChoice.toLowerCase()+'. ':'')+'Try '+prompt()+'.'
   if(/^(?:recap|catch me up|where were we|what (?:do you remember|happened so far|did (?:we|i) (?:do|choose|pick|decide)))$/i.test(q))return recap()
   if(/^(?:say that again|repeat(?: that)?|again|what did you say)$/i.test(q))return last||recap()
   if(/^(?:what(?:’s|'s| is) (?:my|our) prop|what did (?:i|we) add)$/i.test(q))return prop?'You brought the '+prop+'.':'No extra prop yet. Try “add a bell”.'
   if(/^(?:what did (?:i|we) (?:name|call) (?:them|him|her)|who is (?:the lead|our lead)|what(?:’s|'s| is) (?:his|her|their) name)$/i.test(q))return name+' has the lead in this one.'
   if(/^(?:what did (?:i record|you hear)|how (?:was my timing|did i knock)|did you hear (?:me|my knocks))$/i.test(q)){
     return ({held:'Two close taps, then a pause before the third. That pause cued After dark.',
      regular:'Three even beats. That rhythm cued the original ending.',
      unclear:'Your take is here. I couldn’t separate three taps, so I used the original.'})[rhythm]||'We’re using studio knocks. Say “record again” to put yours in the scene.'
   }
   if(/^(?:i(?:’m|'m| am| feel) (?:a little |really )?(?:scared|nervous|afraid|worried)|too scary|go easy on me|make it gentler)$/i.test(q)){
     return address+'we can take it slowly. '+comfort+' Say “original” for the lighter cut.'
   }
   if(/^(?:surprise me|give me a scare|make it tense)$/i.test(q))return name+' whispers, “Don’t touch '+object+'.” '+ominous
   if(/^(?:i(?:’m|'m| am) bored|cheer me up|tell me a joke)$/i.test(q))return address+'hold the applause. '+joke
   if(/^(?:what if|suppose|imagine)\b/i.test(q)){
     const found=twists.find(([pattern])=>pattern.test(q))
     if(found){
       twist=found
       return name+' turns towards '+object+'. '+twist[1]+' '+twist[2].join(' or ')+'?'
     }
     if(index!==0||!/\bbrother\b/i.test(q))return 'I haven’t written that turn yet. '+name+' is still by '+object+'. Try '+prompt()+'.'
   }
   if(twist){
     const request=q.toLowerCase().replace(/^(?:i want to|let us|we should|i will|i’ll|i'll) /,'')
     const pick=twist[2].findIndex(x=>x.toLowerCase()===request||x.toLowerCase().split(' ')[0]===request)
     if(pick>=0||/^(?:go on|continue|what happens next)$/i.test(q)){
       const n=Math.max(0,pick)
       decision=twist[2][n]
       reason=twist[4]
       const line=twist[3][n]+' '+name+' marks the spot beside '+object+'.'
       twist=null
       return line
     }
   }
   if(/^(?:where are we|where am i|where is this|what(?:’s|'s| is) (?:hidden|inside).*|who (?:is|was) the (?:villain|suspect|thief))$/i.test(q)){
     const clue=instant(index,q)
     if(clue){
       if(lastClue===clue){lastClue='';return 'Look closer at '+object+'. '+ominous}
       lastClue=clue
       return clue
     }
   }
   if(reason&&!twist&&/^(why|how come|why did that happen)$/i.test(q))return reason
   const before=desk.details().choice
   const reply=desk.respond(q,rhythm)
   if(reply){
     if(before!==desk.details().choice||desk.details().choice?.toLowerCase()===q.toLowerCase())decision=''
     if(!decision||/^(?:follow the knocks|add |use |include |bring in |make it|go on|continue)/i.test(q))reason=''
     if(/^(?:follow the knocks|add |use |include |bring in )/i.test(q))twist=null
     return reply
   }
   const hint=instant(index,q,last)
   if(hint)return hint
   return miss++%2===0?'I’m not sure about that one. '+name+' is waiting by '+object+'. '+'Try '+prompt()+'.':
     'Let’s change the rules of the scene. Ask “what if time stops?” or say “recap”.'
 }
 return {options,reply(raw,rhythm,artist){last=answer(raw,rhythm,artist);return last},
   forgetLine(){last=''},
   resume(rhythm,artist){
     if(twist||remember())return this.reply('recap',rhythm,artist)
     return this.reply('Follow the knocks',rhythm,artist)
   }}
}

// Only the artist's chosen nickname travels between plays. Each play has its own cast.
export function callStory(count){
 let artist='',rooms=Array.from({length:count},(_,i)=>sceneMemory(i))
 return {
   get artist(){return artist},
   options:i=>rooms[i].options(),
   resume:(i,rhythm)=>rooms[i].resume(rhythm,artist),
   forgetLines(){rooms.forEach(room=>room.forgetLine())},
   clear(){artist='';rooms=Array.from({length:count},(_,i)=>sceneMemory(i))},
   reply(i,q,rhythm){
     if(/^forget my name$/i.test(q)){artist='';this.forgetLines();return 'Nickname cleared. Your scene is still here.'}
     if(/^forget me$/i.test(q)){
       this.clear()
       return 'I’ve cleared the nickname and all five rehearsals. Your sound is separate. Say “erase take” to remove it.'
     }
     const alias=q.match(/^(?:call me|my name is) ([\p{L}][\p{L} ’'-]{0,29})[.!?]?$/iu)
     if(alias){
       this.forgetLines()
       artist=alias[1].trim()
       return 'Welcome to the sound desk, '+artist+'. Give me a prop or ask “what if time stops?”'
     }
     if(/^(?:what(?:’s|'s| is) my name|who am i|do you remember (?:me|my name))\??$/i.test(q))return artist?'You’re '+artist+', my sound artist.':'You’re my sound artist. Say “call me” and a nickname if you like.'
     return rooms[i].reply(q,rhythm,artist)
   }
 }
}
