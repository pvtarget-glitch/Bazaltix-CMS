"""Interface switch and draft preservation."""
import json, os, pathlib, re, requests, shutil, subprocess, tempfile, time


src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    pw='test-only-password-123';base='http://127.0.0.1:19214'
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S','127.0.0.1:19214','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            time.sleep(.5);sess=requests.Session()
            r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
            r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
            def api(action,data=None,rid='',status=200):
                r=sess.post(base+'/admin?api='+action,headers=headers,json={'id':rid,'data':data or {}})
                assert r.status_code==status,(action,r.status_code,r.text);return r.json()
            def state():return sess.get(base+'/admin?api=state').json()
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pl:
                browser=pl.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),headless=True,args=['--no-sandbox','--no-proxy-server'])
                page=browser.new_page(viewport={'width':1540,'height':1000})
                page.set_default_timeout(16000)
                page.on('dialog',lambda dialog:dialog.accept('Моя студия') if dialog.type=='prompt' else dialog.accept())
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('response',lambda r:print('HTTP',r.status,r.url) if r.status>=400 and r.status!=428 else None)
                page.goto(base+'/admin')
                page.fill('main.login form input[name=password]',pw)
                page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()

                select=page.locator('[data-interface-mode]')
                assert select.input_value()=='advanced'
                select.select_option('simple')
                menu=page.locator('aside nav [data-view=diagnostics]')
                assert not menu.is_visible()
                page.click('#mode-tools button')
                assert menu.is_visible()
                page.reload()
                assert select.input_value()=='simple' and not menu.is_visible()
                page.locator('[data-action=edit]').first.click()
                page.wait_for_selector('.editor-grid.easy-edit')
                title=page.locator('.properties [data-field=title]').first
                title.fill('Проверка черновика')
                original=title.element_handle()
                for mode in ['developer','advanced','simple','developer']:
                    select.select_option(mode)
                    assert original.evaluate('(e)=>e.isConnected') and title.input_value()=='Проверка черновика'
                    assert bool(page.locator('.editor-grid.easy-edit').count())==(mode=='simple')
                    if mode=='developer':assert 'Ревизия' in page.inner_text('#mode-tools')
                if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/modes-2130.png')
                page.set_viewport_size({'width':360,'height':800})
                for mode in ['advanced','simple','developer']:
                    select.select_option(mode)
                    assert page.evaluate('document.documentElement.scrollWidth<=361'),mode
                assert not errors,errors
                print('All modes, hidden navigation, reload, active draft and mobile OK')
                browser.close()
        finally:
            proc.terminate();proc.wait()
