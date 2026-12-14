"""Bazaltix CMS studio integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19230';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19230','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(14000)
    page.on('dialog',lambda dialog:dialog.accept())
    page.locator('aside nav [data-view=settings]').click()
    page.click('[data-studio]')
    dialog=page.locator('.studio')
    dialog.locator('[data-field=name]').fill('Студия света')
    dialog.locator('[data-next]').click()
    assert dialog.locator("[data-palette] span").first.evaluate("e=>e.offsetWidth>20 && getComputedStyle(e).backgroundImage!=='none'")
    dialog.locator('[data-palette="5"]').click()
    for k,v in dict(fontPair='editorial',cardLook='lift',photoLook='frame',buttonShape='pill').items():
     dialog.locator('[data-field='+k+']').select_option(v)
    frame=page.frame_locator('.studio iframe')
    frame.locator('.site.cardLook-lift.autoInk-on').wait_for()
    assert 'Студия света' in frame.locator('.brand').inner_text()
    if 'STUDIO_SHOTS' in os.environ:page.screenshot(path=os.environ['STUDIO_SHOTS']+'/design-230.png')
    dialog.locator('[data-next]').click()
    dialog.locator('[data-slot=headerOrder][data-i="1"][data-d="-1"]').click()
    dialog.locator('[data-slot=footerOrder][data-i="0"][data-d="1"]').click()
    dialog.locator('[data-device=mobile]').click()
    page.set_viewport_size(dict(width=390,height=844))
    assert dialog.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    page.set_viewport_size(dict(width=1600,height=1000))
    dialog.locator('[data-next]').click()
    dialog.locator('[data-next]').click()
    guest=browser.new_page()
    guest.goto(base+'/')
    assert not guest.locator('.site.cardLook-lift').count()
    page.click('[data-action=save-settings]')
    page.get_by_text('Настройки сохранены.',exact=True).wait_for()
    guest.reload()
    assert guest.locator('.site.fontPair-editorial.cardLook-lift.photoLook-frame.autoInk-on').count()==1
    assert guest.locator('.brand-mark').evaluate('e=>getComputedStyle(e).color')=='rgb(0, 0, 0)'
    assert guest.locator('.top-inner').evaluate('e=>e.firstElementChild.className')=='mobile-menu-toggle'
    page.locator('aside nav [data-view=pages]').click()
    page.click('[data-page-wizard]')
    page.select_option('.page-steps select',index=1)
    page.fill('.page-steps input[maxlength="90"]','studio-example')
    page.click('.page-steps .primary')
    page.locator('.easy-edit').wait_for()
    assert page.locator('#outline .outline-row').count()==4
    page.click('[data-mode="1"]')
    assert page.locator('[data-field=minHeight]').count()==1
    page.click('[data-action=save]')
    page.get_by_text('Черновик сохранён.',exact=True).wait_for()
    assert guest.request.get(base+'/studio-example').status==404
    assert not errors,errors
    print('Studio, preview, contrast, mobile width, order, save, page plan, editor modes and unpublished draft OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
