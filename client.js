'use strict';
const $ = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
const label = $('status'), canvas = $('wave'), pen = canvas.getContext('2d');
const sid = 'local';
let ctx, socket, source, stream, scene, animation, began, timer, current;
let epoch = 0, recognition;

function decode(n) {
  n = 255 - n;
  return ((n & 128) ? -1 : 1) * ((((n & 15) * 8 + 132) << ((n >> 4) & 7)) - 132) / 32768;
}
function encode(x) {
  const v = Math.min(32635, Math.abs(Math.round(x * 32768))) + 132;
  const e = Math.floor(Math.log2(v)) - 7;
  return 255 - ((x < 0 ? 128 : 0) | (e << 4) | ((v >> (e + 3)) & 15));
}
function wav(pcm) {
  const out = new ArrayBuffer(44 + pcm.length * 2);
  const view = new DataView(out);
  const put = (pos, n) => view.setUint32(pos, n, true);
  const tag = (pos, str) => [...str].forEach((c,i) => view.setUint8(pos+i,c.charCodeAt(0)));
  tag(0,'RIFF'); put(4,out.byteLength-8); tag(8,'WAVEfmt '); put(16,16);
  view.setUint16(20,1,true); // PCM
  view.setUint16(22,1,true); // mono
  put(24,8000); put(28,16000);
  view.setUint16(32,2,true);
  view.setUint16(34,16,true);
  tag(36,'data'); put(40,pcm.length*2);
  pcm.forEach((v,i) => view.setInt16(44+i*2,Math.round(v*32767),true));
  return out;
}
function draw(samples, position=0, cue={}) {
  const w = canvas.width, h = canvas.height, mid = h/2;
  pen.clearRect(0,0,w,h);
  pen.fillStyle = '#33534b';
  for (let i=0; i<w; i+=60) pen.fillRect(i,0,1,h);
  const secs = (samples?.length || 0) / 8000;
  if (cue.duration && secs) {
    pen.fillStyle = '#374f40';
    pen.fillRect(w*cue.start/secs,0,w*cue.duration/secs,h);
  }
  for (let x=0; x<w; x+=6) {
    let peak = 0;
    if (samples) {
      for (let i=Math.floor(x*samples.length/w); i<(x+6)*samples.length/w; i+=3)
        peak = Math.max(peak, Math.abs(samples[i] || 0));
    } else peak = .17*Math.pow(Math.sin(x/81),2)*(.5+.5*Math.sin(x/13));
    const size = Math.max(2,Math.min(mid,Math.sqrt(peak)*mid));
    pen.fillStyle = x < position*w ? '#ffc077' : '#8dc3ad';
    pen.fillRect(x,mid-size,3,size*2);
  }
  const time = s => '0:'+String(Math.floor(s)).padStart(2,'0');
  $('clock').textContent = time(position*secs)+' / '+time(secs);
}
function enabled(on) {
  all('button,input').forEach(b=>b.disabled=!on);
  $('start').hidden=on;
  $('start').disabled=on;
  $('save').disabled=!on || !scene;
  $('improvise').disabled=!on || !current?.ai || !current?.cue;
  $('undo').disabled=!on || !current?.canUndo;
  $('replay').disabled=$('ending').disabled=!on || !current?.cue;
}
function stopMic() {
  clearTimeout(timer);
  stream?.getTracks().forEach(t=>t.stop());
  stream=null;
}
function cancel() {
  epoch++;
  if(recognition){
    const pending=recognition;
    recognition=null;
    pending.abort();
  }
  cancelAnimationFrame(animation);
  if (source) {source.onended=null; source.stop(); source=null;}
  stopMic();
}
function send(event, fields={}) {
  if (socket?.readyState===1)
    socket.send(JSON.stringify({event,streamSid:sid,id:epoch,...fields}));
}
function key(digit) {send('dtmf',{dtmf:{digit}});}
function forget() {
  scene=null;
  current=null;
  $('improvise').disabled=$('save').disabled=$('undo').disabled=true;
  $('aiStatus').textContent='Choose a cue to begin.';
  $('direction').value='';
  $('speechNote').textContent='On-device English only. You can also type a direction.';
  $('take').textContent='00';
  $('cue').textContent='No cue loaded';
  $('script').textContent='Choose a sound to begin a fresh take.';
  draw();
}
function display(msg) {
  current=msg;
  $('aiStatus').textContent=msg.info.fallback ?
    'AI unavailable or output rejected. Playing the previous version.' :
    msg.generated ? 'Local Qwen · AI ending · Replay keeps this take.' :
    msg.ai ? 'Scripted take · For a local AI ending, type a detail above and choose Improvise ending.' :
    'Scripted mode · Local model unavailable.';
  $('title').textContent=msg.title;
  $('take').textContent=String(msg.takes).padStart(2,'0');
  $('ending').textContent='Try ending '+(msg.ending?'A':'B')+' ↗';
  $('cue').textContent=msg.cue ? (msg.source==='mic'?'Your cue':'Studio knocks')+
    (msg.info.shape?' · '+msg.info.shape:'') : 'No cue loaded';
  all('[data-genre]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.genre===msg.genre)));
  all('[data-fx]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.fx===msg.effect)));
  $('script').textContent=msg.info.lines?.join(' ') || 'Record a cue or try the studio knocks.';
  enabled(true);
}
function receive({data}) {
  const msg=JSON.parse(data);
  if (msg.id!==epoch || msg.state==='recording') return;
  if(!msg.cue && current?.cue)forget();
  if(!msg.cue)scene=null;
  display(msg);
  label.textContent=msg.state==='playing'?'Playing':'Ready';
  const media=msg.events.filter(m=>m.event==='media');
  if (!media.length) {if(!msg.cue) draw(); return;}
  const raw=media.map(m=>atob(m.media.payload)).join('');
  const buf=ctx.createBuffer(1,raw.length,8000), pcm=buf.getChannelData(0);
  for(let i=0;i<raw.length;i++) pcm[i]=decode(raw.charCodeAt(i));
  // Some browsers detach channel data on playback. Preserve the waveform first.
  const samples=pcm.slice();
  if(msg.info.shape) scene=samples;
  $('save').disabled=!scene;
  const mark=msg.events.find(m=>m.event==='mark').mark;
  const id=epoch;
  source=ctx.createBufferSource();
  source.buffer=buf;
  source.connect(ctx.destination);
  source.onended=()=>{
    if(id!==epoch)return;
    source=null;
    cancelAnimationFrame(animation);
    draw(samples,1,msg.info);
    send('mark',{mark});
  };
  began=ctx.currentTime;
  source.start();
  function tick(){
    if(id!==epoch || !source)return;
    draw(samples,Math.min(1,(ctx.currentTime-began)/buf.duration),msg.info);
    animation=requestAnimationFrame(tick);
  }
  tick();
}
function disconnect(message) {
  cancel();
  if(socket){socket.onclose=null;socket.close();socket=null;}
  ctx?.close();ctx=null;
  forget();enabled(false);
  $('title').textContent='The Midnight Piano';
  label.textContent=message;
}
$('start').onclick=async()=>{
  $('start').disabled=true;
  try {
    ctx=new AudioContext();
    await ctx.resume();
    label.textContent='Connecting locally…';
    const ws=socket=new WebSocket('ws://'+location.host+'/rehearse?view=studio');
    ws.onopen=()=>send('start',{start:{streamSid:sid,mediaFormat:{
      encoding:'audio/x-mulaw',sampleRate:8000,channels:1}}});
    ws.onmessage=e=>{if(ws===socket)receive(e);};
    ws.onclose=e=>disconnect(e.reason || 'Disconnected · start again');
  } catch {disconnect('Audio unavailable · try another browser');}
};
$('end').onclick=()=>disconnect('Session ended');
window.addEventListener('pagehide',()=>disconnect('Session ended'));
function direct(text,digit) {
  cancel();
  if(digit==='0')forget();
  label.textContent='Preparing…';
  if(digit) key(digit);
  else send('direction',{text});
}
all('[data-key]').forEach(b=>b.onclick=()=>direct('',b.dataset.key));
all('[data-fx]').forEach(b=>b.onclick=()=>direct(b.dataset.fx));
document.querySelector('form').onsubmit=e=>{
  e.preventDefault();
  const text=$('direction').value.trim();
  if(text)direct(text);
  $('direction').value='';
};
$('improvise').onclick=()=>{
  cancel();
  $('improvise').disabled=true;
  label.textContent='Felix is writing…';
  send('improvise',{text:$('direction').value.trim()});
  $('direction').value='';
};
$('undo').onclick=()=>direct('undo');
$('save').onclick=()=>{
  if(!scene)return;
  const url=URL.createObjectURL(new Blob([wav(scene)],{type:'audio/wav'}));
  const a=document.createElement('a');
  a.download='foley-'+current.genre+'-'+current.takes+'.wav';a.href=url;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
};
$('mic').onclick=async()=>{
  cancel();
  const id=epoch;
  label.textContent='Waiting for mic…';
  try {
    const input=await navigator.mediaDevices.getUserMedia({audio:{
      noiseSuppression:false,echoCancellation:false,autoGainControl:false}});
    if(id!==epoch){input.getTracks().forEach(t=>t.stop());return;}
    stream=input;
    const recorder=new MediaRecorder(input),parts=[];
    recorder.ondataavailable=e=>parts.push(e.data);
    recorder.onstop=async()=>{
      if(id!==epoch)return;
      stopMic();
      label.textContent='Mixing…';
      try {
        const clip=await ctx.decodeAudioData(await new Blob(parts).arrayBuffer());
        if(id!==epoch)return;
        const offline=new OfflineAudioContext(1,24000,8000);
        const node=offline.createBufferSource();
        node.buffer=clip;node.connect(offline.destination);node.start();
        const pcm=(await offline.startRendering()).getChannelData(0);
        if(id!==epoch)return;
        for(let i=0;i<pcm.length;i+=160){
          const payload=btoa(String.fromCharCode(...Array.from(pcm.slice(i,i+160),encode)));
          send('media',{media:{payload}});
        }
      } catch {if(id===epoch){direct('','*');label.textContent='Could not read clip';}}
    };
    recorder.start();
    key('1');forget();
    $('replay').disabled=$('ending').disabled=true;
    label.textContent='Recording · knock now';
    timer=setTimeout(()=>{if(recorder.state==='recording')recorder.stop();},3000);
  } catch {if(id===epoch){cancel();label.textContent='Mic unavailable · use studio knocks';}}
};
// Never fall back to cloud recognition, and never install a language pack.
$('talk').onclick=async()=>{
  const Speech=window.SpeechRecognition;
  const note=$('speechNote');
  const fallback='On-device English unavailable. Type your direction instead.';
  if(!Speech || !Speech.available || !('processLocally' in Speech.prototype)){
    note.textContent=fallback;
    return;
  }
  cancel();
  const id=epoch;
  try {
    const state=await Speech.available({langs:['en-US'],processLocally:true});
    if(id!==epoch)return;
    if(state!=='available'){note.textContent=fallback;return;}
    const r=new Speech();
    r.lang='en-US';
    r.processLocally=true;
    if(r.processLocally!==true){note.textContent=fallback;return;}
    recognition=r;
    r.onresult=e=>{
      if(epoch!==id)return;
      const text=e.results[0][0].transcript.trim().slice(0,160);
      note.textContent='Heard “'+text+'”';
      direct(text);
    };
    r.onerror=()=>{if(id===epoch)note.textContent='No direction heard. Try typing.';};
    r.onend=()=>{
      if(id===epoch){
        recognition=null;
        label.textContent='Ready';
      }
    };
    label.textContent='Listening locally…';
    r.start();
  } catch {if(id===epoch){recognition=null;note.textContent=fallback;label.textContent='Ready';}}
};
enabled(false);
draw();
