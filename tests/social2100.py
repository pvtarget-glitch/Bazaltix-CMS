"""Social metadata and editable previews on a temporary site."""
import json, os, pathlib, re, requests, shutil, subprocess, tempfile, time


src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    pw='test-only-password-123';base='http://127.0.0.1:19210'
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S','127.0.0.1:19210','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            time.sleep(.5);sess=requests.Session()
            r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
            r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
            def api(action,data=None,rid='',status=200):
                r=sess.post(base+'/admin?api='+action,headers=headers,json={'id':rid,'data':data or {}})
                assert r.status_code==status,(action,r.status_code,r.text);return r.json()
            def state():return sess.get(base+'/admin?api=state').json()
            from playwright.sync_api import sync_playwright
            d=state()
            x=d['settings']
            x.update({'name':'Сервис на дому','phone':'+79991234567','provider':'Тест','status':'самозанятый','city':'Тест','hours':'Тест','address':'Тест','terms':'Тест','privacy':'Тест','baseUrl':'https://example.test','live':True,'demoReview':'ПРОВЕРЕНО'})
            api('settings',x)
            with sync_playwright() as pwright:
                browser=pwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),headless=True,args=['--no-sandbox','--no-proxy-server'])
                page=browser.new_page(viewport={'width':1440,'height':1000})
                page.set_default_timeout(12000)
                errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(base+'/admin')
                page.fill('main.login form input[name=password]',pw)
                page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
                page.click('aside nav [data-view=pages]')
                page.locator('[data-action=edit]').first.click()
                page.click('[data-tab=settings]')
                page.wait_for_selector('#seo-samples')
                pid=page.evaluate('editor.id')
                url=page.evaluate('path(editor)')
                cover=d['media'][2]['path']
                title='Ремонт техники с выездом на дом'
                desc='Расскажите о неисправности. Мастер свяжется с вами и согласует время визита.'
                page.fill('[data-field=seo]','Ремонт бытовой техники')
                page.fill('[data-field=description]','Узнайте, как проходит диагностика и оставьте заявку на ремонт.')
                page.fill('[data-field=shareTitle]',title)
                page.fill('[data-field=shareDescription]',desc)
                page.select_option('[data-field=shareImage]',cover)
                assert page.inner_text('.seo-social strong')==title and page.inner_text('.seo-search strong')!=title
                assert page.get_attribute('.seo-social img','src')==cover
                page.locator('.seo-columns').scroll_into_view_if_needed()
                if os.getenv('SHOTS'):page.locator('.seo-columns').screenshot(path=os.environ['SHOTS']+'/social-2100.png')
                page.set_viewport_size({'width':360,'height':780})
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),page.evaluate('document.documentElement.scrollWidth')
                if os.getenv('SHOTS'):page.locator('.seo-samples').screenshot(path=os.environ['SHOTS']+'/social-mobile-2100.png')
                page.click('[data-action=save]')
                for attempt in range(25):
                    row=next(i for i in state()['pages'] if i['id']==pid)
                    if row['draft'].get('shareTitle')==title: break
                    time.sleep(.2)
                assert row['draft']['shareTitle']==title and row['draft']['shareImage']==cover
                assert title not in requests.get(base+url).text
                print('Live previews, mobile layout and draft isolation OK')
                api('page-publish',row['draft'],pid)
                guest=browser.new_page()
                guest.goto(base+url)
                def meta(key):return guest.get_attribute('meta[property="og:'+key+'"]','content',timeout=2000)
                assert meta('url')==x['baseUrl']+url and meta('image')==x['baseUrl']+cover
                assert meta('title')==title and meta('description')==desc and int(meta('image:width'))>0
                assert guest.get_attribute('meta[name="twitter:image"]','content')==meta('image')
                assert guest.title()=='Ремонт бытовой техники'
                graphs=[json.loads(t) for t in guest.locator('script[type="application/ld+json"]').all_text_contents()]
                assert graphs[-1]['@graph'][1]['url']==meta('url')
                row['draft'].update(shareTitle='',shareDescription='',shareImage='')
                api('page-publish',row['draft'],pid)
                guest.reload()
                assert meta('title')==guest.title() and meta('image')==x['baseUrl']+x['ogImage']
                def change(kind,**opts):
                    revision=sess.get(base+'/admin?api=products-list').json()['revision']
                    r=sess.post(base+'/admin?api=products-save',headers=headers,json={'revision':revision,'kind':kind,**opts})
                    if r.status_code==428:
                        grant=sess.post(base+'/admin?api=step-confirm',headers=headers,json=dict(action='products-save',password=pw,binding=r.json()['binding'])).json()['grant']
                        r=sess.post(base+'/admin?api=products-save',headers={**headers,'X-Step-Up':grant},json={'revision':revision,'kind':kind,**opts})
                    assert r.ok,r.text[:200]
                change('items',data=dict(title='Стол Сфера',slug='sfera',sku='S-01',price='12000',stock='order',images=[cover],published=True))
                change('enabled',value=True)
                guest.goto(base+'/products/sfera')
                assert meta('image')==x['baseUrl']+cover and meta('title')=='Стол Сфера'
                assert meta('url')==x['baseUrl']+'/products/sfera'
                assert json.loads(guest.locator('script[type="application/ld+json"]').last.text_content())['@graph'][1]['mainEntity']['sku']=='S-01'
                print('Product URL, title, first picture and SKU OK')
                assert not errors,errors
                print('Public tags, absolute addresses, schema and resetting overrides OK')
                browser.close()
        finally:
            proc.terminate();proc.wait()
