"""Real Web Audio with simulated speech APIs. No recording or model downloads."""
import os
from playwright.sync_api import expect, sync_playwright

with sync_playwright() as api:
    browser = api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    for width in (375, 1280):
        page = browser.new_page(viewport={'width': width, 'height': 850})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
            window.spoken = []
            window.notes = 0
            const start = OscillatorNode.prototype.start
            OscillatorNode.prototype.start = function(...args){
              notes++
              return start.apply(this,args)
            }
            window.SpeechRecognition = class {
              start(){window.rec=this}
              abort(){}
            }
            window.SpeechSynthesisUtterance = class {constructor(text){this.text=text}}
            Object.defineProperty(window,'speechSynthesis',{value:{
              cancel(){},getVoices(){return []},speak(line){spoken.push(line)}
            }})
        """)
        page.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/')+'#felix')
        page.set_default_timeout(5000)

        def press(label):
            page.get_by_role('button', name=label, exact=True).click()

        def result(words):
            page.evaluate('words=>rec.onresult({results:[[{transcript:words}]]})', words)

        def command(words):
            press('Speak & send')
            result(words)

        page.check('#felix input[type=checkbox]')
        command('Felix, follow the knocks.')
        expect(page.locator('.log p').last).to_contain_text('Lift the lid')
        assert page.evaluate('notes===0 && spoken.length===1')
        press('Scene music · Off')
        expect(page.get_by_role('button', name='Scene music · On')).to_be_visible()
        command('The second one.')
        expect(page.locator('.log p').last).to_contain_text('saving the third')
        page.wait_for_function('spoken.length===2 && notes===3')
        command('Make it more suspenseful')
        page.wait_for_function('spoken.length===3')
        command('Make it funny instead.')
        page.wait_for_function('spoken.length===4')
        assert page.evaluate('spoken[2].rate < spoken[3].rate && spoken[2].pitch < spoken[3].pitch')
        command('Darker ending')
        press('Cut!')
        page.wait_for_timeout(750)
        assert page.evaluate('spoken.length===4')
        press('Speak & send')
        press('Stop listening')
        result('Add a purple lantern')
        expect(page.locator('.log')).not_to_contain_text('purple lantern')
        command('Play the ending')
        page.wait_for_function('!document.querySelector("audio").paused && document.querySelector("audio").currentTime>=10')
        press('Pause')
        press('Mute')
        before = page.evaluate('[notes,spoken.length]')
        command('Make it funny')
        page.wait_for_timeout(750)
        assert page.evaluate('[notes,spoken.length]') == before
        press('Unmute')
        command('Switch to space.')
        expect(page.locator('.log p').last).to_contain_text('Moon')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert not errors, errors
        print(width, 'performance passed')
        page.close()
    browser.close()
