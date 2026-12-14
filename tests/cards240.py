"""Bazaltix CMS canvas integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19241';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19241','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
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
    f.locator('.preview-controls').first.get_by_text('+ Секция').click()
    page.click('[data-kind=columns]')
    tile=f.locator('.type-columns .tile').first
    tile.get_by_text('+ Ссылка').click()
    page.fill('dialog input[name=href]','/kontakty')
    page.click('dialog .primary')
    tile.locator('.more').wait_for()
    tile.get_by_text('+ Фото').click()
    page.locator('dialog input[type=file]').set_input_files(str(next((src/'public/uploads').glob('*.webp'))))
    page.wait_for_function('()=>!!document.querySelector("dialog.step-proof") || !document.querySelector("dialog input[type=file]").disabled')
    proof=page.locator('dialog.step-proof')
    if proof.is_visible():
     proof.locator('[name=password]').fill('test-only-password-123')
     proof.get_by_role('button',name='Подтвердить').click()
    page.locator('dialog [data-media-i][aria-pressed=true]').wait_for()
    page.fill('dialog form input','Картинка')
    page.click('dialog form .primary')
    tile.locator('img[alt=Картинка]').wait_for()
    page.click('[data-canvas=undo]')
    tile.get_by_text('+ Фото').wait_for()
    page.click('[data-canvas=wide]')
    page.click('[data-action=edit-redo]')
    tile.locator('img[alt=Картинка]').wait_for()
    page.set_viewport_size(dict(width=390,height=844))
    page.click('[data-canvas=wide]')
    assert page.locator('.canvas-wide').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    page.click('[data-canvas=save]')
    page.get_by_text('Черновик сохранён.',exact=True).wait_for(state='attached')
    assert not errors,errors
    print('Local card link, real upload, undo, redo, narrow editor and draft save OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
