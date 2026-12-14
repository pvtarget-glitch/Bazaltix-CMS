"""Trusted release, code rollback and critical site data on a temporary installation."""
import json, os, pathlib, re, requests, shutil, subprocess, tempfile, time
import hashlib, zipfile, sqlite3, sys
github="--github" in sys.argv


src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
env.pop('SERVICE_CMS_RELEASE_CHANNEL',None)
env.pop('BAZALTIX_RELEASE_KEY',None)
env.pop('BAZALTIX_GITHUB_UPDATES',None)
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    secret=pathlib.Path(tmp)/'signing.key'
    public=pathlib.Path(tmp)/'public.key'
    sign=['php',str(src/'tools/sign-release.php')]
    key=subprocess.check_output([*sign,'keygen',secret]).decode().strip()
    public.write_text(key)
    env['BAZALTIX_RELEASE_KEY']=key
    if '--package' in sys.argv:
        with zipfile.ZipFile(sys.argv[sys.argv.index('--package')+1]) as archive:
            archive.extractall(tmp)
        [root] = pathlib.Path(tmp).glob('service-cms-v*')
    else:
        shutil.copytree(src,root,ignore=shutil.ignore_patterns('.git','*.sqlite*','local-dev.json','*.lock','__pycache__'))
    if github:
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        from threading import Thread
        env['BAZALTIX_GITHUB_UPDATES']='1'
        mode={'badRedirect':False,'badZip':False}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*a):pass
            def do_GET(self):
                if self.path.startswith('/pvtarget-glitch/Bazaltix-CMS/releases/'):
                    if self.path.endswith('/latest/download/release-channel-from-'+version+'.json'):
                        location='https://release-assets.githubusercontent.com/alt'
                    elif self.path.endswith('/latest/download/release-channel.json'):
                        location='https://github.com/pvtarget-glitch/Bazaltix-CMS/releases/download/vtest/release-channel.json'
                    elif self.path.endswith('/download/vtest/release-channel.json'):
                        location='https://release-assets.githubusercontent.com/channel'
                    elif self.path.endswith('/download/v'+target+'/bazaltix-cms-v'+target+'.zip'):
                        location='https://release-assets.githubusercontent.com/archive'
                    else:return self.send_error(404)
                    self.send_response(302)
                    self.send_header('Location','https://invalid.example/test' if mode['badRedirect'] else location)
                    self.end_headers()
                    return
                if self.path=='/channel' and (root/'storage/release-channel.json').exists():
                    body=(root/'storage/release-channel.json').read_bytes()
                elif self.path=='/alt':body=json.dumps(feed).encode()
                elif self.path=='/archive':body=b'damaged' if mode['badZip'] else package.read_bytes()
                else:return self.send_error(404)
                self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        Thread(target=server.serve_forever,daemon=True).start()
        # Replace only the socket destination in the isolated test tree. Keep URL and redirect validation.
        transport=root/'api/github-releases.php'
        original=transport.read_text()
        assert "@fopen($url,'rb',false,$ctx)" in original
        transport.write_text(original.replace("@fopen($url,'rb',false,$ctx)", "@fopen('http://127.0.0.1:"+str(server.server_port)+"'.parse_url($url,PHP_URL_PATH),'rb',false,$ctx)"))
        index=root/'INTEGRITY.json'
        data=json.loads(index.read_text())
        data['files']['api/github-releases.php']=hashlib.sha256(transport.read_bytes()).hexdigest()
        index.write_text(json.dumps(data))
    pw='test-only-password-123';base='http://127.0.0.1:'+('19233' if github else '19212')
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S',base[7:],'-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            time.sleep(.5);sess=requests.Session()
            r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
            r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
            def api(action,data=None,rid='',status=200):
                r=sess.post(base+'/admin?api='+action,headers=headers,json={'id':rid,'data':data or {}})
                assert r.status_code==status,(action,r.status_code,r.text);return r.json()
            def state():return sess.get(base+'/admin?api=state').json()
            from playwright.sync_api import sync_playwright
            def status():
                r=sess.post(base+'/admin?api=update-status',headers=headers,json={})
                assert r.ok,r.text
                return r.json()
            version='unavailable'
            assert status()['release'] is None
            for action in ['update-install','update-status','update-inspect','update-rollback']:
                url=base+'/admin?api='+action
                assert requests.post(url,json={}).status_code==401
                assert sess.post(url,json={}).status_code==403
            print('Anonymous access and missing CSRF rejected')
            manifest=json.loads((root/'INTEGRITY.json').read_text())
            version=manifest['version']
            target='.'.join(version.split('.')[:2])+'.99'
            package=pathlib.Path(tmp)/'test.zip'
            prefix='service-cms-v'+target+'/'
            with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED) as z:
                manifest['version']=target
                for file in list(manifest['files'])+['domain/release-sample.php']:
                    data=(root/file).read_bytes() if (root/file).exists() else b'<?php // fixture'
                    if file=='bootstrap.php':data=data.replace(version.encode(),target.encode())
                    if file=='CHANGELOG.md':data=('## '+target+' — Проверочная версия\n\n- Проверка обновления и возврата к предыдущему коду.\n').encode()
                    manifest['files'][file]=hashlib.sha256(data).hexdigest()
                    z.writestr(prefix+file,data)
                z.writestr(prefix+'INTEGRITY.json',json.dumps(manifest))
            feed=json.loads(subprocess.check_output(['php',src/'tools/release-channel.php',package,version],cwd=root))
            config=root/'storage/release-channel.json'
            config.write_text(json.dumps(feed))
            assert status()['error'] and not status()['ready']
            feed=json.loads(subprocess.check_output([*sign,'sign',secret,config,package]))
            config.write_text(json.dumps(feed))
            subprocess.run([*sign,'verify',public,config,package],check=True)
            for changed in [dict(feed,changes='edited'),dict(feed,sha256='0'*64),{**feed,'from':'1.0.0'},dict(feed,signature='bad')]:
                config.write_text(json.dumps(changed))
                assert status()['error'] and not status()['ready']
            print('Unsigned release and altered metadata, signature and hash rejected')
            config.write_text(json.dumps(dict(feed,blockApi=0)))
            assert not status()['ready']
            config.write_text(json.dumps(feed))
            if github:
                config.write_text(json.dumps({**feed,'from':'2.13.1'}))
                config.write_bytes(subprocess.check_output([*sign,'sign',secret,config,package]))
                assert status()['release']['from']==version
                print('Signed compatibility channel for a skipped release OK')
                mode['badRedirect']=True
                assert status()['error']
                mode['badRedirect']=False
                req=dict(source='github',sha256=feed['sha256'])
                mode['badZip']=True
                assert sess.post(base+'/admin?api=update-inspect',headers=headers,json=req).status_code==400
                mode['badZip']=False
                assert sess.post(base+'/admin?api=update-inspect',headers=headers,json=dict(req,sha256='1'*64)).status_code==400
                assert not status()['history']
                print('GitHub redirect policy, stale version and ZIP mismatch OK')
            check=status()
            print('Preflight',check['checks'])
            assert check['ready'] and check['available']
            assert sess.post(base+'/admin?api=update-inspect',headers=headers,files={'release':('wrong.zip',b'not a release')}).status_code==400
            assert sess.post(base+'/admin?api=update-install',headers=headers,files={'release':('test.zip',package.read_bytes())}).status_code==428
            def checkSnapshot():
                row=status()['rollback']
                assert row and row['from']==version
                saved=root/'storage/updates'/row['id']
                with sqlite3.connect(saved/'site.sqlite') as db:
                    assert db.execute('pragma quick_check').fetchone()==('ok',)
                assert (saved/'code/bootstrap.php').read_bytes()==(src/'bootstrap.php').read_bytes()
                assert list((saved/'uploads').glob('*.webp'))
            with sync_playwright() as pl:
                browser=pl.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or (None if os.environ.get('CI') else shutil.which('chromium')),headless=True,args=['--no-sandbox','--no-proxy-server'])
                page=browser.new_page(viewport={'width':1400,'height':1000})
                page.set_default_timeout(16000)
                page.on('dialog',lambda dialog:dialog.accept())
                page.on('pageerror',lambda e:print('Browser error',str(e)))
                def logError(r):
                    if r.status>=400 and r.status!=428:print('HTTP',r.status,r.url,r.text()[:300])
                page.on('response',logError)
                page.goto(base+'/admin')
                page.fill('main.login form input[name=password]',pw)
                page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
                def center():
                    page.click('aside nav [data-view=updates]')
                    page.wait_for_selector('.update-version')
                def confirm(action):
                    page.click('[data-action='+action+']')
                    page.fill('dialog input[name=password]',pw)
                    page.click('dialog button.primary')
                    page.wait_for_selector('#release-center a[href="/admin"]',timeout=30000)
                center()
                if not github:page.set_input_files('#release-file',package)
                else:assert 'GitHub' in page.inner_text('.update-version')
                page.click('[data-action=update-inspect]')
                page.wait_for_selector('[data-action=update-install]:enabled')
                if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+('/github-rc1.png' if github else '/manual-rc1.png'))
                confirm('update-install')
                assert state()['version']==target
                assert (root/'domain/release-sample.php').is_file()
                checkSnapshot()
                print('Installation, verified SQLite snapshot, uploads and previous code OK')
                api('page-publish',{'title':'После обновления','slug':'after-update','blocks':[]})
                page.reload()
                center()
                page.set_viewport_size({'width':360,'height':800})
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
                confirm('update-rollback')
                assert state()['version']==version
                assert requests.get(base+'/after-update').status_code==200
                assert not (root/'domain/release-sample.php').exists()
                assert [x['action'] for x in status()['history']]==['rollback','install']
                assert not (root/'storage/update.pending').exists()
                subprocess.run(['php','tools/check-integrity.php'],cwd=root,check=True)
                print('Mobile rollback, update history, new content and integrity OK')
                browser.close()
                # Simulate an interrupted file switch with a verified local snapshot.
                latest=status()['history'][1]
                pending=root/'storage/update.pending'
                pending.write_text(json.dumps(dict(id=latest['id'],hash=latest['hash'],log=[],created={})))
                (root/'entry.php').write_text('<?php // unfinished switch')
                assert requests.get(base).status_code==503
                subprocess.run(['php','tools/recover-update.php'],cwd=root,check=True)
                assert not pending.exists() and requests.get(base+'/after-update').ok
                assert (root/'entry.php').read_bytes()==(src/'entry.php').read_bytes()
                print('Interrupted deployment recovery OK')
        finally:
            proc.terminate();proc.wait()
            if github:server.shutdown();server.server_close()
