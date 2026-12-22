"""End-to-end local voice test with speech synthesized into a Chromium microphone."""
import os
import json
from foley import decode
from pathlib import Path
import subprocess
import tempfile

from playwright.sync_api import sync_playwright, expect


def spoken_fixture(path):
    subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',
                    'flite=text=How can I make the sound of rain:voice=slt',
                    '-af','adelay=450,apad=pad_dur=3','-ar','48000',str(path)], check=True)


with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
    sample=Path(tmp)/'speech.wav'
    spoken_fixture(sample)
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=[
        '--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
        '--use-file-for-fake-audio-capture='+str(sample)])
    for width in (1280,375):
        page=browser.new_page(viewport={'width':width,'height':900})
        errors=[]
        replies=[]
        def capture(frame):
            msg=json.loads(frame)
            if msg['info'].get('conversational') and msg['events']:
                replies.append(decode(e['media']['payload'] for e in msg['events'] if e['event']=='media'))
        page.on('websocket',lambda socket:socket.on('framereceived',capture))
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto('http://127.0.0.1:8765/')
        page.click('#start')
        expect(page.locator('#voice')).to_be_enabled()
        page.click('#stock')
        expect(page.locator('#cue')).to_contain_text('Studio knocks')
        page.click('#loop')
        expect(page.locator('#status')).to_have_text('Listening…')
        expect(page.locator('#heard')).to_contain_text('rain',timeout=18000)
        print(width,page.inner_text('#heard'),page.inner_text('#script'),page.inner_text('#aiStatus'))
        expect(page.locator('#aiStatus')).to_contain_text('Local Qwen')
        if os.getenv('CAPTURE_DIR') and width==1280:
            dest=Path(os.environ['CAPTURE_DIR'])
            page.screenshot(path=dest/'felix.png',full_page=True)
            question=subprocess.check_output(['ffmpeg','-v','error','-i',str(sample),'-t','3','-ar','8000','-f','s16le','-'])
            subprocess.run(['ffmpeg','-y','-v','error','-f','s16le','-ar','8000','-i','pipe:0',
                            '-b:a','32k',str(dest/'felix.mp3')],input=question+bytes(4800)+replies[0],check=True)
        expect(page.locator('#status')).to_have_text('Listening…',timeout=20000)
        page.click('#loop')
        expect(page.locator('#loop')).to_have_attribute('aria-pressed','false')
        assert page.evaluate('stream === null && source === null')
        for text in ['I have a metal cup. How can I use it?', 'What object did I mention?', 'What scene are we making?']:
            page.fill('#direction',text)
            page.click('#ask')
            expect(page.locator('#heard')).to_contain_text(text,timeout=15000)
            print(width,text,page.inner_text('#script'))
            if text.startswith('What object'):
                expect(page.locator('#script')).to_contain_text('cup')
        expect(page.locator('#script')).to_contain_text('Midnight Piano')
        expect(page.locator('#save')).to_be_enabled()
        page.click('#replay')
        expect(page.locator('#script')).to_contain_text('Midnight.')
        page.click('#erase')
        expect(page.locator('#heard')).to_be_empty()
        expect(page.locator('#save')).to_be_disabled()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.click('#end')
        assert not errors, errors
        page.close()
    browser.close()
