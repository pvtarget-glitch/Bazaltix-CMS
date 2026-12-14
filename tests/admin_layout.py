"""Exercise real admin JS/CSS in Chromium; standalone mode uses a synthetic API fixture."""
import json, os, pathlib, shutil, subprocess
from playwright.sync_api import sync_playwright


def check_layout(page):
    nav = page.locator('aside nav')
    for width, height in [(1600, 900), (1366, 768), (1024, 600), (800, 420), (1024, 330), (390, 844), (320, 568)]:
        page.set_viewport_size({'width': width, 'height': height})
        nav.locator('[data-view=categories]').click()
        cards = page.locator('.kit-grid .kit-card')
        cards.first.wait_for(timeout=3000);assert cards.count() == 8
        # All images/actions must be entirely within the card, not merely clipped.
        info = cards.evaluate_all('''cards => cards.map(c => {
            const r=c.getBoundingClientRect(), a=c.querySelector('button,small'), ar=a.getBoundingClientRect(), im=c.querySelector('img').getBoundingClientRect();
            return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,al:ar.left,ar:ar.right,at:ar.top,ab:ar.bottom,ah:ar.height,aw:ar.width,sw:a.scrollWidth,cw:a.clientWidth,il:im.left,ir:im.right,button:a.tagName==='BUTTON'};
        })''')
        assert page.locator('.kit-grid').evaluate('(g) => g.scrollWidth <= g.clientWidth+1'), (width,height,'kit grid overflow')
        for c in info:
            assert c['al'] >= c['left']+8 and c['ar'] <= c['right']-8 and c['ab'] <= c['bottom']-8, (width,height,c)
            assert c['il'] >= c['left']+8 and c['ir'] <= c['right']-8, (width,height,c)
            assert c['sw'] <= c['cw']+1 and c['ah'] >= 44, (width,height,c)
        for a in info:
            for b in info:
                if abs(a['top']-b['top']) < 1:
                    assert abs(a['ab']-b['ab']) < 1, (width,height,a,b)
                    if a['button'] and b['button']:
                        assert abs(a['at']-b['at']) < 1 and abs(a['ah']-b['ah']) < 1, (width,height,a,b)
        if width > 720:
            scroller = page.locator('aside' if height <= 380 else 'aside nav')
            scroller.evaluate('(e) => e.scrollTop=0')
            assert scroller.evaluate('(e) => e.scrollHeight > e.clientHeight'), (width,height,'missing scroll area')
            box = scroller.bounding_box()
            page.mouse.move(box['x']+box['width']/2, box['y']+box['height']/2)
            page.mouse.wheel(0, 2000)
            page.wait_for_function('e => e.scrollTop > 0', arg=scroller.element_handle())
            # Scroll to the end of the actual list with the wheel; ensure footer and last item are reachable.
            page.wait_for_function('e => e.scrollTop+e.clientHeight>=e.scrollHeight-2', arg=scroller.element_handle())
            last = nav.locator('[data-view=help]')
            assert last.bounding_box()['y'] >= -1 and last.bounding_box()['y']+last.bounding_box()['height'] <= height+1
            assert page.locator('.side-bottom button').bounding_box()['y']+page.locator('.side-bottom button').bounding_box()['height'] <= height+1
            prior = scroller.evaluate('(e)=>e.scrollTop')
            last.click()
            assert page.locator('main h1').inner_text() == 'Справка'
            assert abs(scroller.evaluate('(e)=>e.scrollTop')-prior)<=2, (width,height,'sidebar scroll lost on render')
            assert last.evaluate('(e)=>document.activeElement===e'), 'keyboard focus lost'
        else:
            nav.locator('[data-view=help]').click()
            assert page.locator('main h1').inner_text() == 'Справка'
        print(f'Admin layout {width}x{height}: OK', flush=True)
    page.set_viewport_size({'width':1600,'height':1000})
    print('Browser admin sidebar scroll, focus, responsive kits and equal buttons: OK',flush=True)


if __name__ == '__main__':
    src=pathlib.Path(__file__).resolve().parents[1]
    state=json.loads(subprocess.check_output(['php','-r','require "core.php"; echo j(upgradeState(blankSite()));'],cwd=src))
    state['storageMode']='sqlite'
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
        page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content('<html lang="ru"><head><meta charset="utf-8"><meta name="csrf-token" content="synthetic"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body><div id="app"></div></body></html>')
        page.add_style_tag(path=src/'public/assets/admin.css')
        page.evaluate("state => {window.fetch = async (url) => {if (!url.includes('api=state')) throw new Error('Unexpected fixture request'); return {ok:true,json:async()=>state};};}",state)
        page.add_script_tag(path=src/'public/assets/admin.js')
        page.locator('aside nav').wait_for()
        check_layout(page);assert not errors,errors;browser.close()
