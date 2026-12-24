"""Guided rehearsal with simulated speech and actual MP3 playback."""
import os
from playwright.sync_api import expect, sync_playwright

with sync_playwright() as api:
    browser = api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    for width in (375, 1280):
        p = browser.new_page(viewport={'width': width, 'height': 850})
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.set_default_timeout(4500)
        p.add_init_script("""
            window.mics=[]
            window.lines=[]
            window.SpeechRecognition=class {
              start(){mics.push(this)}
              abort(){this.aborted=true;this.onend()}
            }
            window.SpeechSynthesisUtterance=class {constructor(text){this.text=text}}
            Object.defineProperty(window,'speechSynthesis',{value:{
              cancel(){},speak(line){lines.push(line)}
            }})
        """)
        p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/')+'#felix')

        def press(label):
            p.get_by_role('button', name=label, exact=True).click()

        def listen():
            count=p.evaluate('mics.length')
            p.evaluate('lines.at(-1).onend()')
            p.wait_for_function('n=>mics.length===n+1',arg=count)

        def say(q):
            p.evaluate('q=>mics.at(-1).onresult({results:[[{transcript:q}]]})',q)

        press('Start rehearsal')
        assert p.evaluate('!lines.length && !mics.length')
        press('Start hands-free')
        assert p.evaluate('lines.length===1 && !mics.length')
        listen()
        say('maybe')
        assert p.evaluate('lines.at(-1).text.includes("missed")')
        listen()
        p.evaluate('mics.at(-1).onerror({error:"no-speech"})')
        expect(p.locator('.promptCard')).to_contain_text('place is saved')
        press('Start hands-free')
        listen()
        say('the key')
        listen()
        say('second choice')
        listen()
        say('after dark')
        expect(p.locator('.promptCard')).to_contain_text('knock back')
        expect(p.locator('.promptCard')).to_contain_text('key')
        p.evaluate('lines.at(-1).onend()')
        p.wait_for_function('!document.querySelector("audio").paused && document.querySelector("audio").src.includes("mystery-dark")')
        press('Pause my cut')
        press('Exit rehearsal')
        press('Start rehearsal')
        press('Start hands-free')
        listen()
        press('Stop hands-free')
        assert p.evaluate('mics.at(-1).aborted')
        say('bell')
        expect(p.locator('.promptCard')).to_contain_text('1 of 3')
        press('Start hands-free')
        listen()
        p.evaluate('mics.at(-1).onerror({error:"not-allowed"})')
        expect(p.locator('.promptCard')).to_contain_text('Microphone blocked')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        press('1 · Bell')
        press('1 · Lift the lid')
        press('1 · Original')
        press('Play my cut')
        p.wait_for_function('!document.querySelector("audio").paused && document.querySelector("audio").src.includes("mystery.mp3")')
        press('Exit rehearsal')
        press('Start rehearsal')
        press('Start hands-free')
        n=p.evaluate('mics.length')
        press('Exit rehearsal')
        p.evaluate('lines.at(-1).onend()')
        p.wait_for_timeout(400)
        assert p.evaluate('mics.length')==n
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        press('Start rehearsal')
        press('Start hands-free')
        listen()
        say('stop')
        expect(p.locator('.promptCard')).to_contain_text('Voice off')
        press('Start hands-free')
        listen()
        press('Next story')
        expect(p.locator('.director')).to_contain_text('comedy')
        assert p.evaluate('mics.at(-1).aborted')
        say('Bell')
        expect(p.locator('.guided')).to_have_count(0)
        assert not errors, errors
        print(width,'guided rehearsal passed')
        p.close()
    browser.close()
