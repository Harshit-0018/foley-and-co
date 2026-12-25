"""Local simulator integration. Synthetic microphone, mock recognition and real Web Audio."""
import os
import tempfile
import wave
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from foley import knocks

with sync_playwright() as api, tempfile.TemporaryDirectory() as folder:
    sample=Path(folder)/'call.wav'
    with wave.open(str(sample),'wb') as w:
        w.setparams((1,2,8000,0,'NONE','NONE'))
        raw=knocks()
        w.writeframes(bytes(6400)+raw[:9600]+bytes(5800)+raw[9600:]+bytes(32000))
    browser=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=[
        '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
        '--use-file-for-fake-audio-capture='+str(sample)])
    for width in (375,1280):
        p=browser.new_page(viewport={'width':width,'height':840})
        p.set_default_timeout(7000)
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.add_init_script("""
          window.offsets=[];window.mics=[];window.lines=[];window.inputs=[];window.rates=[]
          const get=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices)
          navigator.mediaDevices.getUserMedia=async opts=>{
            const stream=await get(opts)
            inputs.push(stream)
            return stream
          }
          const start=AudioBufferSourceNode.prototype.start
          AudioBufferSourceNode.prototype.start=function(...args){
            offsets.push(args[1]||0);rates.push(this.buffer.sampleRate)
            return start.apply(this,args)
          }
          window.SpeechRecognition=class {
            start(){mics.push(this)}
            abort(){this.aborted=true;this.onend()}
          }
          window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}}
          Object.defineProperty(window,'speechSynthesis',{value:{
            cancel(){},speak(line){lines.push(line)}
          }})
        """)
        p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/'))
        def press(name):
            p.get_by_role('button',name=name,exact=True).click()
        def say(words):
            p.evaluate('q=>mics.at(-1).onresult({results:[[{transcript:q}]]})',words)
        phone=p.locator('.phone')
        press('Call Felix')
        expect(phone).to_contain_text('Incoming call')
        press('Decline')
        press('Call Felix')
        press('Quick show · No mic')
        expect(phone).to_contain_text('On air · 1 of 2')
        expect(phone).to_contain_text('On air · 2 of 2',timeout=25000)
        expect(phone).to_contain_text('Sound by the studio',timeout=25000)
        assert p.evaluate('!inputs.length && !mics.length')
        press('End call')
        press('Call Felix')
        press('Use buttons only')
        press('Studio knocks')
        expect(phone).to_contain_text('On air')
        assert p.evaluate('!inputs.length && !mics.length && rates[0]===8000')
        desk=phone.get_by_role('combobox')
        desk.select_option('rain')
        expect(phone).to_contain_text('Rain on the studio roof')
        assert p.evaluate('offsets.at(-1)>4')
        desk.select_option('silence')
        expect(phone).to_contain_text('Hold your breath')
        desk.select_option('dry')
        expect(phone).to_contain_text('Studio knocks ·')
        assert p.evaluate('!inputs.length && !mics.length')
        press('Record knocks')
        expect(phone).to_contain_text('Recording')
        press('End call')
        assert p.evaluate('inputs.every(s=>!s.active)')
        press('Call Felix')
        press('Answer with voice')
        p.evaluate('lines.at(-1).onend()')
        p.wait_for_function('lines.length===2')
        expect(phone).to_contain_text('Delayed third tap')
        assert p.evaluate('inputs.every(s=>!s.active)')
        p.evaluate('lines.at(-1).onend()')
        expect(phone).to_contain_text('On air')
        expect(phone).to_contain_text('After dark')
        say('Wait, make it a courtroom')
        expect(phone).to_contain_text('Now it’s a gavel')
        p.evaluate('lines.at(-1).onend()')
        expect(phone).to_contain_text('Your knocks · The Great Egg')
        say('How did I do?')
        expect(phone.locator('.callScript')).to_contain_text('those hens')
        press('Make it a launch code')
        expect(phone).to_contain_text('Now it’s a launch code')
        p.evaluate('lines.at(-1).onend()')
        expect(phone).to_contain_text('Your knocks · The Moon')
        say('Switch to space')
        expect(phone).to_contain_text('Your knocks · The Moon')
        say('Follow the knocks')
        expect(phone).to_contain_text('parcel floats')
        say('Open the parcel')
        expect(phone).to_contain_text('pocket ocean')
        say('Call me Robin')
        press('Quick show with my take')
        expect(phone).to_contain_text('On air · 1 of 2')
        press('Cut')
        expect(phone).to_contain_text('Give me a new direction')
        press('Talk')
        say('Call them June')
        say('Add a brass bell')
        say('What if time stops?')
        expect(phone).to_contain_text('Catch the sound')
        say('First choice')
        expect(phone).to_contain_text('warms your palm')
        say('Why?')
        expect(phone).to_contain_text('clock runs on applause')
        say('Switch to comedy')
        expect(phone).to_contain_text('Your knocks · The Great Egg')
        press('Recap')
        expect(phone).to_contain_text('Robin')
        expect(phone).not_to_contain_text('June')
        say('Switch to space')
        expect(phone).to_contain_text('Your knocks · The Moon')
        say('Recap')
        for detail in ('June','brass bell','catch the sound'):
            expect(phone).to_contain_text(detail)
        say('I am nervous')
        expect(phone).to_contain_text('take it slowly')
        assert p.evaluate('lines.at(-1).rate===0.88')
        say('What did I record?')
        expect(phone).to_contain_text('pause before the third')
        press('Mute mic')
        assert p.evaluate('mics.at(-1).aborted')
        expect(phone).to_contain_text('Mic muted')
        press('Unmute mic')
        press('Talk')
        say('Replay')
        expect(phone).to_contain_text('On air')
        assert p.evaluate('rates.every(n=>n===8000)')
        assert phone.evaluate('(d)=>d.scrollWidth<=d.clientWidth')
        say('Add sparks')
        expect(desk).to_have_value('sparks')
        expect(phone).to_contain_text('bright flash')
        say('Erase my take')
        expect(desk).to_have_value('dry')
        expect(phone).to_contain_text('take is erased')
        expect(phone).not_to_contain_text('Take saved')
        say('How did I do?')
        expect(phone).to_contain_text('Give me three knocks')
        say('What did I record?')
        expect(phone).to_contain_text('using studio knocks')
        say('Hang up')
        expect(phone).to_have_count(0)
        say('Replay')
        press('Call Felix')
        press('Use buttons only')
        expect(phone).not_to_contain_text('Take saved')
        press('Recap')
        expect(phone).not_to_contain_text('Robin')
        p.evaluate('() => {navigator.mediaDevices.getUserMedia=()=>Promise.reject(new DOMException("Denied","NotAllowedError"))}')
        press('Record knocks')
        expect(phone).to_contain_text('Microphone unavailable')
        press('Studio knocks')
        expect(phone).to_contain_text('On air')
        p.keyboard.press('Escape')
        expect(phone).to_have_count(0)
        assert not errors,errors
        print(width,'call simulation passed',flush=True)
        p.close()
    browser.close()
