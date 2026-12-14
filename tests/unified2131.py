"""Bazaltix CMS canvas integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19231';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19231','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(9500)
    page.on('dialog',lambda d:d.accept('Секция студии') if d.type=='prompt' else d.accept())
    page.locator('aside nav [data-view=pages]').click()
    page.locator('[data-action=edit]').first.click()

    assert 'Bazaltix CMS' in page.title()
    page.locator('.properties [data-field=title]').first.fill('Черновик без публикации')
    page.click('[data-property=size]')
    page.wait_for_selector('.size-panel')
    page.click('dialog .dismiss')
    f=page.frame_locator('#preview')
    f.locator('[data-site-part=header]').click()
    studio=page.frame_locator('dialog.studio iframe')
    studio.get_by_text('Черновик без публикации',exact=True).first.wait_for()
    studio.locator('[data-site-text=name]').first.fill('Мастерская')
    assert page.input_value('.studio-form [data-field=name]')=='Мастерская'
    page.click('dialog [data-jump=footer]')
    page.wait_for_selector('dialog.studio iframe:not([inert])')
    foot=studio.locator('[data-site-text=footerNote]')
    foot.fill('Текст в подвале')
    assert page.input_value('.studio-form [data-field=footerNote]')=='Текст в подвале'
    if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/studio-2131.png')
    page.click('[data-save-site]')
    page.wait_for_function('()=>!!document.querySelector("dialog.step-proof") || !document.querySelector("dialog.studio") || document.querySelector("[data-site-result]").textContent')
    if page.locator('dialog.step-proof').is_visible():
     page.fill('dialog.step-proof [name=password]','test-only-password-123')
     page.click('dialog.step-proof button.primary')
    if page.locator('[data-site-result]').count() and page.locator('[data-site-result]').all_text_contents() not in ([],['']):raise AssertionError(page.locator('[data-site-result]').all_text_contents())
    page.wait_for_selector('dialog.studio',state='detached')
    f.get_by_text('Текст в подвале',exact=True).first.wait_for()
    assert page.locator('.properties [data-field=title]').first.input_value()=='Черновик без публикации'
    guest=browser.new_page()
    guest.goto(base)
    html=guest.content()
    assert 'Мастерская' in html and 'Текст в подвале' in html and 'Черновик без публикации' not in html
    print('Global design saved independently of local draft OK')
    page.click('[data-canvas=wide]')
    f.locator('.preview-controls').first.get_by_text('+ Секция').click()
    page.click('[data-kind=columns]')
    tiles=f.locator('.type-columns [data-local-tile]')
    tiles.nth(1).wait_for()
    old=page.evaluate('JSON.stringify(editor.blocks[active].items)')
    tiles.first.locator('[data-tile-grip]').drag_to(tiles.nth(1))
    page.wait_for_function('old=>JSON.stringify(editor.blocks[active].items)!==old',arg=old)
    page.click('[data-canvas=undo]')
    assert page.evaluate('JSON.stringify(editor.blocks[active].items)')==old
    page.click('[data-canvas=wide]')
    page.locator('.properties [data-item-grip]').first.press('ArrowDown')
    assert page.evaluate('JSON.stringify(editor.blocks[active].items)')!=old
    page.click('[data-action=edit-undo]')
    assert page.evaluate('JSON.stringify(editor.blocks[active].items)')==old
    page.set_viewport_size({'width':360,'height':800})
    assert page.evaluate('document.documentElement.scrollWidth<=361')
    page.click('.property-tools summary')
    page.click('[data-property=footer]')
    page.wait_for_selector('dialog.studio')
    assert page.evaluate('document.documentElement.scrollWidth<=361')
    assert not errors,errors
    print('Tile drag, keyboard reorder, undo, mobile and no script errors OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
