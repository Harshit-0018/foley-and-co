"""No microphone or paid provider. Set EXPORT_WAV=1 for the optional Flite download."""
import os
import wave
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    proxy=os.getenv('ROOM_PROXY')
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),
        proxy={'server':proxy,'bypass':'127.0.0.1'} if proxy else None)
    for width in (375,1280):
        page=browser.new_page(viewport={'width':width,'height':820})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.add_init_script("""window.mics=0
        navigator.mediaDevices.getUserMedia=async()=>{mics++;throw Error()}
        Object.defineProperty(window,'LanguageModel',{value:undefined})
        window.plays=[]
        const start=AudioBufferSourceNode.prototype.start
        AudioBufferSourceNode.prototype.start=function(...args){plays.push(this.buffer.duration);return start.apply(this,args)}""")
        page.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/'),wait_until='domcontentloaded',timeout=60000)
        page.set_default_timeout(24000)
        def click(label):
            page.get_by_role('button',name=label,exact=True).click()
        def say(text):
            box=page.get_by_label('Direct the call')
            box.fill(text)
            box.press('Enter')
        script=page.locator('.callScript')
        def hear(line):
            expect(script).to_contain_text(line,timeout=22000)
        click('Direct the story')
        hear('Home is a blank space')
        assert page.evaluate('plays.some(x=>x>8)')
        click('Light the lamp')
        hear('crooked window')
        click('Softer tone')
        hear('slow down')
        say('second')
        hear('glow')
        click('Rewind')
        hear('crooked window')
        click('Rewind')
        hear('blank space')
        say('Felix, light the lamp, no wait, ring the bell')
        hear('teaspoon')
        say('Call me Maya')
        hear('Maya')
        click('Call him back')
        hear('two sugars')
        click('The next morning')
        hear('sugar bowl')
        click('Why?')
        hear('how she takes her tea')
        click('Story so far')
        hear('ring the bell')
        assert 'lamp' not in script.inner_text().lower()
        click('Produce all three acts')
        assert page.locator('.production').evaluate('d=>d.open')
        assert page.locator('.phone').evaluate('d=>d.scrollWidth<=d.clientWidth')
        if os.getenv('EXPORT_WAV'):
            click('Render episode')
            with page.expect_download(timeout=110000) as d:
                page.locator('.master a').click(timeout=105000)
            assert 'last-broadcast-by-maya' in d.value.suggested_filename
            with wave.open(str(d.value.path())) as w:
                assert w.getframerate()==16000 and w.getnframes()>35*16000
                print(width,'render seconds',w.getnframes()/16000,flush=True)
        say('Forget me')
        expect(page.locator('.act')).to_have_count(0)
        expect(page.locator('.master')).to_have_count(0)
        click('End call')
        click('Direct the story')
        hear('blank space')
        assert 'Maya' not in page.locator('.phone').inner_text()
        say('resume lamp')
        hear('crooked window')
        say('first actually second')
        hear('street name')
        click('Rewind')
        hear('crooked window')
        assert page.evaluate('mics===0')
        click('End call')
        assert not errors,errors
        print(width,'broadcast passed',flush=True)
        page.close()
    browser.close()
