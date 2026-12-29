"""Check live Seat choices, cancellation and replay with a synthetic Web Audio mic."""
import os
from playwright.sync_api import sync_playwright, expect


def check():
    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        for width in (375,1280):
            p = browser.new_page(viewport={'width':width,'height':840})
            p.set_default_timeout(18000)
            errors = []
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.add_init_script("""window.tracks=[];
            const start=AudioBufferSourceNode.prototype.start;
            AudioBufferSourceNode.prototype.start=function(...args){
              if(this.buffer?.sampleRate===8000)tracks.push(this.buffer.getChannelData(0).slice());
              return start.apply(this,args);
            };
            navigator.mediaDevices.getUserMedia=async()=>{
              const ctx=new AudioContext(),dest=ctx.createMediaStreamDestination();
              const b=ctx.createBuffer(1,3*ctx.sampleRate,ctx.sampleRate),a=b.getChannelData(0);
              for(const t of [.6,.78,1.42])for(let i=0;i<.07*ctx.sampleRate;i++){
                const s=i/ctx.sampleRate;
                a[Math.floor(ctx.sampleRate*t)+i]=.75*Math.exp(-50*s)*Math.sin(3100*s);
              }
              const n=ctx.createBufferSource();n.buffer=b;n.connect(dest);n.start();
              window.synthetic=ctx;
              return dest.stream;
            }""")
            p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/'))
            def click(label):
                p.get_by_role('button',name=label,exact=True).click()
            click('Call Felix')
            click('Use buttons only')
            click('Record knocks')
            expect(p.locator('.takeLabel')).to_contain_text('Take saved',timeout=20000)
            click('Play The Last Seat')
            click('Go home')
            expect(p.locator('.callScript')).to_contain_text('Nell answers your rhythm',timeout=10000)
            expect(p.locator('.callScript')).to_contain_text('platform bell')
            p.evaluate('window.first=tracks.at(-1)')
            click('Stay on air')
            expect(p.locator('.callScript')).to_contain_text('transmitter clicks')
            assert p.evaluate('window.second=tracks.at(-1);first.some((v,i)=>second[i]!==v)')
            click('Replay')
            expect(p.locator('.callScript')).to_contain_text('transmitter clicks')
            assert p.evaluate('tracks.at(-1)!==second && second.every((v,i)=>tracks.at(-1)[i]===v)')
            click('Erase take')
            expect(p.locator('.takeLabel')).to_have_count(0)
            click('Play The Last Seat')
            click('Stay on air')
            expect(p.locator('.callScript')).to_contain_text('studio rhythm',timeout=12000)
            assert not errors,errors
            print(width,'personal answers, interruption, replay and reset passed',flush=True)
            p.close()
        browser.close()


if __name__ == '__main__':
    check()
