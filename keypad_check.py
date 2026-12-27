"""Exercise the browser keypad without a telephone or physical microphone."""
import os, wave
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as pw:
 proxy=os.getenv('ROOM_PROXY')
 b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),proxy={'server':proxy,'bypass':'127.0.0.1'} if proxy else None)
 for width in (375,1280):
  p=b.new_page(viewport={'width':width,'height':844})
  p.add_init_script("""window.calls=0;window.active=0;
  window.SpeechRecognition=class{start(){active++}abort(){active--;this.onend?.()}}
  window.SpeechSynthesisUtterance=class{constructor(s){this.text=s}}
  Object.defineProperty(window,'speechSynthesis',{value:{cancel(){},speak(){}}})
  navigator.mediaDevices.getUserMedia=async()=>{
    window.calls++;window.ctx=new AudioContext()
    const dest=ctx.createMediaStreamDestination()
    for(const t of [.55,.85,2.65]){
      const osc=ctx.createOscillator();osc.connect(dest)
      osc.start(ctx.currentTime+t);osc.stop(ctx.currentTime+t+.08)
    }
    return dest.stream
  }""")
  p.goto(os.getenv('ROOM_URL','http://127.0.0.1:8989/'),wait_until='domcontentloaded',timeout=55000)
  p.set_default_timeout(14000)
  def click(name):p.get_by_role('button',name=name,exact=True).click()
  click('Call Felix');click('Use buttons only')
  p.locator('.handset summary').click()
  script=p.locator('.callScript')
  click('Play Line 13')
  expect(script).to_contain_text('Three knocks.')
  click('Trace the call')
  expect(script).to_contain_text('tin can')
  link=p.locator('.line13 a')
  with p.expect_download() as download:
   link.click()
  with wave.open(str(download.value.path())) as wav:
   assert wav.getframerate()==8000 and wav.getnframes()>12*8000
   assert any(wav.readframes(wav.getnframes()))
  click('Answer the call')
  expect(script).to_contain_text('shoes')
  for key,value in [('2 Studio','Piano'),('5 Comedy','Egg'),('8 Space','Original'),('9 Ending','After dark'),('3 Replay','After dark'),('* Cut','Cut.')]:
   click('Key '+key);expect(script).to_contain_text(value,timeout=16000)
  assert p.evaluate('calls===0&&active===0')
  click('Key # Voice')
  expect(script).to_contain_text('Listening')
  click('Key # Voice')
  expect(script).to_contain_text('Voice off')
  click('Key 1 Record')
  expect(p.locator('.takeLabel')).to_contain_text('Delayed third tap',timeout=12000)
  assert p.evaluate('calls===1')
  expect(link).to_have_count(0)
  click('Play Line 13')
  expect(script).to_contain_text('wait before')
  click('Trace the call')
  expect(script).to_contain_text('shadows')
  expect(link).to_be_visible()
  click('Key 0 Erase')
  expect(link).to_have_count(0)
  expect(script).to_contain_text('erased')
  assert p.evaluate('active===0')
  assert p.locator('.phone').evaluate('d=>d.scrollWidth<=d.clientWidth')
  click('End call')
  print(width,'keypad passed',flush=True)
  p.close()
 b.close()
