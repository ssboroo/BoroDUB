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
