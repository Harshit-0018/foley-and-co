"""Exercise Chromium with a repeatable, synthetic microphone signal."""
import os
import tempfile
import shutil
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from foley import knocks

with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
    sample = Path(folder)/'test.wav'
    with wave.open(str(sample),'wb') as out:
        out.setparams((1,2,8000,0,'NONE','NONE'))
        out.writeframes(knocks()*8)
    executable = os.getenv('CHROMIUM_PATH')
    flags = ['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
             '--use-file-for-fake-audio-capture='+str(sample)]
    try:
        browser = p.chromium.launch(executable_path=executable,args=flags)
    except Exception as exc:
        if executable or "Executable doesn't exist" not in str(exc):
            raise
        for candidate in ('google-chrome','chromium','chromium-browser','msedge'):
            try:
                path = shutil.which(candidate)
                if path:
                    browser = p.chromium.launch(executable_path=path,args=flags)
                    break
            except Exception:
                continue
        else:
            raise RuntimeError('Install Playwright Chromium or set CHROMIUM_PATH to a working executable') from exc


    print('Chromium',browser.version)
    for width in (375,1280):
        page = browser.new_page(viewport={'width':width,'height':940})
        errors = []
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto('http://127.0.0.1:8765/')
        page.click('#start')
        expect(page.locator('#stock')).to_be_enabled()
        page.click('#stock')
        expect(page.locator('#cue')).to_contain_text('Studio knocks')
        page.click('[data-key="5"]')
        expect(page.locator('#title')).to_have_text('The Great Egg Heist')
        page.click('[data-fx="reverse"]')
        expect(page.locator('[data-fx="reverse"]')).to_have_attribute('aria-pressed','true')
        page.click('#erase')
        expect(page.locator('#save')).to_be_disabled()
        page.click('#mic')
        expect(page.locator('#status')).to_contain_text('Recording')
        expect(page.locator('#cue')).to_contain_text('Your cue',timeout=15000)
        expect(page.locator('#status')).to_have_text('Playing')
        if os.getenv('REQUIRE_AI') or page.is_enabled('#improvise'):
            expect(page.locator('#improvise')).to_be_enabled()
            page.fill('#direction','a red umbrella' if width==375 else 'a singing key')
            page.click('#improvise')
            expect(page.locator('#aiStatus')).to_contain_text('Local Qwen',timeout=30000)
            script = page.inner_text('#script')
            print(width,script)
            page.click('#replay')
            expect(page.locator('#status')).to_have_text('Playing')
            assert page.inner_text('#script') == script
            if os.getenv('CAPTURE_DIR'):
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=Path(os.environ['CAPTURE_DIR'])/f'studio-{width}.png',full_page=True)
        else:
            expect(page.locator('#aiStatus')).to_contain_text('Scripted mode')
        with page.expect_download() as dl:
            page.click('#save')
        with wave.open(str(dl.value.path()),'rb') as wav:
            assert wav.getframerate()==8000 and wav.getnframes()>32000
            print(width,'WAV seconds',wav.getnframes()/8000)
        if os.getenv('CAPTURE_DIR'):
            dl.value.save_as(Path(os.environ['CAPTURE_DIR'])/f'take-{width}.wav')
        if page.is_enabled('#undo'):
            page.click('#undo')
            expect(page.locator('#aiStatus')).to_contain_text('Scripted take')
        if os.getenv('REQUIRE_AI'):
            for button,label in [('bed','Lead + Ambience'),('accent','Lead + Ambience + Accent')]:
                page.click('#'+button)
                expect(page.locator('#tracks')).to_contain_text(label,timeout=15000)
            original = page.inner_text('#script')
            for prompt in ('a confused penguin','a missing violin'):
                page.fill('#direction',prompt)
                page.click('#story')
                expect(page.locator('#story')).to_be_enabled(timeout=60000)
                if 'Full scene' in page.inner_text('#aiStatus'):
                    break
                expect(page.locator('#aiStatus')).to_contain_text('rejected')
                assert page.inner_text('#script') == original
                print('Previous take preserved after rejected story')
            assert 'Full scene' in page.inner_text('#aiStatus')
            print(width,'layered scene',page.inner_text('#script'))
            with page.expect_download() as mix:
                page.click('#save')
            with wave.open(str(mix.value.path()),'rb') as wav:
                assert wav.getnframes()>32000
            if os.getenv('CAPTURE_DIR'):
                page.screenshot(path=Path(os.environ['CAPTURE_DIR'])/f'mix-{width}.png',full_page=True)
            page.click('#clearBed')
            expect(page.locator('#tracks')).to_contain_text('Lead + Accent')
            page.click('#clearAccent')
            expect(page.locator('#tracks')).not_to_contain_text('Accent')
        page.click('#end')
        expect(page.locator('#status')).to_have_text('Session ended')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors,errors
        page.close()
    browser.close()
