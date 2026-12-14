"""Bazaltix CMS canvas integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19240';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19240','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(25000)
    page.on('dialog',lambda d:d.accept('Секция студии') if d.type=='prompt' else d.accept())
    page.locator('aside nav [data-view=pages]').click()
    page.locator('[data-action=edit]').first.click()
    page.click('[data-canvas=wide]')
    f=page.frame_locator('#preview')
    hero=f.locator('.type-hero').first
    h=hero.locator('h1')
    h.fill('Ремонт стиральных машин')
    h.press('Control+Home')
    for _ in range(6):h.press('Shift+ArrowRight')
    if os.environ.get("CANVAS_SHOTS"):
     f.locator(".canvas-format").wait_for()
     page.screenshot(path=os.environ["CANVAS_SHOTS"]+"/canvas-240.png")
    f.locator('[data-bit="1"]').click()
    h.locator('strong').wait_for()
    assert h.locator('strong').inner_text()=='Ремонт'
    page.click('[data-canvas=wide]')
    side=page.locator('.properties [data-field=title]').first
    side.fill('Выезд · Ремонт стиральных машин')
    f.locator('h1',has_text='Выезд').wait_for()
    assert h.inner_text()=='Выезд · Ремонт стиральных машин'
    page.click('[data-canvas=wide]')
    h.locator('strong').wait_for()
    print('Formatting and shifted selection OK')
    hero.locator('.cta').click()
    page.fill('dialog input[name=label]','Контакты')
    page.fill('dialog input[name=href]','/kontakty')
    page.click('dialog button.primary')
    hero.locator('a[href="/kontakty"]').wait_for()
    hero.locator('.visual').click()
    page.locator('[data-media-i]').first.click()
    page.fill('dialog form input','Выбранное фото')
    page.click('dialog button.primary')
    hero.locator('img[alt="Выбранное фото"]').wait_for()
    print('Link and photo OK')
    handle=hero.locator('.canvas-pad.Bottom')
    handle.scroll_into_view_if_needed()
    box=handle.bounding_box()
    before=hero.evaluate('e=>parseInt(getComputedStyle(e).paddingBottom)')
    page.mouse.move(box['x']+8,box['y']+7)
    page.mouse.down()
    page.mouse.move(box['x']+8,box['y']+27,steps=6)
    page.mouse.up()
    assert hero.evaluate('e=>parseInt(getComputedStyle(e).paddingBottom)')==before+20
    handle.press('ArrowUp')
    pad=hero.evaluate('e=>getComputedStyle(e).paddingBottom')
    bars=f.locator('.preview-controls')
    bars.first.get_by_text('Стиль и копия').click()
    page.click('[data-op=copy]')
    bars.nth(1).get_by_text('Стиль и копия').click()
    page.click('[data-op=paste]')
    f.locator('.has-padBottom').nth(1).wait_for()
    assert f.locator('.has-padBottom').nth(1).evaluate('e=>getComputedStyle(e).paddingBottom')==pad
    bars.first.get_by_text('Стиль и копия').click()
    page.click('[data-op=save]')
    proof=page.locator('dialog.step-proof')
    def confirm_step(text):
     proof.or_(page.get_by_text(text,exact=True)).first.wait_for()
     if proof.is_visible():
      proof.locator('[name=password]').fill('test-only-password-123')
      proof.get_by_role('button',name='Подтвердить').click()
     page.get_by_text(text,exact=True).wait_for(state='attached')
    page.wait_for_function('()=>!busy||!!document.querySelector("dialog.step-proof")')
    if proof.is_visible():
     proof.locator('[name=password]').fill('test-only-password-123')
     proof.get_by_role('button',name='Подтвердить').click()
    page.wait_for_function('()=>!busy')
    page.click('[data-canvas=library]')
    page.locator('[data-insert]').filter(has_text='Секция студии').click()
    f.locator('.type-hero').nth(1).wait_for()
    print('Spacing, style and section library OK')
    page.click('[data-canvas=wide]')
    page.click('[data-action=publish]')
    confirm_step('Страница опубликована.')
    guest=browser.new_page()
    guest.goto(base+'/')
    assert guest.locator('.type-hero').count()==2
    assert guest.locator('h1 strong').inner_text()=='Ремонт'
    assert guest.locator('a.cta[href="/kontakty"]').count()==2
    assert guest.locator('img[alt="Выбранное фото"]').count()==2
    assert not guest.locator('.canvas-pad,.canvas-format,.preview-controls').count()
    assert not errors,errors
    print('Published independent copies OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
