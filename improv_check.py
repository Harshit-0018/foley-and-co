"""Exercise the instant subplot and interruption without downloading a model."""
import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as api:
    browser = api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    for width in (375, 1280):
        page = browser.new_page(viewport={'width': width, 'height': 850})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
            Object.defineProperty(window,'LanguageModel',{value:{
                availability: async ()=>'available',
                create: async ()=>({prompt:()=>new Promise(resolve=>window.finish=resolve)})
            }})
            Object.defineProperty(navigator.mediaDevices,'getUserMedia',{
                value:async()=>{throw new DOMException('Denied','NotAllowedError')}
            })
        """)
        page.goto(os.getenv('ROOM_URL', 'http://127.0.0.1:8989/')+'#felix')
        last = page.locator('.log p').last

        def ask(question):
            page.fill('#felix form input', question)
            page.click('#felix form button')

        def press(label):
            page.get_by_role('button', name=label, exact=True).click()

        expect(page.locator('.director')).to_contain_text('Browser AI available')
        ask('What if it’s my brother?')
        press('Knock back')
        expect(last).to_contain_text('saving the third')
        ask('Make it funny instead')
        expect(last).to_contain_text('larger size')
        ask('Call them June')
        ask('Add a bell')
        press('Who set the timer?')
        expect(last).to_contain_text('June picks up the bell')
        ask('Switch to comedy')
        press('Follow the knocks')
        press('Search the hat')
        expect(last).to_contain_text('room service')
        expect(last).not_to_contain_text('June')
        ask('Switch to mystery')
        press('Lift the lid')
        expect(last).to_contain_text('June sets down the bell')
        ask('Which bird is outside?')
        page.wait_for_function('typeof window.finish === "function"')
        press('Cut!')
        page.evaluate('window.finish("A stale answer arrives too late.")')
        press('Why?')
        expect(page.locator('.log')).not_to_contain_text('stale answer')
        press('Clear chat')
        press('Follow the knocks')
        press('Lift the lid')
        expect(page.locator('.log')).not_to_contain_text('June')
        page.click('#record')
        expect(page.locator('output')).to_contain_text('Microphone blocked')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        print(width, 'improv passed')
        page.close()
    browser.close()
