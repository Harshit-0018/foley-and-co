import {rehearsal} from './story.mjs'
import {direction} from './performance.mjs'

const props=[['Bell','Key'],['Spoon','Cup'],['Coin','Thimble'],['Ticket','Watch'],['Shell','Bottle']]
export function guidedScene(index,rhythm,picks){
 const sounds=props[index]
 const desk=rehearsal(index)
 const cue=({held:'Your last knock came late.',regular:'You gave me three even beats.',
   unclear:'I’ll use your sound without guessing its rhythm.'})[rhythm]||'I’ve got three studio knocks.'
 if(!picks.length)return {line:cue+' Pick a prop. '+sounds.join(' or ').toLowerCase()+'?',choices:sounds}
 const prop=picks[0].toLowerCase()
 desk.respond('Add a '+prop)
 const setup=desk.respond('Follow the knocks',rhythm==='unclear'?undefined:rhythm)
 if(picks.length===1)return {line:'Keep the '+prop+' close. '+setup,choices:desk.options()}
 const scene=desk.respond(picks[1])
 if(picks.length===2)return {line:scene+' Which ending? Original or After dark?',choices:['Original','After dark']}
 const action=picks[1].toLowerCase()
 return {line:'You chose to '+action+'. Keep that '+prop+' still. Listen for '+(rhythm?'your own take':'the studio knocks')+' in the '+picks[2]+' cut.',choices:[]}
}

export function interpret(words,choices){
 const q=direction(words,choices).toLowerCase().replace(/^(?:i choose |i pick |the |a )/,'')
 if(/^(stop|stop listening|cancel|cut|exit|pause)$/.test(q))return 'stop'
 if(/^(repeat|again|say that again)$/.test(q))return 'repeat'
 if(/^(one|1|first)$/.test(q))return choices[0]
 if(/^(two|2|second)$/.test(q))return choices[1]
 if(choices[0]==='Original'){
   if(/^(after dark|dark|darker ending|ending b)$/.test(q))return choices[1]
   if(/^(less scary|original ending|ending a)$/.test(q))return choices[0]
 }
 return choices.find(x=>x.toLowerCase()===q)||null
}
