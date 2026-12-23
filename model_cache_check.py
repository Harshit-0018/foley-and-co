"""Real Qwen first load and return visit. Uses a disposable Chromium profile."""
import os
import tempfile
from playwright.sync_api import sync_playwright, expect

url = os.getenv('ROOM_URL', 'http://127.0.0.1:8989/')
proxy = os.getenv('ROOM_PROXY')
with sync_playwright() as api, tempfile.TemporaryDirectory() as profile:
    ctx = api.chromium.launch_persistent_context(
        profile, executable_path=os.getenv('CHROMIUM_PATH'),
        proxy={'server':proxy,'bypass':'127.0.0.1'} if proxy else None,
        ignore_https_errors=bool(proxy), args=['--disable-dev-shm-usage'])
    p = ctx.pages[0] if ctx.pages else ctx.new_page()
    requests = []
    ctx.on('request',lambda r: requests.append(r.url) if '.onnx' in r.url else None)
    for visit in range(2):
        if visit:
            requests.clear()
            ctx.route('**/*.onnx*', lambda r:r.abort())
        assert (p.reload(timeout=60000) if visit else p.goto(url,timeout=60000)).ok
        p.click('.optional summary')
        p.click('text=Enable AI')
        expect(p.locator('.director')).to_contain_text('Turn AI off', timeout=605000 if not visit else 120000)
        expect(p.locator('.director')).to_contain_text('Loaded saved weights' if visit else 'Weights saved')
        print('visit', visit+1, 'ONNX requests including redirects', len(requests), flush=True)
        if not visit:
            assert requests
            continue
        assert not requests
        p.click('text=Switch to comedy')
        p.click('text=Clear chat')
        p.fill('#felix form input','What is inside the judge’s pocket?')
        p.click('#felix form button')
        expect(p.locator('.director')).to_contain_text('Turn AI off',timeout=185000)
        expect(p.locator('.log p').last).to_contain_text('AI / Qwen2.5')
        print(p.locator('.log p').last.inner_text(), flush=True)
        p.click('text=Turn AI off')
        p.click('text=Remove saved models')
        expect(p.locator('.director')).to_contain_text('Saved model files removed')
        assert p.evaluate("""async()=>{const {modelCache}=await import('./model-cache.js');
          return !await modelCache(()=>{}).match('https://huggingface.co/onnx-community/Qwen2.5-0.5B-Instruct/resolve/main/onnx/model_quantized.onnx')}""")
    ctx.close()
