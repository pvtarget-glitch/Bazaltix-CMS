"""Bazaltix CMS workspace integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19250';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19250','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(18000)
    page.on('dialog',lambda d:d.accept('Секция студии') if d.type=='prompt' else d.accept())
    def shot(name):
     if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/'+name+'-250.png')
    def width(w):
     page.set_viewport_size(dict(width=w,height=900))
     assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),(w,page.evaluate('document.documentElement.scrollWidth'))
    page.wait_for_selector('#traffic-summary .crm-stats')
    width(1440)
    shot('overview')
    assert '<span' not in page.locator('aside nav').inner_text()
    page.click('[data-work=homepage]')
    page.locator('#preview').wait_for()
    page.click('[data-work=home]')
    page.wait_for_selector('#traffic-summary .crm-stats')
    assert page.locator('#page-results tbody tr').count()==37
    page.click('[data-work=tip]')
    assert page.locator('#panel-tip').is_visible()
    page.click('[data-work=tip]')
    page.click('[data-work=tree]')
    page.click('[data-work=theme]')
    assert page.locator('.admin-dark').count()==1
    page.reload()
    page.wait_for_selector('.admin-dark .page-tree summary')
    page.wait_for_selector('#traffic-summary .crm-stats')
    page.fill('#page-query','stiralnye-mashiny')
    assert 0<page.locator('#page-results tbody tr').count()<37
    page.locator('.page-browser').evaluate('e=>e.scrollIntoView({block:"start"})')
    shot('tree')
    page.click('[data-work=clear]')
    page.click('[data-work=status][data-key=draft]')
    assert page.locator('#page-results tbody tr').count()==0
    page.click('[data-work=clear]')
    for w in [1024,720,390,320]:width(w)
    page.evaluate('window.scrollTo(0,0)')
    shot('mobile')
    page.click('[data-work=nav]')
    assert page.locator('aside nav.expanded').count()
    page.click('aside [data-view=media]')
    page.locator('[data-pick]').first.wait_for()
    width(390)
    print('Overview, quick filters, query, tree, persisted dark theme, compact and expanded navigation OK')
    width(1440)
    def approve():
     proof=page.locator('dialog.step-proof')
     page.wait_for_function('()=>!busy||!!document.querySelector("dialog.step-proof")')
     if proof.is_visible():
      proof.locator('[name=password]').fill('test-only-password-123')
      proof.get_by_role('button',name='Подтвердить').click()
     page.wait_for_function('()=>!busy')
    def batch(op,name):
     page.click('[data-selection='+op+']')
     page.fill('dialog form input',name)
     page.click('dialog form .primary')
     approve()
     page.locator('[data-pick]').first.wait_for()
    files=sorted((src/'public/uploads').glob('*.webp'))[:2]
    page.set_input_files('#media-file',[str(x) for x in files])
    page.fill('#upload-folder','Фотографии')
    page.click('[data-action=upload]')
    approve()
    page.wait_for_selector('[data-folder-name="Фотографии"]')
    assert page.locator('[data-pick]').count()==2
    urls=page.locator('.media-grid img').evaluate_all('els=>els.map(e=>e.src)')
    page.click('[data-selection=all]')
    batch('move','Объекты')
    page.wait_for_selector('[data-folder-name="Объекты"]')
    assert page.locator('[data-pick]').count()==2
    page.click('[data-selection=all]')
    batch('rename','Проект')
    assert page.locator('.media-title').first.input_value()=='Проект 01'
    assert page.locator('.media-title').last.input_value()=='Проект 02'
    assert urls==page.locator('.media-grid img').evaluate_all('els=>els.map(e=>e.src)')
    page.click('[data-folder-name=""]')
    page.locator('[data-pick]').first.check()
    page.locator('[data-pick]').nth(1).check()
    shot('media')
    assert not errors,errors
    print('Two uploads, folder, batch move and rename, preserved image paths OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
