"""Exercise the Pages chat. Set CHECK_MODEL=1 for a real model download."""
import os
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as api:
    proxy=os.getenv('ROOM_PROXY')
    browser=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),proxy={'server':proxy,'bypass':'127.0.0.1'} if proxy else None)
    for width in (375,1280):
        p=browser.new_page(ignore_https_errors=bool(proxy),viewport={'width':width,'height':850})
        errors=[]
        p.on('console',lambda e:print(e.text[:140]) if e.type=='warning' else None)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda e:print(e.text[:140]) if e.type=='error' else None)
        p.add_init_script("""window.SpeechRecognition=class {
          start(){this.onresult({results:[[{transcript:'How can I make rain?'}]]})}
          abort(){}
        };window.spoken=[];Object.defineProperty(window,'speechSynthesis',{value:{cancel(){},getVoices(){return []},speak(line){spoken.push(line.text)}}});window.SpeechSynthesisUtterance=class {constructor(t){this.text=t}}""")
        model_requests=[]
        p.on('request',lambda r:model_requests.append(r.url) if any(s in r.url for s in ('felix-worker.js','huggingface.co','cdn.jsdelivr.net')) else None)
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
        expect(p.locator('.cuts button').nth(1)).to_have_attribute('aria-pressed','true')
        p.click('text=Hear After dark ending')
        expect(p.locator('li.active')).to_contain_text('chewing')
        ask('Less scary', 'washing up')
        expect(p.locator('.cuts button').first).to_have_attribute('aria-pressed','true')
        p.click('text=Clear chat')
        ask('What happens next?', 'Mayor Benedict Scramble')
        p.click('text=Clear chat')
        assert not model_requests,model_requests
        p.click(".optional summary")
        expect(p.locator('.model select')).to_have_value('qwen')
        if width==1280 and os.getenv('CHECK_MODEL'):
            p.locator('.model select').select_option(os.getenv('FELIX_MODEL','qwen'))
            p.click('text=Enable AI')
            expect(p.locator('.model select')).to_be_disabled()
            expect(p.locator('.director')).to_contain_text('Turn AI off',timeout=605000)
            for q in ['What is inside the judge’s pocket?', 'What happens next?']:
                p.fill('#felix form input',q)
                p.click('#felix form button')
                expect(p.locator('.director')).to_contain_text('Turn AI off',timeout=185000)
                engine='SmolLM2' if os.getenv('FELIX_MODEL')=='light' else 'Qwen2.5'
                expect(p.locator('.log p').last).to_contain_text('Felix · AI / '+engine)
                assert "egg is the judge" not in p.locator('.log p').last.inner_text()
                assert 'pieces of paper and a piece of paper' not in p.locator('.log p').last.inner_text()
                print(p.locator('.log p').last.inner_text(),flush=True)
            p.click('text=Turn AI off')
            expect(p.locator('.model select')).to_be_enabled()
        else:
            # Hold the first load in a silent worker to check cancellation without fetching weights.
            p.route('**/felix-worker.js*',lambda r:r.fulfill(content_type='text/javascript',body='onmessage=()=>{}'))
            p.click('text=Enable AI')
            expect(p.locator('.model select')).to_be_disabled()
            p.click('text=Cancel download')
            expect(p.locator('.model select')).to_be_enabled()
            p.locator('.model select').select_option('light')
            p.unroute('**/felix-worker.js*')
            p.route('**/felix-worker.js*',lambda r:r.abort())
            p.locator('.model select').select_option(os.getenv('FELIX_MODEL','qwen'))
            p.click('text=Enable AI')
            expect(p.locator('.director')).to_contain_text('AI unavailable')
            p.get_by_role('button',name='Sound tip',exact=True).click()
            expect(p.locator('.log')).to_contain_text('egg carton')
        assert not errors,errors
        print(width,'passed',flush=True)
        p.close()
    browser.close()
