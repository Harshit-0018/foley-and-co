'use strict';
const $ = id => document.getElementById(id);
const all = selector => [...document.querySelectorAll(selector)];
const label = $('status'), canvas = $('wave'), pen = canvas.getContext('2d');
const sid = 'local';
let ctx, socket, source, stream, scene, animation, began, timer, current;
let epoch = 0, recognition, listening, loopTimer, rounds=0;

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
let preview=false;
function enabled(on) {
  all('button,input').forEach(b=>b.disabled=!on);
  $('lobby').hidden=on;
  $('workspace').hidden=!on;
  $('demo').disabled=on;
  $('example').hidden=!on || !current?.ai || !current?.cue;
  $('remix').hidden=!current?.cue;
  $('remix').disabled=!on || !current?.cue;
  $('start').disabled=on;
  $('save').disabled=!on || !scene;
  $('voice').disabled=$('loop').disabled=!on || !current?.speech || !current?.ai;
  $('ask').disabled=!on || !current?.ai;
  $('bed').disabled=$('accent').disabled=!on || !current?.cue;
  $('clearBed').disabled=!on || !current?.layers?.includes('bed');
  $('clearAccent').disabled=!on || !current?.layers?.includes('accent');
  $('story').disabled=$('improvise').disabled=!on || !current?.ai || !current?.cue;
  $('undo').disabled=!on || !current?.canUndo;
  $('replay').disabled=$('ending').disabled=!on || !current?.cue;
}
function stopMic() {
  clearTimeout(timer);
  stream?.getTracks().forEach(t=>t.stop());
  stream=null;
}
function endLoop(){
  clearTimeout(loopTimer);
  rounds=0;
  $('loop').setAttribute('aria-pressed','false');
  $('loop').textContent='Hands-free';
}
function cancel() {
  caption();
  endLoop();
  listening=null;
  $('voice').textContent='Talk to Felix';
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
  $('heard').textContent='';
  $('mood').textContent='Curious';
  $('tracks').textContent='Start with the lead sound. Each extra layer records three seconds.';
  for(const name of ['bed','accent','clearBed','clearAccent','story'])$(name).disabled=true;
  $('take').textContent='00';
  $('example').hidden=true;
  $('remix').hidden=true;
  $('cue').textContent='No cue loaded';
  $('script').textContent='Choose a sound to begin a fresh take.';
  draw();
}
function display(msg) {
  current=msg;
  $('mood').textContent=msg.persona+' · '+(msg.neural?'Piper':'Flite');
  const tracks=['Lead',...msg.layers.map(x=>x==='bed'?'Ambience':'Accent')];
  const quality=msg.info.count ? ' · '+msg.info.count+' sound groups' : '';
  $('tracks').textContent=msg.cue?tracks.join(' + ')+quality:
    'Start with the lead sound. Each extra layer records three seconds.';
  $('heard').textContent=msg.info.chat && msg.info.heard ? 'You · '+msg.info.heard : '';
  $('voiceHint').textContent=msg.speech && msg.ai ?
    'Mic stays local. Hands-free listens again after each reply for up to five turns. Stop ends it.' :
    'Voice chat needs both local models. Use Direct for studio controls.';
  $('aiStatus').textContent=msg.info.fallback ?
    'AI unavailable or output rejected. Playing the previous version.' :
    msg.adapted ? 'Studio adaptation · Full scene · Scripted for your cue and prop.' :
    msg.fullStory ? 'Local Qwen · Full scene · Replay keeps this take.' :
    msg.generated ? (msg.genre==='mystery'?'Local Qwen · AI action with a scripted closing line.':'Local Qwen · AI ending · Replay keeps this take.') :
    msg.ai ? 'Scripted take · For a local AI ending, type a detail above and choose Improvise ending.' :
    'Scripted mode · Local model unavailable.';
  if(msg.info.chat){
    $('aiStatus').textContent=msg.info.conversational ? 'Local Qwen · Felix in conversation' : 'Felix · Studio reply';
  }
  $('title').textContent=msg.title;
  $('take').textContent=String(msg.takes).padStart(2,'0');
  $('ending').textContent='Try ending '+(msg.ending?'A':'B')+' →';
  $('cue').textContent=msg.cue ? (msg.source==='mic'?'Your cue':'Studio knocks')+
    (msg.info.shape?' · '+msg.info.shape:'') : 'No cue loaded';
  all('[data-genre]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.genre===msg.genre)));
  all('[data-fx]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.fx===msg.effect)));
  const lines=msg.info.lines || [];
  $('script').textContent=lines.join(' ') || 'Record a cue or try the studio knocks.';
  if(msg.info.shape && $('script').replaceChildren){
    const nodes=lines.map(line=>{
      const node=document.createElement('span');
      node.textContent=line;
      return node;
    });
    $('script').replaceChildren(nodes[0],' ',nodes[1],' ',nodes[2]);
  }
  $('example').textContent=msg.info.chat && msg.info.heard!=='What does my sound mean?'?'Ask about the cue':'Ask about rain';
  $('hint').textContent=msg.info.chat && msg.cue?'Replay to return to the scene.':!msg.cue ? 'Record a sound or borrow the studio knocks.' :
    msg.genre==='comedy' ? 'Same cue, new role. Undo to go back or save your mix.' :
    'Keep the cue. Change the story.';
  $('remix').textContent=msg.genre==='comedy'?'Try mystery + reverse →':'Try comedy + echo →';
  caption();
  enabled(true);
}
function caption(info={},seconds=0){
  const part=!info.shape ? -1 : seconds<info.start ? 0 :
    seconds<info.start+info.duration ? 1 : seconds<info.reveal ? 2 : 3;
  const text=['Opening','Sound cue','Reaction','Reveal'][part] || '';
  if($('beat').textContent===text)return;
  $('beat').textContent=text;
  const nodes=$('script').children;
  if(nodes)for(let i=0;i<nodes.length;i++)
    nodes[i].classList.toggle('active',i===[0,-1,1,2][part]);
}
function receive({data}) {
  const msg=JSON.parse(data);
  if (msg.id!==epoch || msg.state==='recording') return;
  if(!msg.cue && current?.cue)forget();
  if(!msg.cue)scene=null;
  if(preview){
    preview=false;
    direct('','2');
    return;
  }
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
    caption();
    label.textContent='Ready';
    cancelAnimationFrame(animation);
    draw(samples,1,msg.info);
    send('mark',{mark});
    if(msg.info.chat && rounds){
      if(msg.info.heard && --rounds>0){
        loopTimer=setTimeout(()=>{if(epoch===id)listen(rounds);},350);
      }else endLoop();
    }
  };
  began=ctx.currentTime;
  source.start();
  function tick(){
    if(id!==epoch || !source)return;
    caption(msg.info,ctx.currentTime-began);
    draw(samples,Math.min(1,(ctx.currentTime-began)/buf.duration),msg.info);
    animation=requestAnimationFrame(tick);
  }
  tick();
}
function disconnect(message) {
  preview=false;
  caption();
  $('notice').textContent=message==='Session ended'?'':message;
  cancel();
  if(socket){socket.onclose=null;socket.close();socket=null;}
  ctx?.close();ctx=null;
  forget();enabled(false);
  $('title').textContent='The Midnight Piano';
  label.textContent=message;
}
$('start').onclick=async()=>{
  $('demo').disabled=$('start').disabled=true;
  $('notice').textContent='';
  $('lobby').hidden=true;
  $('workspace').hidden=false;
  $('hint').textContent=preview?'Preparing your first scene…':'Starting the studio…';
  $('example').hidden=true;
  $('remix').hidden=true;
  $('end').disabled=false;
  window.scrollTo?.(0,0);
  try {
    const device=ctx=new AudioContext();
    await device.resume();
    if(ctx!==device)return;
    label.textContent='Connecting locally…';
    const ws=socket=new WebSocket('ws://'+location.host+'/rehearse?view=studio');
    ws.onopen=()=>send('start',{start:{streamSid:sid,mediaFormat:{
      encoding:'audio/x-mulaw',sampleRate:8000,channels:1}}});
    ws.onmessage=e=>{if(ws===socket)receive(e);};
    ws.onclose=e=>disconnect(e.reason || 'Disconnected · start again');
  } catch {disconnect('Audio unavailable · try another browser');}
};
$('example').onclick=()=>ask(current?.info.chat && current.info.heard!=='What does my sound mean?'?'What does my sound mean?':'How can I make the sound of rain?');
$('demo').onclick=()=>{preview=true;return $('start').onclick();};
$('remix').onclick=()=>direct(current?.genre==='comedy'?'mystery reverse':'comedy echo');
$('end').onclick=()=>disconnect('Session ended');
window.addEventListener('pagehide',()=>disconnect('Session ended'));
function ask(text){
  if(!text){$('direction').focus();return;}
  cancel();
  label.textContent='Felix is thinking…';
  send('chat',{text});
  $('direction').value='';
}
$('ask').onclick=()=>ask($('direction').value.trim());

async function listen(count){
  cancel();
  const id=epoch;
  rounds=count;
  if(count){
    $('loop').setAttribute('aria-pressed','true');
    $('loop').textContent='End hands-free';
  }
  label.textContent='Opening mic…';
  try{
    const input=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true}});
    if(epoch!==id){input.getTracks().forEach(t=>t.stop());return;}
    stream=input;
    const recorder=new MediaRecorder(input), parts=[];
    const level=ctx.createAnalyser(), mic=ctx.createMediaStreamSource(input);
    mic.connect(level);
    level.fftSize=2048;
    const signal=new Float32Array(level.fftSize);
    let lastVoice=0;
    const opened=performance.now();
    function finish(){
      if(recorder.state==='recording')recorder.stop();
    }
    listening=finish;
    $('voice').textContent='Finish speaking';
    recorder.ondataavailable=e=>parts.push(e.data);
    recorder.onstop=async()=>{
      mic.disconnect();
      if(id!==epoch)return;
      stopMic();listening=null;
      $('voice').textContent='Talk to Felix';
      label.textContent='Felix is thinking…';
      try{
        const clip=await ctx.decodeAudioData(await new Blob(parts).arrayBuffer());
        if(id!==epoch)return;
        const frames=Math.min(192000,Math.ceil(clip.duration*16000));
        const offline=new OfflineAudioContext(1,frames,16000), node=offline.createBufferSource();
        node.buffer=clip;node.connect(offline.destination);node.start();
        const pcm=(await offline.startRendering()).getChannelData(0);
        if(id!==epoch)return;
        const bytes=new Uint8Array(pcm.length*2), view=new DataView(bytes.buffer);
        pcm.forEach((x,i)=>view.setInt16(2*i,Math.max(-32768,Math.min(32767,x*32768)),true));
        let raw='';
        for(let i=0;i<bytes.length;i+=4096)raw+=String.fromCharCode(...bytes.subarray(i,i+4096));
        send('speech',{payload:btoa(raw)});
      }catch{if(id===epoch){cancel();label.textContent='Could not read speech. Try typing.';}}
    };
    recorder.start();
    label.textContent='Listening…';
    function watch(){
      if(epoch!==id || recorder.state!=='recording')return;
      level.getFloatTimeDomainData(signal);
      const now=performance.now();
      if(Math.sqrt(signal.reduce((sum,x)=>sum+x*x,0)/signal.length)>.012)lastVoice=now;
      if(now-opened>=11500 || (lastVoice ? now-lastVoice>850 : now-opened>5000))finish();
      else timer=setTimeout(watch,70);
    }
    watch();
  }catch{if(epoch===id){cancel();label.textContent='Mic unavailable · ask by typing';}}
}
$('voice').onclick=()=>listening ? listening() : listen(0);
$('loop').onclick=()=>rounds ? direct('','*') : listen(5);
document.addEventListener?.('visibilitychange',()=>{
  if(document.hidden && (rounds || stream || recognition))direct('','*');
});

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
  if(text && current?.ai && /^(who|why|when|which|where|what|how|can you tell|tell me)\b/i.test(text))ask(text);
  else if(text)direct(text);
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
$('story').onclick=()=>{
  cancel();
  $('story').disabled=true;
  label.textContent='Writing a new scene…';
  send('story',{text:$('direction').value.trim()});
  $('direction').value='';
};
$('mic').onclick=()=>record('lead');
$('bed').onclick=()=>record('bed');
$('accent').onclick=()=>record('accent');
function removeLayer(target){
  cancel();
  send('layer',{target,remove:true});
}
$('clearBed').onclick=()=>removeLayer('bed');
$('clearAccent').onclick=()=>removeLayer('accent');
async function record(target){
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
    if(target==='lead'){key('1');forget();}
    else send('layer',{target});
    $('replay').disabled=$('ending').disabled=true;
    label.textContent='Recording · '+target+' · 3s';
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
