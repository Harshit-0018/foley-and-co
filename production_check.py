"""Opt-in download and playback regression. Fetches the pinned Flite runtime. Synthetic sound only."""
from playwright.sync_api import sync_playwright,expect
import os, wave, tempfile
from pathlib import Path
url=os.getenv('ROOM_URL','http://127.0.0.1:8989/')
proxy=os.getenv('ROOM_PROXY')
with sync_playwright() as api, tempfile.TemporaryDirectory() as folder:
 b=api.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),
    proxy={'server':proxy,'bypass':'127.0.0.1'} if proxy else None)
 for size in (375,1280):
  p=b.new_page(viewport={'width':size,'height':835})
  p.set_default_timeout(18000)
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)))

  p.add_init_script("""window.streams=[];window.tones=[];
  navigator.mediaDevices.getUserMedia=async()=>{
   const ctx=new AudioContext(),o=ctx.createOscillator(),out=ctx.createMediaStreamDestination();
   o.frequency.value=[321,523,769][streams.length]||1200;
   o.connect(out);o.start();tones.push(ctx);streams.push(out.stream);return out.stream
  }""")
  p.goto(url,wait_until='domcontentloaded',timeout=50000)
  def click(x):p.get_by_role('button',name=x,exact=True).click()
  click('Call Felix');click('Use buttons only');p.locator('.production summary').click()
  if size==375:
   for role in ['Signal','Atmosphere','Reply']:
    click('Record '+role)
    expect(p.get_by_role('button',name='Solo '+role,exact=True)).to_be_visible(timeout=12000)
    click('Solo '+role);p.wait_for_timeout(200)
   assert p.evaluate("streams.every(s=>s.getTracks().every(t=>t.readyState==='ended'))")
  click('Start a submarine rescue')
  expect(p.locator('.callScript')).to_contain_text('Try another take',timeout=20000)
  assert 'compass' in p.locator('.callScript').inner_text()
  p.get_by_label('Sound artist',exact=True).fill('Maya')
  p.get_by_label('Pronunciation').fill('My ah')
  click('Render episode')
  if size==375:
   click('Cancel render')
   click('Render episode')
  try:expect(p.locator('.master a')).to_be_visible(timeout=102000)
  except:
   print(p.locator('.phone').inner_text()[:2200],flush=True);raise
  assert p.locator('.phone').evaluate('d=>d.scrollWidth<=d.clientWidth')
  print(size,p.locator('.master').inner_text(),flush=True)
  with p.expect_download() as d:p.locator('.master a').click()
  path=Path(folder)/f'episode-{size}.wav'
  d.value.save_as(path)
  assert 'maya' in d.value.suggested_filename
  with wave.open(str(path)) as w:
   print('WAV',w.getparams(),flush=True)
   assert w.getframerate()==16000 and w.getnframes()>15*16000
  assert not errors,errors
  p.locator('.master audio').evaluate('audio=>audio.play()')
  p.wait_for_function("document.querySelector('.master audio').currentTime>0")
  click('Clear recordings')
  assert p.locator('.master').count()==0
  assert p.get_by_role('button',name='Solo Atmosphere').count()==0
  click('End call')
  p.close()
 b.close()
