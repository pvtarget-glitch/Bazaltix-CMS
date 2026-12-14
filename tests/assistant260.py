"""Bazaltix CMS prepublication assistant test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19260';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19260','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(18000)
    page.on('dialog',lambda d:d.accept('Секция студии') if d.type=='prompt' else d.accept())
    def shot(name):
     if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/'+name+'-260.png')
    page.set_viewport_size(dict(width=1366,height=850))
    page.click('aside [data-view=readiness]')
    page.wait_for_selector('.launch-progress')
    assert page.locator('.launch-progress').get_attribute('max')=='10'
    shot('launch')
    page.click('aside [data-view=pages]')
    page.click('[data-work=homepage]')
    page.wait_for_selector('#preview')
    public=page.request.get(base).text()
    page.click('[data-tab=settings]')
    page.fill('[data-field=seo]','Заголовок владельца')
    page.fill('[data-field=description]','')
    page.click('[data-tab=blocks]')
    page.fill('.properties [data-field=title]','Ваш заголовок')
    page.fill('.properties [data-field=text]','Ремонтируем технику на дому. Объясняем стоимость до начала работ.')
    page.evaluate("()=>{editor.blocks[0].buttonHref='/missing-page';touch()}")
    page.click('[data-action=assistant]')
    page.wait_for_selector('.advice h3')
    notes=page.inner_text('.advice')
    print(notes[:550])
    assert 'Макет проверен' in notes and 'шаблона' in notes and '/missing-page' in notes
    assert 'Ремонтируем' in notes
    shot('assistant')
    page.locator('.advice-row').filter(has_text='шаблона').first.locator('button').click()
    assert page.evaluate('document.activeElement.dataset.field')=='title'
    page.click('[data-action=assistant]')
    page.click('dialog [data-fill]')
    assert page.input_value('[data-field=seo]')=='Заголовок владельца'
    assert page.input_value('[data-field=description]').startswith('Ремонтируем')
    page.fill('[data-field=seo]','')
    page.click('[data-action=fill-seo]')
    assert page.input_value('[data-field=seo]')
    page.set_viewport_size(dict(width=360,height=780))
    page.click('[data-action=assistant]')
    page.wait_for_selector('.advice h3')
    assert page.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1")
    page.locator('.advice-row').filter(has_text='/missing-page').first.locator('button').click()
    page.wait_for_selector('dialog input[name=label]')
    page.click('dialog .dismiss')
    assert page.request.get(base).text()==public
    result=page.evaluate("""async()=>{
      const d=builderDialog('Тест','');
      try {
        const html='<section data-edit-block="x"><div style="width:700px">Пример</div></section>';
        return await phoneAdvice(html,{blocks:[{id:'x'}]},d);
      } finally {d.close()}
    }""")
    assert result and result[0]['block']==0 and 'шире блока' in result[0]['message']
    assert not errors,errors
    print('Readiness, mobile measurement, unsaved copy, link focus, selective SEO and unchanged public page OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
