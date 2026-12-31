from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
 b=p.chromium.launch(channel='msedge')
 t=b.new_page(viewport={'width':930,'height':695})
 t.on('pageerror',lambda e:print(e))
 t.add_init_script("""window.__TAURI__={core:{Channel:class {},invoke:async(n,a)=>{if(n=='pick')return 'D:/Кино/Бичлэг.mp4';a.progress.onmessage('2/5 туршилт');return 'D:/Кино/Бичлэг-mn.mp4'}}}""")
 t.goto(Path('commercial/ui/index.html').resolve().as_uri())
 assert t.evaluate("document.images[0].naturalWidth>0")
 assert t.locator('option').count()==21
 t.screenshot(path='screen.png')
 t.click('#file',timeout=2000);t.click('#start',timeout=2000)
 t.wait_for_function("document.getElementById('status').textContent.includes('Амжилттай')")
 print(t.inner_text('#status'),t.locator('option').count())
 for w in [640,930,1280]:
  t.set_viewport_size({'width':w,'height':620});assert t.evaluate("innerWidth>=document.body.scrollWidth");print(t.evaluate('[innerWidth,document.body.scrollWidth,document.body.scrollHeight]'))
