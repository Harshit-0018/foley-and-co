// The model names a prop. The director supplies its job in the chosen scene.
// Each row holds the action, two tone prompts and an alternate sentence cue.
const props={
 start:['a clue sketched on','a treasure map symbol','a childhood drawing','a folded map stamped with a golden','treasure map'],
 lamp:['a paper boat carrying','a small wooden toy','a small woodland animal','a paper boat carrying a tiny','childhood keepsake'],
 sail:['a mug painted with','a colorful sea creature','a friendly bird','a mug painted with a blue','seaside kitchen'],
 shore:['a tiny door set with','a colorful gemstone','a precious stone','a tiny door made of polished','fairy beach house'],
 bell:['a spoon shaped like','a musical instrument','a small musical instrument','a spoon shaped like a miniature','musical instrument'],
 call:['a sugar cube shaped like','a small animal','a woodland animal','a sugar cube shaped like a small','garden animal'],
 listen:['a little brass bird holding','a flower','a spring flower','a little brass bird holding a silver','lucky charm']
}
const prompt=(system,user)=>[{role:'system',content:system},{role:'user',content:user}]
export function detailRequest(scene,retry=false){
 const [,regular,soft,alternate,topic]=props[scene.broadcast.key]
 if(retry)return {
   messages:prompt('One short sentence for a children’s book. End with a period.',
     'Describe a '+topic+' in a '+scene.tone+' island scene.'),
   radioLead:scene.lead+' '+alternate
 }
 return {messages:prompt('Answer with just one noun. English only.',
   'Name '+(scene.tone==='gentle'?soft:regular)+'.'),radioLead:'A'}
}
const normalize=s=>s.toLowerCase().replace(/[^a-z]+/g,' ').trim().replace(/^(?:the|an|a) /,'')
function usable(scene,fragment){
 const words=fragment.split(/\s+/)
 const key=normalize(fragment)
 if(key.length<3||words.length>6||!/^[a-z][a-z ’'-]*[a-z]$/i.test(fragment))return false
 if(/\b(a|an|the|of|for|by|at|on|or|and|with|in|from|into|like|to|her|their|was|is|has|as|its|that|which|small|tiny|little|big|blue|beautiful|bright|red|silver|golden|miniature|polished|shiny)$/i.test(fragment))return false
 if(/\b(?:itself|version|person|human|child|kid|man|woman|boy|girl|baby|captain|noun|phrase|adjective|prompt|answer|children|words|something|nothing|anything|pip|my|your|yourself|you|we|i|she|they|unknown|example|complete)\b/i.test(fragment))return false
 if(props[scene.broadcast.key].slice(1,3).some(hint=>normalize(hint)===key))return false
 return !scene.recent.some(old=>normalize(old).endsWith(' '+key))
}
export function detailLine(scene,draft){
 const sentence=draft.match(/^[^.!?]+[.!]/)?.[0]||''
 const [action,,,alternate]=props[scene.broadcast.key]
 const intro=scene.lead+' '+action
 if(/^(a|an|the) /i.test(sentence)){
   // Only take the subject of a definition, not its explanation.
   const noun=sentence.slice(0,-1).split(/ (?:is|was|named) /i)[0].toLowerCase()
   return usable(scene,noun)?intro+' '+noun+'.':''
 }
 if(!sentence.startsWith(scene.lead+' '))return ''
 const line=sentence.replace(/, (?:and |but |who |which |where |while |leading |then |he |she |it ).*$/i,'.')
 const lead=[scene.lead+' '+alternate,intro].find(x=>line.startsWith(x+' ')||line===x+'.')
 if(lead&&!usable(scene,line.slice(lead.length,-1).trim()))return ''
 return line
}
