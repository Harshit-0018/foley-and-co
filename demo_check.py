"""No permissions or external services. Run with the local studio on port 8765."""
import os
import wave
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

folder = os.environ.get('CAPTURE_DIR')


def capture(name):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    if folder:
        page.evaluate('window.scrollTo(0,0)')
        page.screenshot(path=Path(folder)/f'{name}-{width}.png',full_page=True)


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    for width in (1280,375,320):
        page = browser.new_page(viewport={'width':width,'height':900})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.add_init_script('''window.micRequests=0;
            navigator.mediaDevices.getUserMedia=async()=>{window.micRequests++;throw Error("No mic")};''')
        page.goto('http://127.0.0.1:8765/')
        capture('entrance')
        page.locator('#demo').focus()
        page.keyboard.press('Enter')
        expect(page.locator('#cue')).to_contain_text('Studio knocks',timeout=20000)
        expect(page.locator('#beat')).to_have_text('Opening')
        expect(page.locator('#script .active')).to_contain_text('Midnight')
        initial=page.inner_text('#script')
        print(width,initial,flush=True)
        if width==1280:
            for part in ('Sound cue','Reaction','Reveal'):
                expect(page.locator('#beat')).to_have_text(part,timeout=12000)
            capture('rehearsal')
        else:
            capture('rehearsal')
        page.click('#remix')
        expect(page.locator('#title')).to_have_text('The Great Egg Heist',timeout=15000)
        expect(page.locator('#script')).to_contain_text('jury of hens')
        expect(page.locator('[data-fx=echo]')).to_have_attribute('aria-pressed','true')
        expect(page.locator('#cue')).to_contain_text('Studio knocks')
        capture('comedy')
        for name in ('comedy','mystery'):
            if name=='mystery':
                page.click('#undo')
                expect(page.locator('#script')).to_have_text(initial,timeout=10000)
            with page.expect_download() as dl:
                page.click('#save')
            with wave.open(str(dl.value.path()),'rb') as f:
                assert f.getframerate()==8000 and f.getnframes()>32000
            if folder and width==1280:
                dl.value.save_as(Path(folder)/f'{name}.wav')
        if width==1280 and page.is_visible('#example'):
            page.click('#example')
            expect(page.locator('#aiStatus')).to_contain_text('Local Qwen',timeout=30000)
            assert any(word in page.inner_text('#script').lower() for word in ('rice','box'))
            print('Live local reply',page.inner_text('#script'),flush=True)
            page.click('#example')
            expect(page.locator('#script')).to_contain_text('secret knock',timeout=10000)
            page.click('#replay')
            expect(page.locator('#script')).to_have_text(initial)
        page.click('#end')
        expect(page.locator('#demo')).to_be_enabled()
        assert not page.evaluate('micRequests') and not errors,errors
        page.close()
    browser.close()
    print('Demo passed')
