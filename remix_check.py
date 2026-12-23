"""Exercise the listening room against a static server, with a fake mic only."""
import os, tempfile, wave
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from foley import knocks

url=os.getenv('ROOM_URL','http://127.0.0.1:8989/')
with tempfile.TemporaryDirectory() as folder, sync_playwright() as api:
    sample=Path(folder)/'desk.wav'
    with wave.open(str(sample),'wb') as out:
        out.setparams((1,2,8000,0,'NONE','NONE'))
        out.writeframes(knocks()*12)
    proxy=os.getenv('ROOM_PROXY')
    browser=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),
        proxy={'server':proxy} if proxy else None,
        args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
              '--use-file-for-fake-audio-capture='+str(sample)])
    for width in (1280,375):
        page=browser.new_page(ignore_https_errors=bool(proxy),viewport={'width':width,'height':900})
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.on('request',lambda r: errors.append(r.url) if r.method!='GET' else None)
        assert page.goto(url,timeout=60000).ok
        page.wait_for_selector('.play')
        page.evaluate('document.fonts.ready')
        if os.getenv('CAPTURE_DIR'):
            page.screenshot(path=Path(os.environ['CAPTURE_DIR'])/f'player-{width}.png',full_page=True)
        page.keyboard.press('?')
        expect(page.locator('dialog')).to_be_visible()
        page.keyboard.press('Escape')
        page.keyboard.press('m')
        expect(page.locator('audio')).to_have_js_property('muted',True)
        page.keyboard.press('m')
        page.click('.play')
        expect(page.locator('.play')).to_have_attribute('aria-label','Pause')
        page.click('#next')
        expect(page.locator('.play')).to_have_attribute('aria-label','Play')
        page.click('#record')
        page.wait_for_selector('text=Restore original',timeout=45000)
        for i in range(5):
            page.locator('nav button').nth(i).click()
            page.click('#jump')
            expect(page.locator('li.active')).to_contain_text('Your recording')
            page.wait_for_function('document.querySelector("audio").src.startsWith("blob:") && document.querySelector("audio").duration>10 && !document.querySelector("audio").paused')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        with page.expect_download() as dl:
            page.click('[download]')
        with wave.open(str(dl.value.path())) as result:
            assert result.getframerate()==24000 and result.getnframes()>240000
        page.click('text=Restore original')
        expect(page.locator('audio')).to_have_attribute('src','space.mp3')
        assert not errors,errors
        print(width,'remix passed',flush=True)
        page.close()
    browser.close()
