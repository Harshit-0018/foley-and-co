// Self-contained liner notes. Only escaped, displayed text and a local WAV enter the file.
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
export function cover({title,who},signal){
 const bars=Array.from({length:70},(_,i)=>{
   let peak=0
   for(let j=Math.floor(i*signal.length/70);j<(i+1)*signal.length/70;j++)peak=Math.max(peak,Math.abs(signal[j]))
   const h=6+Math.round(peak*182)
   return '<rect x="'+(56+i*10)+'" y="'+(402-h/2)+'" width="5" height="'+h+'" rx="2"/>'
 }).join('')
 return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 810 810" width="810" height="810">
 <rect width="810" height="810" fill="#103a34"/><circle cx="640" cy="400" r="96" fill="#c65334"/>
 <g fill="#fff3d4" font-family="Georgia,serif"><text x="55" y="92" font-size="32">Foley &amp; Co.</text>
 <text x="55" y="220" font-size="${Math.min(66,1050/title.length)}">${esc(title)}</text>
 <g fill="#ffc56b">${bars}</g>
 <text x="55" y="610" font-family="monospace" font-size="22" letter-spacing="4">SOUND DESIGN</text>
 <text x="55" y="680" font-size="${Math.min(48,950/who.length)}">${esc(who)}</text>
 <path stroke="#ffc56b" d="M55 734H750"/></g></svg>`
}
export function editionFile(master,scene,art){
 const reader=new FileReader()
 reader.onload=()=>{
   const book=scene.broadcast?.pages||[scene]
   const code=scene.seat?'Resume with seat '+scene.seat+' '+scene.end:''
   const html=`<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; style-src 'unsafe-inline'"><title>${esc(master.title)}</title><style>body{margin:2rem auto;padding:0 1rem;max-width:36rem;background:#fff3d4;color:#103a34;font:20px/1.5 Georgia}svg,audio{width:100%;height:auto}audio{height:56px}</style>${art}<audio controls src="${reader.result}"></audio><p>Directed by Felix · Sound by ${esc(master.who)}</p>${book.map(p=>'<p>'+esc([p.opening,p.bridge,p.payoff].join(' '))+'</p>').join('')}<b>${esc(code)}</b>`
   const a=document.createElement('a')
   a.href=URL.createObjectURL(new Blob([html],{type:'text/html'}))
   a.download=master.filename.replace(/\.wav$/,'.html')
   a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),30000)
 }
 reader.readAsDataURL(master.blob)
}
