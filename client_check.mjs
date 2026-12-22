// Node 24, local server running. Real page script and socket, simulated DOM and sound hardware.
import vm from 'node:vm';
import assert from 'node:assert/strict';
import {setTimeout as wait} from 'node:timers/promises';
const origin='http://127.0.0.1:8765';
const html=await (await fetch(origin)).text();
const script=await (await fetch(origin+'/client.js')).text();
const elements={};
const get=id=>elements[id]??={value:'',dataset:{},setAttribute(k,v){this[k]=v;}};
for(const [tag] of html.matchAll(/<(?:button|input|canvas|output|form|div|span|h1)\b[^>]*>/g)){
  const id=tag.match(/ id="([^"]+)"/)?.[1] || tag;
  const el=get(id);
  for(const [,key,value] of tag.matchAll(/data-(\w+)="([^"]+)"/g))el.dataset[key]=value;
}
const list=Object.values(elements);
const find=(key,value)=>list.find(b=>b.dataset[key]===value);
get('wave').getContext=()=>({clearRect(){},fillRect(){}});
let latest,stopped=0,stoppedTracks=0,micAccess=0,file,download,finish;
const samples=new Float32Array(24000);
for(const i of [3000,6000])samples.fill(.4,i,i+440);
class Node {
  connect(){}
  start(){latest=this;}
  stop(){stopped++;}
}
class Audio {
  currentTime=0;
  async resume(){}
  close(){}
  createBuffer(n,length){return {duration:length/8000,getChannelData:()=>new Float32Array(length)};}
  createBufferSource(){return new Node();}
  async decodeAudioData(){return {};}
  async startRendering(){return {getChannelData:()=>samples};}
}
class Mic {
  start(){this.state='recording';finish=()=>this.stop();}
  stop(){this.state='inactive';this.ondataavailable({data:new Blob()});return this.onstop();}
}
const device={async getUserMedia(){
  micAccess++;
  return {getTracks:()=>[{stop(){stoppedTracks++;}}]};
}};
const sandbox={
  document:{getElementById:get,querySelectorAll:s=>s==='button,input'?list:
    list.filter(b=>Object.hasOwn(b.dataset,s.slice(6,-1))),querySelector:()=>get('form'),
    createElement:()=>({click(){download=this.download;}})},
  window:{addEventListener(){}},location:{host:'127.0.0.1:8765'},
  WebSocket:class extends WebSocket{constructor(url){super(url,{headers:{Origin:origin}});}},
  AudioContext:Audio,OfflineAudioContext:Audio,MediaRecorder:Mic,navigator:{mediaDevices:device},
  URL:{createObjectURL(b){file=b;return 'blob:local';},revokeObjectURL(){}},
  atob,btoa,Blob,console,setTimeout,clearTimeout,requestAnimationFrame(){},cancelAnimationFrame(){}
};
vm.createContext(sandbox);
vm.runInContext(script,sandbox);
const state=()=>vm.runInContext('current',sandbox);
async function until(predicate){
  for(let i=0;i<500;i++){if(predicate())return;await wait(20);}
  throw Error('Timeout '+JSON.stringify(state())+' '+get('status').textContent);
}
function type(s){get('direction').value=s;get('form').onsubmit({preventDefault(){}});}
for(let i=-100;i<=100;i++){
  const x=i/100;
  assert.ok(Math.abs(sandbox.decode(sandbox.encode(x))-x)<.022);
}
await get('start').onclick();
await until(()=>state()?.state==='playing');
get('stock').onclick();
await until(()=>state()?.source==='studio');
assert.ok(stopped>=1);
type("don't erase it");
await until(()=>state()?.info.lines[0].includes('Try a genre') || state()?.info.lines[0].includes('Try comedy'));
assert.equal(state().cue,true);
assert.equal(get('save').disabled,false);
type('take me to another planet with echo');
await until(()=>state()?.genre==='space' && state()?.effect==='echo');
assert.equal(get('undo').disabled,false);
get('undo').onclick();
await until(()=>state()?.genre==='mystery' && state()?.effect==='natural');
assert.equal(get('undo').disabled,true);
assert.equal(micAccess,0);
type('make it funny');
await until(()=>state()?.genre==='comedy');
find('fx','echo').onclick();
find('fx','reverse').onclick();
await until(()=>state()?.effect==='reverse');
get('ending').onclick();
await until(()=>state()?.ending===1);
latest.onended();
await until(()=>state()?.state==='ready');
get('save').onclick();
assert.match(download,/foley-comedy/);
const data=Buffer.from(await file.arrayBuffer());
assert.equal(data.toString('ascii',0,4),'RIFF');
assert.equal(data.readUInt32LE(24),8000);
assert.equal(data.readUInt32LE(40),data.length-44);
assert.equal(data.readUInt16LE(34),16);
assert.ok(data.length>32000);
await get('mic').onclick();
await finish();
await until(()=>state()?.source==='mic');
assert.equal(state().info.count,2);
assert.equal(stoppedTracks,1);
await get('mic').onclick();
get('erase').onclick();
await finish();
await until(()=>!state()?.cue && state()?.takes===0);
assert.equal(stoppedTracks,2);
assert.equal(get('save').disabled,true);
device.getUserMedia=async()=>{throw Error('Denied');};
await get('mic').onclick();
assert.match(get('status').textContent,/unavailable/);
get('stock').onclick();
await until(()=>state()?.cue);
get('end').onclick();
assert.equal(state(),null);
assert.equal(get('save').disabled,true);
await get('start').onclick();
await until(()=>state()?.state==='playing');
assert.equal(state().cue,false);
get('end').onclick();
console.log('Client + socket passed: playback, commands, race, WAV, mic, denial, erase, reconnect');
await get('start').onclick();
await until(()=>state()?.state==='playing');
await get('talk').onclick();
assert.match(get('speechNote').textContent,/unavailable/);
let starts=0, recognizer;
class Speech {
  static async available(o){assert.equal(o.processLocally,true);return 'downloadable';}
  set processLocally(x){this.mode=x;}
  get processLocally(){return this.mode;}
  start(){assert.equal(this.processLocally,true);starts++;recognizer=this;}
  abort(){}
}
sandbox.window.SpeechRecognition=Speech;
await get('talk').onclick();
assert.equal(starts,0);
Speech.available=async()=> 'available';
await get('talk').onclick();
assert.equal(starts,1);
recognizer.onresult({results:[[{transcript:'make it western'}]]});
await until(()=>state()?.genre==='western');
get('end').onclick();
console.log('Simulated local speech selection, unavailable fallback and direction passed');
