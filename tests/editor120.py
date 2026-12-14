"""Optional Playwright + Chromium UI smoke test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright

src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19288';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19288','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_context(viewport={'width':1600,'height':1000}).new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.set_default_timeout(10000)
    page.on('dialog',lambda dialog:dialog.accept())
    def action(name):return page.locator('[data-action="'+name+'"]').first
    def tab(name):page.locator('[data-tab='+name+']').click()
    def data():return page.request.get(base+'/admin?compact=1&api=state').json()['pages'][0]
    def local():return page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('service-cms:page:')).length")
    def status(text):page.locator('#save-status').filter(has_text=text).wait_for()
    def prop():return page.locator('.properties [data-field=title]').first
    action('edit').click()
    old=data()
    title=prop().input_value()
    prop().fill('Заголовок 120')
    status('Копия в браузере')
    assert local()==1 and 'Заголовок 120' not in page.evaluate('JSON.stringify(localStorage)')
    page.keyboard.press('Control+z')
    assert prop().input_value()==title and not local()
    page.keyboard.press('Control+Shift+z')
    assert prop().input_value()=='Заголовок 120'
    action('edit-undo').click()
    page.keyboard.press('Control+y')
    status('На сервере')
    assert not local()
    current=data()
    assert current['draft']['blocks'][0]['title']=='Заголовок 120' and current['published']==old['published']
    print('Autosave, encrypted snapshot, Ctrl+Z/Y/Shift+Z and draft isolation OK',flush=True)
    tab('settings')
    name=page.locator('[data-scope=page] [data-field=title]')
    name.fill('Другие правки')
    tab('history')
    action('compare-version').click()
    assert 'Заголовок 120' in page.locator('#version-detail').inner_text()
    action('restore-block').click()
    assert prop().input_value()==title
    tab('settings')
    assert name.input_value()=='Другие правки'
    action('save').click()
    page.get_by_text('Черновик сохранён.',exact=True).wait_for()
    assert data()['draft']['title']=='Другие правки'
    print('Revision comparison, selective restoration, other changes preserved OK',flush=True)
    page.context.set_offline(True)
    status('Нет связи')
    name.fill('После сбоя')
    status('Копия в браузере')
    assert local()==1
    ctx=page.context
    page.close()
    ctx.set_offline(False)
    page=ctx.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('dialog',lambda d:d.accept())
    page.set_default_timeout(10000)
    page.goto(base+'/admin')
    action('recover-draft').click()
    name=page.locator('[data-scope=page] [data-field=title]')
    assert name.input_value()=='После сбоя'
    status('Восстановлено')
    action('save').click()
    status('На сервере')
    assert not local() and data()['draft']['title']=='После сбоя'
    print('Offline tab loss, recovery and cleanup OK',flush=True)
    page.locator('aside [data-view=pages]').click()
    action('new-page').click()
    name.fill('Локальный черновик')
    status('Копия в браузере')
    page.reload()
    action('recover-draft').click()
    assert name.input_value()=='Локальный черновик'
    page.locator('[data-scope=page] [data-field=slug]').fill('draft-120')
    action('save').click()
    status('На сервере')
    assert not local()
    print('New unsaved page recovered OK',flush=True)
    # Schedule immediately after a network transition, then verify the strict policy.
    policy=root/'storage/security-policy.json'
    policy.write_text('{"idle":30,"absolute":12,"profile":"strict"}')
    policy.chmod(0o600)
    ctx.set_offline(True)
    status('Нет связи')
    name.fill('Строгий профиль')
    status('Копия в браузере')
    ctx.set_offline(False)
    status('Требуется подтверждение')
    assert not page.locator('dialog.step-proof').count() and local()==1
    action('save').click()
    proof=page.locator('dialog.step-proof')
    proof.locator('[name=password]').fill('test-only-password-123')
    proof.get_by_role('button',name='Подтвердить').click()
    page.wait_for_function('() => !dirty && !busy')
    assert not local()
    print('Strict policy pauses background saves until manual confirmation OK',flush=True)
    policy.unlink()
    ctx.set_offline(True)
    status('Нет связи')
    name.fill('Повторная отправка')
    status('Копия в браузере')
    ctx.set_offline(False)
    page.wait_for_function('() => !dirty && !editing.pending')
    assert not local()
    saved=page.request.get(base+'/admin?compact=1&api=state').json()['pages'][-1]
    assert saved['draft']['title']=='Повторная отправка' and saved['published'] is None
    print('Reconnect saves draft without publishing OK',flush=True)
    assert not errors,errors
    browser.close()
  finally:proc.terminate();proc.wait()
