// Only the current clip survives. Compare timing before replacing it.
const parts={
 mystery:['a secret knock','Your brother hesitates under the piano lid.','Your brother still knows the code.'],
 comedy:['a gavel','Even the judge is afraid of those hens.','Order! Those hens have had the floor long enough.'],
 fantasy:['a tiny spoon','The knight nearly loses his nerve.','That little knight is spoiling for a fight.'],
 western:['a station clock','That clock just lost another year.','First train in ten years, right on time.'],
 space:['a launch code','Even the moon held its breath.','The parcel knows our launch code.']
}
export function beatNote(take,previous){
 if(take.rhythm==='unclear')return 'I kept your sound, but I couldn’t count three taps. Try three separate knocks.'
 const gap=take.gapMs
 const delta=previous?.gapMs==null?0:gap-previous.gapMs
 return Math.abs(delta)>=100
   ?delta>0?'You waited longer this time.':'You came in sooner this time.'
   :take.rhythm==='held'?'That pause before the third knock!':'Three clean knocks!'
}
export function feedback(genre,take){
 if(take.rhythm==='unclear')return take.beat
 const beat=take.beat
 return beat+' '+parts[genre][take.rhythm==='held'?1:2]
}
export function recast(from,to,take){
 const sound=take?'Your sound':'The studio sound'
 return sound+' was '+parts[from][0]+'. Now it’s '+parts[to][0]+'.'
}
export function casting(q){
 const match=q.match(/^(?:(?:make (?:it|this|that|them|my knocks)|turn (?:it|this|them|my knocks) into|switch to|take me to|try|use) )?(?:(?:a|the|an) )?(courtroom|trial|gavel|court|piano|secret knock|dragon|spoon|train|station clock|moon|launch code|spaceship)$/i)
 if(!match)return
 return ({courtroom:'comedy',trial:'comedy',gavel:'comedy',court:'comedy',piano:'mystery','secret knock':'mystery',dragon:'fantasy',spoon:'fantasy',train:'western','station clock':'western',moon:'space','launch code':'space',spaceship:'space'})[match[1].toLowerCase()]
}
