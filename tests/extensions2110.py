"""Extension package, themes and tablet preview integration."""
import json, os, pathlib, re, requests, shutil, subprocess, tempfile, time


src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    pw='test-only-password-123';base='http://127.0.0.1:19211'
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S','127.0.0.1:19211','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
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
                def shot(target,name):
                    if 'SHOTS' in os.environ:target.screenshot(path=os.environ['SHOTS']+'/'+name+'-2132.png')
                def manage(selector):
                    page.click(selector)
                    page.fill('dialog input[name=password]',pw)
                    page.click('dialog button.primary')
                    page.wait_for_function('()=>!busy')
                page.goto(base+'/admin')
                page.fill('main.login form input[name=password]',pw)
                page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
                page.click('aside nav [data-view=settings]')
                page.click('#extensions summary')
                manage('[data-action=extension-example]')
                assert page.locator('[data-action=extension-toggle]').count()==1,(errors,page.locator('body').inner_text()[:750])
                data=json.loads((root/'examples/extensions/directory.json').read_text())
                data.update(id='x-process',name='Лента проекта',layout='timeline')
                page.set_input_files('#extension-file',{'name':'project.json','mimeType':'application/json','buffer':json.dumps(data,ensure_ascii=False).encode()})
                manage('[data-kind=extension]')
                assert len(state()['extensions'])==2
                with page.expect_download() as out:page.click('[data-export-block=x-process]')
                exported=json.loads(pathlib.Path(out.value.path()).read_text())
                assert exported['id']=='x-process'
                exported.update(layout='specs',minCms='2.13.2',version='1.1.0',linkLabel='Открыть')
                page.set_input_files('#extension-file',{'name':'upgrade.json','mimeType':'application/json','buffer':json.dumps(exported).encode()})
                manage('[data-kind=extension]')
                assert state()['extensions'][1]['manifest']['layout']=='specs'
                assert len(state()['extensions'])==2
                print('Export and same-ID package upgrade OK')
                page.select_option('#bundled-block','x-team')
                manage('[data-action=extension-example]')
                assert state()['extensions'][-1]['manifest']['layout']=='team'
                shot(page.locator('#extensions'),'extensions')
                print('One-click example and custom package import OK')
                page.click('[data-studio]')
                studio=page.locator('.studio')
                studio.locator('[data-stage="2"]').click()
                studio.locator('[data-device=tablet]').click()
                studio.locator('[data-field=tabletColumns]').select_option('two')
                studio.locator('[data-field=tabletSpacing]').select_option('airy')
                frame=page.frame_locator('.studio iframe')
                frame.locator('.site.tabletColumns-two.tabletSpacing-airy').wait_for()
                assert frame.locator('body').evaluate('e=>e.ownerDocument.defaultView.innerWidth')==768
                shot(page,'tablet')
                studio.locator('[data-stage="3"]').click()
                studio.locator('[data-next]').click()
                page.click('[data-action=theme-save-custom]')
                with page.expect_download() as dl:page.click('[data-action=theme-download]')
                theme=pathlib.Path(tmp)/'theme.json'
                dl.value.save_as(theme)
                exported=json.loads(theme.read_text())
                assert exported['design']['tabletColumns']=='two' and 'phone' not in exported['design']
                page.set_input_files('#theme-file',theme)
                page.click('[data-kind=theme]')
                page.wait_for_function('()=>state.designThemes.length===2')
                assert state()['designThemes'][1]['design']==exported['design']
                page.click('[data-action=save-settings]')
                page.wait_for_function('()=>state.settings.tabletColumns==="two"')
                print('Tablet, theme export/import and settings OK')
                page.click('aside nav [data-view=pages]')
                page.locator('[data-action=edit]').first.click()
                page.select_option('#new-type','x-directory')
                page.click('[data-action=add-block]')
                page.wait_for_function('()=>editor.blocks[active].type==="x-directory"')
                page.locator('.section-looks').first.evaluate('e=>e.closest("details").open=true')
                page.locator('[data-action=section-look]').nth(1).click()
                assert page.evaluate('editor.blocks[active].bg')=='soft'
                page.click('[data-action=publish]')
                page.wait_for_function('()=>!busy && !dirty')
                guest=browser.new_page(viewport={'width':768,'height':960})
                guest.goto(base)
                directory=guest.locator('.ext-directory')
                directory.wait_for(timeout=7000)
                assert directory.locator('article').count()==3
                assert directory.evaluate('e=>getComputedStyle(e).gridTemplateColumns.split(" ").length')==2
                directory.locator('select').select_option('desc')
                assert directory.locator('article h3').first.inner_text()=='Установка'
                directory.locator('select').select_option('')
                assert directory.locator('article h3').first.inner_text()=='Диагностика'
                shot(guest.locator('.type-x-directory'),'directory')
                directory.locator('input').fill('устАнов')
                assert directory.locator('article:visible').count()==1
                print('Custom block, section style, publishing and filtering OK')
                page.click('aside nav [data-view=settings]')
                page.click('#extensions summary')
                manage('[data-action=extension-toggle][data-id=x-directory]')
                guest.reload()
                assert guest.locator('.ext-plain article').count()==3
                manage('[data-action=extension-toggle][data-id=x-directory]')
                guest.reload()
                assert guest.locator('.ext-directory article').count()==3
                manage('[data-action=extension-remove][data-id=x-directory]')
                guest.reload()
                assert guest.locator('.ext-plain article').count()==3
                page.reload()
                page.click('aside nav [data-view=pages]')
                page.locator('[data-action=edit]').first.click()
                page.locator('.block-select').last.click()
                assert page.locator('.properties .item-editor').count()==3
                assert not page.locator('#new-type option[value=x-directory]').count()
                assert not errors,errors
                print('Disable, re-enable and removal preserve page content OK')
                browser.close()
        finally:
            proc.terminate();proc.wait()
