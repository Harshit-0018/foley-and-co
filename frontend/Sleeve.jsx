import {memo} from 'react'
const ink='#111d28',cream='#ffe6ad',red='#ef552e',gold='#ffb641'
const repeat=(n,fn)=>Array.from({length:n},(_,i)=><g key={i}>{fn(i)}</g>)
function Sky({night}){
 return <>
 {night ? repeat(44,i=><path transform={'translate('+(22+i*93%352)+' '+(40+i*i*17%209)+') scale('+(i%5===0?1:.34)+')'} fill={cream} d="M0 -9L2 -2 7 0 2 2 0 9 -2 2 -7 0 -2 -2Z"/>)
 : repeat(22,i=><path transform={'rotate('+i*360/22+' 200 200)'} fill={gold} opacity=".48" d="M200 200L170 -150H230Z"/>)}
 <circle cx="200" cy="172" r="102" fill={cream}/>
 </>
}
function Piano(){
 return <>
 {repeat(19,i=>{
 const x=i*24-8,y=147+(i*53%89)+Math.sin(i*.36)*44
 return <g fill={i%2?'#295364':ink}><path d={'M'+x+' 335V'+y+'h11v-8h8v8h17V335'}/>
 {repeat(7,j=><rect x={x+4+j%2*12} y={y+9+j*12} width="5" height="7" fill={j%3?gold:cream}/>)}</g>})}
 <path fill={ink} d="M0 237Q74 220 137 251C160 240 142 196 187 181L173 156 171 125 190 139 213 135 230 116 228 163 213 184C207 229 257 215 234 269Q290 268 400 221V400H0Z"/>
 <path d="M192 158l-12 -4q3 10 12 4m17 -2l11 -6q-2 10 -11 6" fill={gold}/>
 <path d="M185 182Q201 190 217 180" stroke={red} strokeWidth="6"/><circle fill={gold} cx="203" cy="191" r="5"/>
 <path d="M166 245C93 279 93 173 66 185S77 234 80 214" stroke={ink} strokeWidth="12" strokeLinecap="round" fill="none"/>
 <g transform="rotate(-9 200 300)">
 {repeat(22,i=><rect x={i*22-40} y={247+24*Math.sin(i*.27-1)} width="20" height="110" fill={cream}/>)}
 {repeat(22,i=>![2,6].includes(i%7)&&<rect x={i*22-25} y={244+24*Math.sin(i*.27-1)} width="12" height="38" fill={ink}/>)}</g>
 </>
}
function Hen(){
 return <g fill={ink}><ellipse cx="193" cy="237" rx="115" ry="79"/>
 <path d="M130 199Q49 196 45 116Q77 118 99 148L85 106Q154 129 130 199"/>
 <path fill={red} d="M207 132C146 71 206 73 211 95C212 40 253 65 244 88C303 47 281 115 260 132"/>
 <path d="M183 250L195 135Q226 77 277 128L303 282"/>
 <path d="M273 132L325 154 271 164" fill={gold}/><circle cx="246" cy="139" r="14" fill={cream}/><circle cx="251" cy="138" r="6"/>
 <path d="M253 167q53 52 7 53q-23 -5 -7 -53" fill={red}/>
 {repeat(3,i=><ellipse transform={'rotate('+(i-1)*19+' 200 300)'} cx={135+i*60} cy="267" rx="28" ry="40" fill={cream}/>)}</g>
}
function Knight(){
 return <g fill={ink}>
 <path d="M124 196L210 118 239 134 178 219ZM194 132Q187 85 219 86L259 117 229 163Z"/>
 <path stroke={red} strokeWidth="12" fill="none" d="M215 95C202 40 123 131 111 74"/>
 <path fill={gold} d="M216 112L261 125 226 123Z"/>
 <path d="M264 203L287 63 277 208M245 166L306 174 305 181 245 173Z"/>
 <ellipse cx="306" cy="236" rx="44" ry="36" fill="none" stroke={ink} strokeWidth="15"/>
 <path d="M72 193H311Q293 317 186 302Q87 305 72 193"/>
 <path stroke={gold} strokeWidth="9" d="M78 210H304M87 229H297"/>
 <ellipse cx="195" cy="302" rx="142" ry="9"/></g>
}
function Train(){
 return <g fill={ink}>
 <path d="M0 209L43 143 65 185 111 100 138 157 152 136 204 229 340 124 400 188V330H0Z" fill="#b54225"/>
 {repeat(6,i=><circle cx={249-i*36} cy={146-i*14} r={12+i*4} />)}
 <path d="M0 190H111V154H198V201H235L225 161H275L265 200Q300 204 300 250L331 279H0Z"/>
 <path fill={gold} d="M126 166H179V202H126Z"/>
 {repeat(5,i=><circle cx={48+i*52} cy="265" r="22" stroke={gold} strokeWidth="5"/>)}
 <circle cx="287" cy="227" r="12" fill={cream}/>
 <path stroke={ink} strokeWidth="11" d="M0 293H400"/></g>
}
function Mail(){
 return <g transform="rotate(-25 200 185)" fill={ink}>
 <path d="M0 152H136V210H0Z" fill={red}/>
 <path d="M89 96H305V259H89Z" stroke={cream} strokeWidth="5"/>
 <path d="M90 251L196 159 304 251M90 100L196 195 304 100" stroke={cream} strokeWidth="6"/>
 <circle cx="196" cy="184" r="22" fill={red}/>
 <path d="M185 169Q188 195 212 186Q188 211 185 169" fill={cream}/></g>
}
export default memo(function Sleeve({i}){
 const Art=[Piano,Hen,Knight,Train,Mail][i]
 return <svg viewBox="0 0 400 400" aria-hidden="true">
 <rect width="400" height="400" fill={['#16435a','#ec5835','#28775e','#f67635','#5a467c'][i]}/>
 <Sky night={i===0||i===4}/><Art/>
 <rect y="310" width="400" height="90" fill={ink}/>
 <g textAnchor="middle" fill={cream}>
 <text x="200" y="31" fontFamily="monospace" letterSpacing="3" fontSize="11">FOLEY &amp; CO. • RADIO PLAYS</text>
 <text x="200" y="351" fontFamily="Fraunces" fontWeight="700" fontSize="29">{scenes[i].title}</text>
 <text x="200" y="375" fontSize="11" letterSpacing="4">VOL. 0{i+1}  ✦  MONO</text>
 </g><rect x="9" y="9" width="382" height="382" fill="none" stroke={cream} strokeWidth="2"/>
 </svg>
})
