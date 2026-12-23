"""No model downloads. Simulate both built-in browser API availability states."""
import os
from playwright.sync_api import sync_playwright,expect

with sync_playwright() as api:
    proxy=os.getenv('ROOM_PROXY')
    b=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),proxy={'server':proxy} if proxy else None)
    for width,mode in [(375,'downloadable'),(1280,'available'),(1280,'absent')]:
        p=b.new_page(viewport={'width':width,'height':900},ignore_https_errors=bool(proxy))
        downloads=[]
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('request',lambda r:downloads.append(r.url) if any(x in r.url for x in ('felix-worker','huggingface','jsdelivr','.onnx')) else None)
        p.add_init_script("""window.created=0; Object.defineProperty(window,'LanguageModel',{value:MODE==='absent'?undefined:{
           availability:async()=>MODE,
           create:async()=>{created++;return {prompt:async()=> 'A sparrow taps the glass with a silver spoon.',destroy(){}}}
        }})""".replace('MODE',repr(mode)))
        p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8991/'),timeout=60000)
        for visit in range(2):
            if visit:p.reload()
            p.click('.talk')
            def ask(q):
                p.fill('#felix form input',q)
                p.click('#felix form button')
            if mode=='available':
                expect(p.locator('.director')).to_contain_text('Browser AI available')
                ask('What bird is in the window?')
                expect(p.locator('.log')).to_contain_text('sparrow')
                assert p.evaluate('created')==1
            else:
                ask('What’s hidden inside?')
                expect(p.locator('.log')).to_contain_text('newspaper')
                ask('Add a bell')
                expect(p.locator('.log')).to_contain_text('bell beside')
                assert p.evaluate('created')==0
            ask('Switch to comedy')
            ask('What happens next?')
            expect(p.locator('.log')).to_contain_text('Mayor Benedict Scramble')
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not downloads and not errors,(downloads,errors)
        print(mode,width,'passed twice',flush=True)
        p.close()
    b.close()
