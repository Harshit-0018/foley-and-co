"""Exercise the Pages chat. Set CHECK_MODEL=1 for a real model download."""
import os
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as api:
    proxy=os.getenv('ROOM_PROXY')
    browser=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),proxy={'server':proxy,'bypass':'127.0.0.1'} if proxy else None)
    for width in (375,1280):
        p=browser.new_page(ignore_https_errors=bool(proxy),viewport={'width':width,'height':850})
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda e:print(e.text[:140]) if e.type=='error' else None)
        p.add_init_script("""window.SpeechRecognition=class {
          start(){this.onresult({results:[[{transcript:'How can I make rain?'}]]})}
          abort(){}
        };window.spoken=[];Object.defineProperty(window,'speechSynthesis',{value:{cancel(){},getVoices(){return []},speak(line){spoken.push(line.text)}}});window.SpeechSynthesisUtterance=class {constructor(t){this.text=t}}""")
        p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/'),timeout=60000)
        p.click('.talk')
        p.check('#felix input[type=checkbox]')
        p.click('text=Speak a question')
        p.click('#felix form button')
        expect(p.locator('.log')).to_contain_text('dry rice')
        assert 'rice' in p.evaluate('spoken[0]')
        p.click('text=Switch to comedy')
        expect(p.locator('#name')).to_contain_text('Egg')
        p.click('text=Clear chat')
        expect(p.locator('.log p')).to_have_count(1)
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
        def ask(q,expected):
            p.fill('#felix form input',q)
            p.click('#felix form button')
            expect(p.locator('.log p').last).to_contain_text(expected)
            print(p.locator('.log p').last.inner_text(),flush=True)
        ask('Give the mayor a funny name.', 'Mayor Benedict Scramble')
        ask('What does he do next?', 'Mayor Benedict Scramble bangs')
        if os.getenv('CAPTURE_DIR'):
            p.evaluate('document.fonts.ready')
            p.locator('#felix').screenshot(path=os.path.join(os.environ['CAPTURE_DIR'],f'felix-{width}.png'))
        ask('Call him Oliver', 'Oliver')
        ask('Switch to fantasy', 'Teacup')
        ask('What happens next?', 'Sir Steep')
        ask('Switch to comedy', 'Egg')
        ask('Go on','Oliver bangs')
        ask('Make it darker', 'chewing')
        ask('Less scary', 'washing up')
        p.click('text=Clear chat')
        ask('What happens next?', 'Mayor Benedict Scramble')
        p.click('text=Clear chat')
        if width==1280 and os.getenv('CHECK_MODEL'):
            p.click('text=Enable AI')
            expect(p.locator('.director')).to_contain_text('Turn AI off',timeout=245000)
            for q in ['What is inside the judge’s pocket?', 'What happens next?']:
                p.fill('#felix form input',q)
                p.click('#felix form button')
                expect(p.locator('.director')).to_contain_text('Turn AI off',timeout=95000)
                expect(p.locator('.log p').last).to_contain_text('Felix · AI')
                print(p.locator('.log p').last.inner_text(),flush=True)
            p.click('text=Turn AI off')
        else:
            p.route('**/felix-worker.js',lambda r:r.abort())
            p.click('text=Enable AI')
            expect(p.locator('.director')).to_contain_text('could not start')
            p.get_by_role('button',name='Sound tip',exact=True).click()
            expect(p.locator('.log')).to_contain_text('egg carton')
        assert not errors,errors
        print(width,'passed',flush=True)
        p.close()
    browser.close()
