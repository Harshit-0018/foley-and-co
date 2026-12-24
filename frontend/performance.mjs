// Resolve common spoken directions against the choices actually on the desk.
export function direction(raw,choices){
 const line=raw.trim().replace(/^(?:hey[ ,]+)?felix[ ,]+/i,'')
   .replace(/^(?:please|can you|could you|let’s|let's) +/i,'')
   .replace(/[, ]+please[.!?]*$/i,'').replace(/[.!?]+$/,'').trim()
 if(/^(?:the )?(?:first|1st|option (?:one|1))(?: one| choice)?$/i.test(line))return choices[0]
 if(/^(?:the )?(?:second|2nd|option (?:two|2))(?: one| choice)?$/i.test(line))return choices[1]
 if(/^(?:keep going|carry on|go ahead|go on|continue the story)$/i.test(line))return 'Go on'
 if(/^(?:turn it up a notch|make (?:it|this) (?:more suspenseful|spooky|scary))$/i.test(line))return 'Darker ending'
 if(/^(?:lighten (?:it|things) up|make (?:it|this) less scary)$/i.test(line))return 'Less scary'
 return line||raw.trim()
}

// Short original musical signatures: felt piano, muted brass, bells, train and orbit.
const scores=[
 [[196,196,294],'sine',.95],
 [[330,392,247],'triangle',1.06],
 [[523,659,784],'sine',1],
 [[220,330,440],'triangle',.94],
 [[294,440,587],'sine',.98]
]
export function performance(index,question,dark){
 const [notes,wave,speed]=scores[index]
 const playful=/\b(funny|funnier|laugh|less scary|happier|lighter|original ending|ending a)\b/i.test(question)
 const suspense=!playful&&(dark||/\b(darker|scarier|spookier|after dark|ending b)\b/i.test(question))
 const surprise=/^(?:why|what.s hidden|who set|what if)/i.test(question)
 return {
  rate:playful?1.09:suspense?.86:surprise?.93:speed,
  pitch:playful?1.14:suspense?.86:surprise?1.08:1,
  wave,
  notes:suspense?notes.map(n=>n*.75).reverse():notes,
  times:suspense?[0,.13,.48]:playful?[0,.075,.16]:[0,.105,.26]
 }
}

export function playScore(context,score){
 const start=context.currentTime+.01
 const voices=score.notes.map((frequency,i)=>{
   const at=start+score.times[i]
   const oscillator=context.createOscillator(),gain=context.createGain()
   oscillator.type=score.wave
   oscillator.frequency.value=frequency
   gain.gain.setValueAtTime(0,at)
   gain.gain.linearRampToValueAtTime(.055,at+.015)
   gain.gain.exponentialRampToValueAtTime(.0001,at+.32)
   oscillator.connect(gain).connect(context.destination)
   oscillator.start(at)
   oscillator.stop(at+.34)
   return gain
 })
 return ()=>voices.forEach(gain=>gain.disconnect())
}
