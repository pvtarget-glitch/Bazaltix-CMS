"""Image variants and real browser selection on a temporary CMS installation."""
import json, os, pathlib, re, requests, shutil, subprocess, tempfile, time
from png_fixture import png_rgb

src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    pw='test-only-password-123';base='http://127.0.0.1:19290'
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S','127.0.0.1:19290','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            time.sleep(.5);sess=requests.Session()
            r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
            r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
            def api(action,data=None,rid='',status=200):
                r=sess.post(base+'/admin?api='+action,headers=headers,json={'id':rid,'data':data or {}})
                assert r.status_code==status,(action,r.status_code,r.text);return r.json()
            def state():return sess.get(base+'/admin?api=state').json()
            from playwright.sync_api import sync_playwright
            def shot(page,name):
                if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/'+name+'-290.png')
            # Deterministic generated pattern with both gradients and sharp edges.
            raw=subprocess.check_output(['php','-r',"""
              $im=imagecreatetruecolor(1920,1080);
              for($y=0;$y<1080;$y++) imageline($im,0,$y,1919,$y,(24<<16)|((65+intdiv($y,9))<<8)|155);
              for($i=0;$i<760;$i++) imagefilledellipse($im,($i*137)%1920,($i*73)%1080,12+$i%83,15+$i%94,($i*40073)%16777215);
              imagepng($im);
            """])
            def upload(data,title):
                r=sess.post(base+'/admin?api=upload',headers=headers,files={'image':(title,data,'image/png')})
                assert r.ok,r.text[:300]
                return r.json()['media']
            pic=upload(raw,'Образец 1920.png')
            small=upload(png_rgb(210,160),'Образец 210.png')
            report=api('media-usage')['images']
            row=report['rows'][pic['id']]
            print('Source and 480 bytes',row)
            assert row['copies']>=3 and row['small']<row['bytes']
            assert report['rows'][small['id']]['copies']==0
            idx=root/'storage/image-cache'/(pic['path'].split('/')[-1]+'.json')
            manifest=json.loads(idx.read_text())
            assert {480,960,1440}=={c['width'] for c in manifest['copies'] if c['format']=='webp'}
            for c in manifest['copies']:
                r=requests.get(base+'/?cms-image='+c['key'])
                assert r.ok and r.headers['Content-Type']=='image/'+c['format'] and len(r.content)==c['bytes']
                assert 'immutable' in r.headers['Cache-Control'] and 'Set-Cookie' not in r.headers
                cached=requests.get(r.url,headers={'If-None-Match':r.headers['ETag']})
                assert cached.status_code==304 and cached.content==b''
                head=requests.head(r.url)
                assert head.ok and not head.content and int(head.headers['Content-Length'])==c['bytes']
            if report['summary']['avif']:assert 'avif' in row['formats']
            home=next(r for r in state()['pages'] if not r['draft']['category'] and not r['draft']['slug'])
            page=home['draft']
            page['blocks'][0]['image']=pic['path']
            page['blocks'][0]['alt']='Размеры изображения'
            api('page-publish',page,home['id'])
            before=requests.get(base).text
            assert 'srcset=' in before and pic['path'] in before
            assert requests.get(base).headers.get('X-Service-Cache')=='HIT'
            assert requests.post(base+'/admin?api=image-prepare',json={}).status_code==401
            assert sess.post(base+'/admin?api=image-prepare',json={}).status_code==403
            print('Upload, formats, static image validation, cache validators and HTML OK')
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),headless=True,args=['--no-sandbox','--no-proxy-server'])
                guest=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=1)
                guest.goto(base)
                photo=guest.locator('img[alt="Размеры изображения"]').first
                assert photo.evaluate('e=>e.complete && e.naturalWidth>0')
                url=photo.evaluate('e=>e.currentSrc')
                assert 'cms-image=' in url and '-480-' in url,url
                print('Chromium 390px DPR1',url.split('-480-')[-1].split('.')[-1],len(requests.get(url).content),row['bytes'])
                dense=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=2)
                dense.goto(base)
                dense_url=dense.locator('img[alt="Размеры изображения"]').first.evaluate('e=>e.currentSrc')
                assert '-960-' in dense_url,dense_url
                print('Chromium 390px DPR2',dense_url.split('-960-')[-1].split('.')[-1],len(requests.get(dense_url).content))
                dense.close()
                admin=browser.new_page(viewport={'width':1440,'height':960})
                errors=[];admin.on('pageerror',lambda e:errors.append(str(e)))
                admin.goto(base+'/admin')
                admin.fill('main.login form input[name=password]',pw)
                admin.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
                admin.click('aside [data-view=media]')
                admin.wait_for_selector('.image-overview')
                field=admin.locator('.media-title').first
                title=field.input_value()
                field.fill('Ещё не сохранено')
                admin.click('[data-action=image-prepare]')
                assert field.input_value()=='Ещё не сохранено' and not admin.locator('dialog[open]').count()
                field.fill(title)
                admin.set_viewport_size({'width':360,'height':760})
                assert admin.evaluate('document.documentElement.scrollWidth <= innerWidth')
                admin.click('[data-action=image-review]')
                admin.wait_for_selector('.image-review a')
                assert admin.locator('.image-review').get_by_text(small['title'],exact=True).count()==1
                assert admin.locator('.image-review').get_by_text(pic['title'],exact=True).count()==0
                assert admin.locator('dialog[open]').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
                admin.set_viewport_size({'width':1440,'height':960})
                assert not admin.locator('.more-files').is_visible()
                shot(admin,'review')
                admin.click('dialog .dismiss')
                admin.click('[data-action=image-prepare]')
                admin.wait_for_selector('[data-action=image-prepare]',state='detached',timeout=80000)
                assert not admin.locator('dialog[open]').count(),admin.locator('dialog[open]').inner_text()
                shot(admin,'media')
                admin.click('aside [data-view=diagnostics]')
                admin.wait_for_selector('.image-stats')
                shot(admin,'performance')
                assert not errors,errors
                browser.close()
            assert api('media-usage')['images']['summary']['pending']==0
            assert requests.get(base).headers.get('X-Service-Cache')=='MISS'
            chosen=root/'storage/image-cache'/url.split('cms-image=')[1]
            chosen.unlink()
            assert requests.get(url,allow_redirects=False).headers['Location']==pic['path']
            api('image-prepare',{},pic['id'])
            assert chosen.exists()
            idx.unlink()
            check = subprocess.check_output(['php','-d','disable_functions=imageavif','-r',
                'require "core.php"; echo json_encode(buildImageCopies($argv[1]));',pic['path']],cwd=root)
            only_webp=json.loads(check)
            assert not only_webp['avif'] and [c['format'] for c in only_webp['copies']]==['webp']*3
            assert api('media-usage')['images']['rows'][pic['id']]['pending']==report['summary']['avif']
            caps=subprocess.check_output(['php','-d','disable_functions=imagewebp','-r',
                'require "core.php"; echo json_encode(imageCapabilities());'],cwd=root)
            assert json.loads(caps)=={'webp':False,'avif':False}
            print('Optional AVIF and disabled WebP checks OK')
            print('Unused review, regeneration, analytics, invalidation and missing-copy fallback OK')
        finally:
            proc.terminate();proc.wait()
