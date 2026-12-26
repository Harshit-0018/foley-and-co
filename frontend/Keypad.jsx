import {useState} from 'react'

const keys=[
 ['1','Record','Make three taps after the beep. You have three seconds.'],
 ['2','Studio','Listen for three studio knocks. Now press 5.'],
 ['3','Replay','Play the current scene again.'],
 ['4','Mystery','Hear the signal inside a locked piano.'],
 ['5','Comedy','The same sound becomes a gavel. Next, try 8.'],
 ['6','Fantasy','Listen for a dragon at tea.'],
 ['7','Western','Follow the sound to the station.'],
 ['8','Space','Listen for the launch code. Press 9 for the other ending.'],
 ['9','Ending','The alternate ending uses the same signal.'],
 ['*','Cut','Playback stopped. Press 3 to replay.'],
 ['0','Erase','Sounds and story cleared. Voice listening is off.'],
 ['#','Voice','Use headphones. Your browser may process speech online.']
]
export default function Keypad({session,voice,muted,canRecord,canTalk}){
 const [tip,setTip]=useState('No call placed. Try 2, then 5, then 8. Each scene uses the same sound.')
 return <details className="handset">
   <summary>Rehearse the phone keypad</summary>
   <p aria-live="polite">{tip}</p>
   <div>{keys.map(([key,label,hint])=><button key={key} type="button"
     aria-label={'Key '+key+' '+label} disabled={key==='1'&&(!canRecord||muted)||key==='#'&&(!canTalk||muted)}
     aria-pressed={key==='#'?voice:undefined}
     onClick={()=>{
       setTip(key==='#'&&voice?'Voice off. Use the keys or type a direction.':hint)
       session.current.keypad(key)
     }}><b>{key}</b>{label}</button>)}</div>
   <small>Browser simulation · 8 kHz μ-law<br/>1 records. # toggles browser listening. Speech may be processed online.</small>
 </details>
}
