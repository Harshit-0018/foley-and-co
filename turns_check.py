"""Local browser benchmark. Measures calls to browser APIs, not acoustic latency."""
import os
from statistics import median
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as api:
    browser=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    for width in (375,1280):
        p=browser.new_page(viewport={'width':width,'height':840})
        p.set_default_timeout(6000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.add_init_script("""
          window.stats={loads:0,starts:[],stops:0,mics:[],lines:[],cancels:0}
          const load=window.fetch
          window.fetch=(url,...args)=>{
            if(String(url).includes('.mp3'))stats.loads++
            return load(url,...args)
          }
          const proto=AudioBufferSourceNode.prototype
          const start=proto.start,stop=proto.stop
          proto.start=function(...args){
            stats.starts.push(performance.now()-stats.sent)
            return start.apply(this,args)
          }
          proto.stop=function(...args){stats.stops++;return stop.apply(this,args)}
          window.SpeechRecognition=class {
            start(){stats.mics.push(this)}
            abort(){this.aborted=true;this.onend()}
          }
          window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}}
          Object.defineProperty(window,'speechSynthesis',{value:{
            cancel(){stats.cancels++},speak(line){stats.lines.push(line)}
          }})
          window.say=q=>stats.mics.at(-1).onresult({results:[[{transcript:q,isFinal:true}]]})
        """)
        p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/'))
        def press(name):
            p.get_by_role('button',name=name,exact=True).click()
        press('Call Felix')
        press('Use buttons only')
        for n in range(11):
            p.get_by_role('button',name='Replay',exact=True).evaluate(
                '(button)=>{stats.sent=performance.now();button.click()}')
            p.wait_for_function('n=>stats.starts.length>n',arg=n)
        assert p.evaluate('stats.loads===1')
        times=p.evaluate('stats.starts.slice(1)')
        loads=p.evaluate('stats.loads')
        print(width,'10 warm replays median ms',round(median(times),2),
              'MP3 fetch calls including first play',loads,flush=True)
        press('End call')
        press('Call Felix')
        press('Answer with voice')
        press('Talk')
        p.evaluate("say('Follow the knocks')")
        gap=p.evaluate("""async()=>{
          const r=stats.mics.at(-1),t=performance.now()
          stats.lines.at(-1).onend()
          while(stats.mics.at(-1).aborted && performance.now()-t<1000)
            await new Promise(resolve=>setTimeout(resolve,2))
          if(r.aborted || r!==stats.mics.at(-1))throw Error('Lost active listener')
          return performance.now()-t
        }""")
        print(width,'listener gap ms',round(gap,2),flush=True)
        phone=p.locator('.phone')
        # The first speech event should stop output without losing the transcript.
        p.evaluate("say('Knock back')")
        assert p.evaluate('''()=>{
          const line=stats.lines.at(-1),r=stats.mics.at(-1),before=stats.cancels
          r.onspeechstart()
          line.onerror({error:'canceled'})
          line.onend()
          return !r.aborted && stats.cancels===before+1
        }''')
        expect(phone).to_contain_text('Your turn')
        p.evaluate("say('Wait, switch to space')")
        expect(phone).to_contain_text('On air')
        expect(phone).to_contain_text('The Moon')
        assert p.evaluate('stats.loads===2')
        p.evaluate('''()=>{
          const r=stats.mics.at(-1)
          r.onerror({error:'no-speech'})
          r.onend()
        }''')
        expect(phone).to_contain_text('Listening')
        assert p.evaluate('''()=>{
          const r=stats.mics.at(-1),before=stats.stops
          r.onspeechstart()
          return !r.aborted && stats.stops===before+1
        }''')
        p.evaluate("say('Make it funny')")
        expect(phone).to_contain_text('customs officer')
        # Delay the network to exercise a direction received before playback.
        p.evaluate('''()=>{
          window.fetch=(url,options)=>new Promise((resolve,reject)=>{
            window.pending=options.signal
            options.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError')))
          })
          window.before=stats.starts.length
          say('Switch to comedy')
        }''')
        expect(phone).to_contain_text('Cueing')
        p.evaluate('stats.mics.at(-1).onspeechstart()')
        assert p.evaluate('pending.aborted')
        p.evaluate("say('Recap')")
        expect(phone).to_contain_text('Mayor')
        assert p.evaluate('stats.starts.length===before')
        press('End call')
        p.evaluate('stats.mics.at(-1).onspeechstart()')
        assert p.evaluate('stats.mics.at(-1).aborted')
        assert not errors, errors
        p.close()
    browser.close()
