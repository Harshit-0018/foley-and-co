"""Optional Chromium test with a synthetic microphone. Run with server active."""
from playwright.sync_api import sync_playwright
import os

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'), args=[
        '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
    page = browser.new_page(viewport={'width':375,'height':760})
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto('http://127.0.0.1:8765/')
    def wait(label):
        page.locator('#status').filter(has_text=label).wait_for(timeout=16000)
        print(page.locator('#status').inner_text())
    page.click('#start')
    wait('PLAYING')
    page.click('#sample')
    wait('cue loaded')
    page.click('[data-key="5"]')
    wait('PLAYING / comedy')
    page.click('[data-key="0"]')
    wait('READY')
    page.click('#mic')
    wait('RECORDING')
    wait('PLAYING')
    page.click('[data-key="2"]')
    wait('READY / comedy / cue loaded')
    page.click('#end')
    wait('Disconnected')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    browser.close()
