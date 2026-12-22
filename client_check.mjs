// Exercise the page script without a browser or sound device.
import fs from 'node:fs'
import vm from 'node:vm'
import assert from 'node:assert/strict'
const elements = {}
const get = id => elements[id] ??= {}
let stopped = 0
const sandbox = {
  document:{getElementById:get,querySelectorAll:()=>[]},
  atob,btoa,console,
  AudioContext:class {
    async resume(){}
    createBuffer(n,length){return {getChannelData:()=>new Float32Array(length)}}
    createBufferSource(){return {connect(){},start(){},stop(){stopped++}}}
  },
  location:{host:'127.0.0.1:8765'},
  WebSocket:class {send(){}}
}
vm.createContext(sandbox)
vm.runInContext(fs.readFileSync('studio.html','utf8').split('<script>')[1].split('</script>')[0],sandbox)
await get('start').onclick()
for(let i=-100;i<=100;i++){
  const x=i/100
  assert.ok(Math.abs(sandbox.decode(sandbox.encode(x))-x)<.022)
}
const receive = data => sandbox.receive({data:JSON.stringify(data)})
receive([{event:'media',media:{payload:'////'}},{event:'mark',mark:{name:'1'}}])
receive([{event:'clear'}])
assert.equal(stopped,1)
receive({state:'ready',genre:'comedy',cue:false})
assert.equal(get('status').value,'READY / comedy')
console.log('Client codec, simulated playback interruption and display passed')
