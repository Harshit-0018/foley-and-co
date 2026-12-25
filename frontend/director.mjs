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

// A small, call-local cast list. Store genres only, never a second audio clip.
export function production(){
 const roles=[]
 let mood='steady'
 const reset=()=>{roles.length=0}
 return {
   reset,
   clear(){reset();mood='steady'},
   get gentle(){return mood==='gentle'},
   register(genre){
     if(roles.at(-1)!==genre)roles.push(genre)
     if(roles.length>5)roles.shift()
   },
   react(q){
     if(/^(?:i(?:’m|'m| am| feel) (?:a little |really )?(?:scared|nervous|afraid|worried)|too scary|go easy on me|make it gentler)$/i.test(q))mood='gentle'
     if(/^(?:i(?:’m|'m| am) (?:ready|excited|brave)|let’s go big|surprise me|give me a scare|make it tense)$/i.test(q))mood='bold'
   },
   callback(genre,artist){
     const old=roles.slice().reverse().find(g=>g!==genre)
     if(!old)return 'Give that sound a second job first. Say “'+(genre==='comedy'?'launch code':'gavel')+'”.'
     const cue={steady:'Listen closely.',gentle:'Softly now.',bold:'Full volume, orchestra!'}[mood]
     const location={mystery:'inside the piano',comedy:'under the judge’s bench',space:'inside the lunar parcel',western:'behind the ticket window',fantasy:'at the bottom of the teacup'}[genre]
     return (artist?artist+', ':'')+cue+' Remember when we needed '+parts[old][0]+'? It’s answering from '+location+'. Say “replay” to hear the scene.'
   },
   credits(artist,recorded){
     if(!roles.length)return 'We need a scene before we roll credits. Say “quick show”.'
     const list=[...new Set(roles)].map(g=>parts[g][0])
     const cast=list.length===1?list[0]:list.slice(0,-1).join(', ')+' and '+list.at(-1)
     const by=recorded?'Sound by '+(artist||'you')+'.':(artist?'Directed by '+artist+'. ':'')+'Sound by the studio.'
     return 'That’s a wrap! One sound played '+cast+'. '+by+' Felix here, signing off.'
   }
 }
}
