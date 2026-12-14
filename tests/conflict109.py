"""Optional Playwright + Chromium UI smoke test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright

src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19287';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19287','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_context(viewport={'width':1600,'height':1000}).new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    other=page.context.new_page()
    other.goto(base+'/admin')
    for tab in [page,other]:
     tab.locator('[data-action=edit]').first.click(timeout=7000)
     tab.frame_locator('#preview').locator('[data-edit-field=title]').first.wait_for(timeout=7000)
    for tab,value in [(page,'Изменения А'),(other,'Изменения Б')]:
     heading=tab.frame_locator('#preview').locator('[data-edit-field=title]').first
     heading.fill(value);heading.blur()
     tab.locator('[data-action=save]').click()
     if tab==page:tab.get_by_text('Черновик сохранён.').wait_for(timeout=7000)
    conflict=other.locator('dialog.page-conflict')
    conflict.wait_for(timeout=7000)
    assert 'Изменения Б' in conflict.locator('textarea').first.input_value()
    assert 'Изменения А' in conflict.locator('textarea').last.input_value()
    conflict.locator('[value=copy]').click()
    other.locator('[data-action=save]').click()
    other.get_by_text('Черновик сохранён.').wait_for(timeout=7000)
    rows=page.request.get(base+'/admin?compact=1&api=state').json()['pages']
    assert len(rows)==38 and rows[-1]['published'] is None
    assert 'Изменения А' in str(rows[0]['draft']) and 'Изменения Б' in str(rows[-1]['draft'])
    assert not errors,errors
    browser.close()
    print('Browser: conflict and separate draft saved in two tabs: OK')
  finally:proc.terminate();proc.wait()
