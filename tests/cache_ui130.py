"""Optional Playwright + Chromium UI smoke test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright

src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19294';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19294','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_context(viewport={'width':1600,'height':1000}).new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.set_default_timeout(9000)
    guest=browser.new_page()
    assert guest.goto(base).headers['x-service-cache']=='MISS'
    assert guest.reload().headers['x-service-cache']=='HIT'
    page.locator('aside [data-view=diagnostics]').click()
    panel=page.locator('#cache-panel')
    panel.wait_for()
    assert '50.0%' in panel.inner_text()
    for w in [1366,390]:
     page.set_viewport_size(dict(width=w,height=810))
     page.wait_for_timeout(180)
     assert panel.evaluate('(el)=>el.scrollWidth<=el.clientWidth+1')
    for operation,mode in [('disable','BYPASS'),('enable','MISS'),('clear','MISS')]:
     with page.expect_response(lambda r:'api=cache-control' in r.url) as reply:
      panel.locator('[data-operation='+operation+']').click()
     assert reply.value.ok
     page.wait_for_function('() => !busy')
     assert guest.reload().headers['x-service-cache']==mode
    assert not errors,errors
    print('Cache controls: statistics, disable/enable/clear, desktop and mobile OK')
    browser.close()
  finally:proc.terminate();proc.wait()
