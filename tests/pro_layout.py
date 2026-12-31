from playwright.sync_api import sync_playwright
from pathlib import Path
from urllib.parse import urlsplit
import mimetypes
base=Path('frontend/dist').resolve()
def serve(route):
    rel=urlsplit(route.request.url).path.lstrip('/') or 'index.html'
    path=(base/rel).resolve()
    if path.is_relative_to(base) and path.is_file():
        route.fulfill(path=path,content_type='application/javascript' if rel.endswith('.js') else mimetypes.guess_type(rel)[0] or 'application/octet-stream')
    elif rel=='setup/status':route.fulfill(json={'ready':False,'components':[],'gpu':{}})
    elif rel=='journal' and route.request.method=='GET':route.fulfill(json=[])
    elif rel=='projects':route.fulfill(json={'projects':[]})
    elif rel=='url/fetches':route.fulfill(json={'fetches':[]})
    elif rel=='url/tool':route.fulfill(json={'installed':False,'updating':False})
    elif rel=='voices':route.fulfill(json={'voices':[]})
    elif rel=='settings/launch':route.fulfill(json={'defaults':dict(audio='dub',subs='translate',burn=False,detect_text=False,src_lang='auto',tgt_lang='mn',speaker_count=0,casting=False,casting_ref='',content_type='auto',vo_gain_db=0,tr_style='',tr_style_custom='',sub_blur=False,keep_orig=False,container='mp4',voice_src='clone',voice_slots_m=[],voice_slots_f=[]),'saved':True})
    elif rel=='engine/capabilities':route.fulfill(json={'selection':{},'device':'CPU','asr_label':'Whisper','asr_model':'small','voice_modes':[],'languages':['mn'],'components':[],'engines':[]})
    elif route.request.method in ['POST','PATCH','PUT']:route.fulfill(json={'ok':True})
    else:route.fulfill(status=404,json={'error':'preview'})
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge')
    page=b.new_page(viewport={'width':1366,'height':768})
    page.on('pageerror',lambda e: print(str(e)[:220]))
    page.route('**/*',serve)
    page.goto('http://127.0.0.1:8793/')
    page.wait_for_timeout(1800)
    print(page.locator('body').inner_text()[:460])
    for w in [1366,1024]:
        page.set_viewport_size({'width':w,'height':768})
        page.wait_for_timeout(300)
        page.screenshot(path=f'screen{w}.png')
        assert page.locator('header img').first.evaluate('x=>x.naturalWidth>0')
        assert page.evaluate('innerWidth>=document.documentElement.scrollWidth')
    assert page.get_by_text('Автомат дуу оруулалт',exact=True).first.is_visible()
    page.get_by_text('Гар тохиргоо',exact=True).first.click(timeout=5000)
    page.wait_for_timeout(450)
    page.screenshot(path='screen-manual.png')
    page.get_by_text('Автомат дуу оруулалт',exact=True).first.click(timeout=5000)
    assert page.locator('fieldset select option').count()>=21
    page.locator('fieldset select').first.select_option('ko')
    with page.expect_request('**/rainydub-pro/start?lang=ko&review=1&bed=0',timeout=5000):
        page.get_by_role('button',name='Видео сонгож дуу оруулах').click()
