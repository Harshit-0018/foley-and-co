"""Exercise every listening room track with networking disabled."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as api:
    browser=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
    for width in (375,1280):
        page=browser.new_page(viewport={'width':width,'height':850},offline=True)
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto((Path(__file__).parent/'demo/index.html').resolve().as_uri())
        for i in range(5):
            page.locator('nav button').nth(i).click()
            page.click('#jump')
            page.wait_for_function('!document.querySelector("audio").paused && document.querySelector("audio").duration>10')
            expect(page.locator('li.active')).to_contain_text('Three studio knocks')
            page.evaluate('document.querySelector("audio").currentTime=document.querySelector("audio").duration-1')
            expect(page.locator('li.active')).to_contain_text('Reveal')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.click('#next')
        expect(page.locator('#name')).to_have_text('The Midnight Piano')
        assert not errors,errors
        if os.getenv('CAPTURE_DIR'):
            page.screenshot(path=str(Path(os.environ['CAPTURE_DIR'])/f'room-{width}.png'),full_page=True)
        page.close()
        print(width,'passed')
    browser.close()
