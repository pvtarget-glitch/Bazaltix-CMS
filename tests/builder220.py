"""Bazaltix CMS builder integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19220';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19220','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(7000)
    page.on('dialog',lambda dialog:dialog.accept())
    page.locator('aside nav [data-view=pages]').click()
    page.locator('[data-action=edit]').first.click()
    frame=page.frame_locator('#preview')
    frame.locator('.preview-controls').first.get_by_text('+ Секция').click()
    page.locator('[data-kind=columns]').click()
    h=frame.locator('.type-columns h3').first
    h.fill('Дизайн на заказ')
    h.blur()
    panel=page.locator('.properties')
    assert panel.locator('[data-item="0"] [data-field=title]').input_value()=='Дизайн на заказ'
    panel.locator('[data-build=down]').first.click()
    assert panel.locator('[data-item="1"] [data-field=title]').input_value()=='Дизайн на заказ'
    for label,values in [('Размеры и фон',dict(minHeight='360',maxBody='800',tileGap='16')),('На телефоне',dict(phonePad='8',phoneHeight='0',phoneTitle='24',phoneCols='1'))]:
     panel.get_by_text(label,exact=True).click()
     for key,val in values.items():panel.locator('[data-field='+key+']').select_option(val)
    page.locator('[data-build=points]').click()
    dialog=page.get_by_role('dialog',name='Снимки страницы')
    original=dialog.element_handle()
    for name in ['Проба '+str(i) for i in range(8)]+['До изменений']:
     dialog.locator('input').fill(name)
     dialog.locator('.primary').click()
     assert original.evaluate('d => d.isConnected && d.open')
     assert dialog.locator('[data-point="0"]').inner_text()=='Вернуть · '+name
    assert dialog.locator('[data-point]').count()==8
    assert 'Проба 0' not in dialog.inner_text()
    dialog.locator('.dismiss').click()
    title=panel.locator('[data-field=title]').first
    title.fill('Пробный заголовок')
    page.locator('[data-build=points]').click()
    dialog.get_by_role('button',name='Вернуть · До изменений').click()
    assert title.input_value()=='Выберите формат'
    page.locator('[data-action=edit-undo]').click()
    assert title.input_value()=='Пробный заголовок'
    page.locator('[data-action=edit-redo]').click()
    assert title.input_value()=='Выберите формат'
    page.set_viewport_size(dict(width=390,height=844))
    page.locator("[data-build=preview-panel]").click()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.evaluate("document.documentElement.scrollWidth")
    page.locator("[data-build=properties]").click()
    page.set_viewport_size(dict(width=1600,height=1000))
    page.locator('[data-build=view]').click()
    full=page.frame_locator('.builder-full iframe')
    full.locator('.type-columns.has-phonePad').wait_for()
    assert not full.locator('.preview-controls,.demo').count()
    page.locator('[data-size=mobile]').click()
    assert full.locator('.type-columns').evaluate('e=>getComputedStyle(e).padding')=='8px'
    page.locator('.builder-full .dismiss').click()
    for kind,selector,value in [('faq','summary','Можно ли изменить проект?'),('price','td','Замер')]:
     page.locator('[data-build=sections]').click()
     page.locator('[data-kind='+kind+']').click()
     el=frame.locator('.type-'+kind+' '+selector+'[data-edit-item="0"]').first
     el.fill(value);el.blur()
     assert panel.locator('[data-item="0"] [data-field=title]').input_value()==value
    page.locator('[data-action=publish]').click()
    proof=page.locator("dialog.step-proof")
    proof.or_(page.get_by_text("Страница опубликована.")).first.wait_for(timeout=15000)
    if proof.is_visible():
     proof.locator("[name=password]").fill("test-only-password-123")
     proof.get_by_role("button",name="Подтвердить").click()
    page.get_by_text('Страница опубликована.').wait_for()
    guest=browser.new_page()
    guest.set_default_timeout(5000)
    guest.goto(base+'/')
    for w in [1440,390,320]:
     guest.set_viewport_size(dict(width=w,height=810))
     el=guest.locator('.type-columns')
     assert 'Дизайн на заказ' in el.inner_text()
     assert el.evaluate('e=>getComputedStyle(e).minHeight')==('360px' if w>640 else '0px')
     assert el.locator('.tile-grid').evaluate('e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==(2 if w>640 else 1)
     assert guest.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert 'Можно ли изменить проект?' in guest.locator('.type-faq').first.inner_text()
    assert 'Замер' in guest.locator('.type-price').first.inner_text()
    assert not errors,errors
    print('Sections, inline edits, order, checkpoints, undo/redo, responsive preview and published data OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
