// Only use accepted lines in the active take stack. Never quote the raw pitch.
export function takeNote(stack,question){
 const now=stack.at(-1)?.scene
 if(!now||now.broadcast)return
 const prior=stack.at(-2)?.scene
 if(/^(?:what changed|compare (?:the )?takes|what was different)$/i.test(question)){
   if(!prior||prior.broadcast)return 'Give me a second take and I’ll put the two side by side.'
   if(prior.payoff===now.payoff)return 'Same ending both times. Try another take and change the rhythm.'
   return 'First we had this. '+prior.payoff+' Then you changed it. '+now.payoff
 }
 if(/^(?:what happened|remind me|recap|what did we make|what do you remember)$/i.test(question))
   return 'Here’s the bit I’d keep. '+now.bridge+' '+now.payoff
}

// Keep comfort requests ahead of the dramatic reading.
export function reading(style,part,gentle,dark){
 if(gentle)return {rate:.88,pitch:1}
 if(part==='recast')return {rate:dark?.86:.94,pitch:dark?.89:.98}
 if(part==='reveal')return {rate:dark?.89:1.03,pitch:dark?.9:1.08}
 if(part==='question')return {rate:.96,pitch:1.06}
 return style
}
