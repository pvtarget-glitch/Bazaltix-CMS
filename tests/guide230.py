"""Bazaltix CMS studio integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19231';code=subprocess.check_output(["php","setup.php","--web"],cwd=root,env=env).decode().split()[-1]
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19231','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    engine=os.getenv('TEST_BROWSER','chromium')
    browser=p[engine].launch(executable_path=os.getenv('CHROMIUM_PATH') if engine=='chromium' else None)
    page=browser.new_page(viewport=dict(width=390,height=844))
    page.set_default_timeout(12000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(base+'/admin')
    assert page.request.get(base+'/admin?bazaltix-icon=1').headers['content-type'].startswith('image/svg+xml')
    assert page.locator('#guide-toggle').input_value()=='Показать всю форму'
    assert page.locator('progress').is_visible()
    if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/setup-2132.png',full_page=True)
    page.select_option('[name=content]','demo')
    page.click('.guide-nav input:last-child')
    assert page.locator('[name=token]').is_visible()
    page.click('.guide-nav input:first-child')
    page.select_option('[name=content]','industry')
    page.select_option('[name=industry]','furniture')
    page.click('.guide-nav input:last-child')
    page.fill('[name=name]','Столярная мастерская')
    assert not page.locator('[name=token]').is_visible()
    assert not page.locator('[name=profile]').is_visible()
    page.click('.guide-nav input:last-child')
    assert 'Столярная мастерская' in page.inner_text('.setup-guide')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    page.fill('[name=token]','b'*32)
    page.fill('[name=password]','я'*37)
    assert not page.locator('[name=password]').evaluate('p=>p.checkValidity()')
    page.fill('[name=password]','я'*6)
    assert page.locator('[name=password]').evaluate('p=>p.checkValidity()')
    page.click('.setup-reveal')
    assert page.locator('[name=password]').get_attribute('type')=='text'
    page.click('.login button.primary')
    page.wait_for_selector('[role=alert]')
    assert 'Неверный код' in page.inner_text('[role=alert]')
    assert 'Столярная мастерская' in page.inner_text('.setup-guide')
    assert not page.input_value('[name=token]') and not page.input_value('[name=password]')
    page.fill('[name=token]',code)
    page.fill('[name=password]','temp-password-230-demo')
    page.click('.login button.primary')
    page.wait_for_selector('nav [data-view=pages]',state='attached')
    assert not errors,errors
    print('Mobile installation wizard, demo, back, industry and owner setup OK')
    fresh=browser.new_page(viewport=dict(width=1120,height=740))
    fresh.goto(base+'/admin')
    if 'SHOTS' in os.environ:fresh.screenshot(path=os.environ['SHOTS']+'/login-2132.png')
    browser.close()
  finally:
   proc.terminate();proc.wait()
