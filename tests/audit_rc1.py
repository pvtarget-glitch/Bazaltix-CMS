"""Regression tests for the supplied v0.9.5 source audit, with real GD/SQLite if available."""
import copy, json, os, pathlib, re, requests, shutil, sqlite3, subprocess, tempfile, time
from png_fixture import png_rgb

from release_fixture import release_version
src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    pw='test-only-password-123';base='http://127.0.0.1:18797'
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S','127.0.0.1:18797','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            time.sleep(.5);sess=requests.Session()
            r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
            r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
            def api(action,data=None,rid='',status=200):
                r=sess.post(base+'/admin?api='+action,headers=headers,json={'id':rid,'data':data or {}})
                assert r.status_code==status,(action,r.status_code,r.text);return r.json()
            def state():return sess.get(base+'/admin?api=state').json()
            for title,slug in [('Тест А','audit-a'),('Тест Б','audit-b')]:
                d=api('category-save',{'title':title,'slug':slug,'enabled':True})['state'];cat=next(c for c in d['categories'] if c['slug']==slug)
                rows=[r for r in d['pages'] if r['draft']['category']==cat['id']]
                assert len(rows)==5 and all(r['published'] is None for r in rows)
                for r in rows:
                    p=r['draft'];assert p['seo']==(title if p['slug']=='obzor' else p['title']+' — '+title),p
                assert not next(m for m in d['categoryMenus'] if m['id']==cat['id'])['root']['enabled']
            print('Manual category SEO unique; draft pages and menu hiding preserved: OK')
            d=api('library-install')['state'];names={m['path'] for m in d['media']};assert len(names)==len(d['media'])==20
            assert all('/uploads/'+f'{n:032x}.webp' in names for n in (10,11))
            assert len(api('library-install')['state']['media'])==20
            for kit in ['fridges','dishwashers']:
                d=api('kit-install',{'kit':kit})['state'];assert len(d['media'])==20
            print('20 illustrations, both missing assets, library/kit idempotence: OK')
            p={'title':'Холодильники; стиральные машины не обслуживаем','slug':'audit-hero','category':'','seo':'Audit hero','blocks':[{'type':'hero','title':'Холодильники; стиральные машины не обслуживаем'}]}
            d=api('page-publish',p)['state'];row=next(r for r in d['pages'] if r['draft']['slug']=='audit-hero');rid=row['id'];p=copy.deepcopy(row['draft']);assert 'class="appliance-art"' not in requests.get(base+'/audit-hero').text
            p['blocks'][0]['heroArt']='washer';d=api('page-publish',p,rid)['state'];assert 'class="appliance-art"' in requests.get(base+'/audit-hero').text
            p['blocks'][0]['heroArt']='invalid';d=api('page-publish',p,rid)['state'];assert 'class="appliance-art"' not in requests.get(base+'/audit-hero').text
            p['blocks'][0]['heroArt']='washer';p['blocks'][0]['image']='/uploads/'+f'{10:032x}.webp';d=api('page-publish',p,rid)['state'];assert 'class="appliance-art"' not in requests.get(base+'/audit-hero').text
            print('Hero art is explicit, validated; selected image wins: OK')
            api('page-delete',{},rid);other={'title':'Новая страница','slug':'audit-hero','category':'','blocks':[]};api('page-publish',other)
            before=state();error=api('page-restore',{},rid,400)['error'];assert '/audit-hero' in error and 'Новая страница' in error and state()==before
            api('page-restore',{'slug':'../bad'},rid,400);assert state()==before
            d=api('page-restore',{'slug':'audit-restored'},rid)['state'];row=next(r for r in d['pages'] if r['id']==rid);assert row['draft']['slug']=='audit-restored' and row['published'] is None and row['history'];assert requests.get(base+'/audit-restored').status_code==404
            assert 'Новая страница' in requests.get(base+'/audit-hero').text
            print('Trash conflict reports path/title, new slug restores draft/history, existing page untouched: OK')
            php='require "core.php";assertImageMemory([800,600],10000);try{assertImageMemory([4000,4000],10000);exit(2);}catch(RuntimeException $e){echo "memory rejected";}$_SERVER["HTTP_X_FORWARDED_PROTO"]="https";unset($_SERVER["HTTPS"]);if(isHttps())exit(3);$_SERVER["HTTPS"]="on";if(!isHttps())exit(4);'
            out=subprocess.check_output(['php','-d','memory_limit=128M','-r',php],cwd=root,env=env,text=True);assert 'memory rejected' in out
            print('Memory budget and PHP ignores untrusted forwarding header: OK')
            modules=subprocess.check_output(['php','-m'],text=True).splitlines()
            if 'gd' in modules:
                def upload(w,h):return sess.post(base+'/admin?api=upload',headers=headers,files={'image':('test.png',png_rgb(w,h),'image/png')})
                r=upload(3000,600);assert r.ok,r.text;m=r.json()['media'];assert m['path'].endswith('.webp') and [m['width'],m['height']]==[2400,480];r=requests.get(base+m['path']);assert r.ok and r.content[:4]==b'RIFF' and r.content[8:12]==b'WEBP'
                before=state();r=upload(4000,4000);assert r.status_code==400 and 'памяти' in r.json()['error'] and state()==before
                print('Real GD WebP resize and clean low-memory rejection: OK')
            else:print('GD integration skipped: extension missing')
            if env.get('SERVICE_CMS_STORAGE')!='json':
                assert state()['storageMode']=='sqlite'
                with sqlite3.connect(root/'storage/site.sqlite') as db:
                    assert db.execute('PRAGMA journal_mode').fetchone()[0]=='wal'
                    assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
                    stored=json.loads(db.execute('SELECT payload FROM state WHERE id=1').fetchone()[0]);assert stored['version']==release_version and stored['auth']
                print('Actual PHP-created SQLite WAL and integrity: OK')
            else:print('PDO SQLite integration skipped: explicit JSON mode')
        finally:proc.terminate();proc.wait()
