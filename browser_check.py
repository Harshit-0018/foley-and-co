"""Optional Chromium check. Run with the server active. No real mic required."""
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'), args=[
        '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'])
    for width in (375, 1280):
        page = browser.new_page(viewport={'width': width, 'height': 840})
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto('http://127.0.0.1:8765/')
        page.click('#start')
        expect(page.locator('#stock')).to_be_enabled()
        page.click('#stock')
        expect(page.locator('#cue')).to_contain_text('Studio knocks')
        page.click('[data-key="5"]')
        expect(page.locator('#title')).to_have_text('The Great Egg Heist')
        page.click('[data-fx="reverse"]')
        expect(page.locator('[data-fx="reverse"]')).to_have_attribute('aria-pressed','true')
        with page.expect_download() as dl:
            page.click('#save')
        assert dl.value.path().read_bytes()[:4] == b'RIFF'
        page.click('#erase')
        expect(page.locator('#save')).to_be_disabled()
        page.click('#mic')
        expect(page.locator('#status')).to_contain_text('Recording')
        expect(page.locator('#status')).to_have_text('Playing',timeout=15000)
        page.click('#end')
        expect(page.locator('#status')).to_have_text('Session ended')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        page.close()
    browser.close()
