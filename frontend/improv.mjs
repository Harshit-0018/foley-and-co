// A short, playable subplot per record. No audio or model access.
const scripts=[
 {
  hook:'The piano knocks back in your brother’s private code.',
  held:'In the gap before your last knock, your brother slips a note under the lid.',
  choices:['Lift the lid','Knock back'],
  results:['Your brother is at the keys. His hands are still. Something under the bench plays your part.',
           'Your brother answers with two taps. He’s saving the third for you.'],
  why:'When you were little, three knocks meant “come get me.” Tonight he left the piano locked from the outside.',
  funny:'Your brother climbs out, straightens his tie and asks if the piano comes in a larger size.',
  timer:'Your brother. He wanted a metronome that could count down to yesterday.'
 },
 {
  hook:'Three taps and the hens call a surprise witness. It’s the toast.',
  held:'In that pause before the last knock, the toast jumps out of the mayor’s hat.',
  choices:['Question the toast','Search the hat'],
  results:['“I saw the whole breakfast,” says the toast. “Both sides.” The butter asks for a lawyer.',
           'A tiny lift opens in the lining. A hen steps out carrying room service for two.'],
  why:'The mayor paid for one egg. Somebody upstairs ordered a dozen on the same bill.',
  funny:'The judge calls for order. Twelve hens ask for the pancakes.',
  timer:'The chef. Apparently a three-minute egg makes an excellent witness if you catch it in time.'
 },
 {
  hook:'The knight taps a challenge. The dragon puts down its cup.',
  held:'That pause gives the knight just enough time to sneak onto the dragon’s spoon.',
  choices:['Raise the spoon','Offer a truce'],
  results:['The spoon bends. Our knight sails over the rim and lands astride a flying biscuit.',
           'The dragon signs in steam. A second signature appears below it, in very small bubbles.'],
  why:'The dragon promised never to swallow a kingdom. Nobody told it where the sugar people lived.',
  funny:'The knight demands a steed. A soggy biscuit volunteers, then promptly goes to pieces.',
  timer:'The knight. At four minutes the tea gets strong enough to lift a sword.'
 },
 {
  hook:'Three clicks wake the clock. A train pulls in on the wrong side of midnight.',
  held:'Between your second and third knocks, the station clock loses ten years.',
  choices:['Board the train','Stop the clock'],
  results:['Your younger self saves you a seat. “You’re late,” you both say.',
           'Every wheel freezes except the one on a toy train. A child winds it back a decade.'],
  why:'The conductor sold the same minute twice. One ticket takes you home and one takes you back.',
  funny:'The conductor apologises for the ten-year delay. The sandwich trolley is still on schedule.',
  timer:'The conductor. Someone has to tell the sun when it’s high noon.'
 },
 {
  hook:'Three taps unlock the moon parcel. A little tide spills across the counter.',
  held:'In the silence before your third knock, the parcel floats an inch off the scale.',
  choices:['Open the parcel','Send it back'],
  results:['A pocket ocean unfolds. Every lighthouse blinks your rhythm at once.',
           'The parcel lands behind you, freshly stamped. The return address is your own desk.'],
  why:'The moon wanted to hear the sea up close. It forgot to put a lid on the tide.',
  funny:'A customs officer weighs the tide and charges the moon for excess baggage.',
  timer:'The moon. It promised to have the sea back before the next high tide.'
 }
]

export function improv(index){
 const s=scripts[index]
 const prompt=s.choices[0]+' or '+s.choices[1].toLowerCase()+'?'
 let prop='',stage='',choice=-1,comic=false
 const options=()=>stage==='timer'?['Who set the timer?','Go on']:
   stage==='choose'?s.choices:stage==='result'?['Why?',s.choices[1-choice]]:
   stage==='why'?['Make it funny','Follow the knocks']:['Follow the knocks',comic?'Add a bell':'Make it funny']
 function respond(q,name,rhythm){
   const add=q.match(/^(?:add|use|include|bring in) (?:an? |the )?([a-z][a-z -]{1,26})$/)
   const next=/^(?:go on|continue|then what|and then|what happens next|keep going|carry on)$/.test(q)
   if(add){
     prop=add[1].trim()
     stage='timer'
     return 'Let’s put the '+prop+' beside '+['the piano','the witness stand','the teacup','the ticket booth','the parcel'][index]+'. On the third knock, it starts ticking. Who set the timer?'
   }
   if(prop&&/^(?:what (?:did (?:i|we) add|is (?:my|our) prop)|which prop.*)$/.test(q))return 'We’ve got the '+prop+' on the sound desk.'
   if((prop&&/^who set (?:it|the timer)$/.test(q))||(stage==='timer'&&(next||/^(?:who|why|what about)\b/.test(q)))){
     stage='choose'
     return s.timer+' '+name+' picks up the '+prop+'. '+prompt
   }
   if(q==='follow the knocks'||(index===0&&/^(what if|is it|could it be|maybe|it.s|it is).*\bbrother\b/.test(q))){
     if(rhythm==='unclear'&&q==='follow the knocks')return 'I couldn’t count three clear knocks. Try another take, or type “Go on” to use the script.'
     stage='choose'
     return (rhythm==='held'?s.held:rhythm==='regular'?'Three even beats. '+s.hook:s.hook)+' '+prompt
   }
   const pick=s.choices.findIndex(x=>x.toLowerCase()===q)
   if(pick>=0||(stage==='choose'&&next)){
     choice=pick>=0?pick:0
     stage='result'
     return (prop?name+' sets down the '+prop+'. ':'')+s.results[choice]
   }
   if(/\b(?:funny|funnier|make me laugh)\b/.test(q)&&!/\bname\b/.test(q)){
     stage=''
     comic=!comic
     if(!comic)return name+' tries to keep a straight face. '+['The piano snorts in B flat.','The toast takes a bow and lands butter side down.','The dragon sneezes. Tea for everyone.','The clock strikes thirteen and asks for overtime.','Gravity comes back just in time for the soup.'][index]
     return (prop?'Hold the '+prop+' steady. ':'')+s.funny
   }
   if(stage&&stage!=='why'&&(/^(why|how come)\b/.test(q)||(stage==='result'&&next))){
     stage='why'
     return s.why
   }
   if(stage==='why'&&next)stage=''
   return null
 }
 return {respond,options,details:()=>({prop,choice:s.choices[choice]}),reset:()=>{stage=''},context:()=>prop?' Added prop: '+prop+'.':''}
}
