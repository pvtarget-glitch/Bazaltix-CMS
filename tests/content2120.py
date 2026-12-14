"""SEO and cleanup regression on disposable content."""
import json, os, pathlib, re, requests, shutil, subprocess, tempfile, time
from png_fixture import png_rgb


src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    pw='test-only-password-123';base='http://127.0.0.1:19213'
    subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
    # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
    (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
    with open(root/'test-http.log','w') as log:
        proc=subprocess.Popen(['php','-d','memory_limit=128M','-d','upload_max_filesize=6M','-S','127.0.0.1:19213','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            time.sleep(.5);sess=requests.Session()
            r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
            r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
            def api(action,data=None,rid='',status=200):
                r=sess.post(base+'/admin?api='+action,headers=headers,json={'id':rid,'data':data or {}})
                assert r.status_code==status,(action,r.status_code,r.text);return r.json()
            def state():return sess.get(base+'/admin?api=state').json()
            from playwright.sync_api import sync_playwright
            def clean(ids,expected=200):
                req=dict(ids=ids)
                url=base+'/admin?api='
                r=sess.post(url+'media-clean',headers=headers,json=req)
                assert r.status_code==428,r.text[:200]
                auth=sess.post(url+'step-confirm',headers=headers,json=dict(action='media-clean',password=pw,binding=r.json()['binding']))
                r=sess.post(url+'media-clean',headers={**headers,'X-Step-Up':auth.json()['grant']},json=req)
                assert r.status_code==expected,r.text[:180]
            def upload():
                r=sess.post(base+'/admin?api=upload',headers=headers,files={'image':('Фотография.png',png_rgb(840,640),'image/png')})
                assert r.ok,r.text[:160]
                return r.json()['media']
            pic=upload()
            d=state()
            clean([d['media'][0]['id']],400)
            x=d['settings']
            x.update({'name':'Тест','phone':'+79991234567','provider':'Тест','status':'самозанятый','city':'Тест','hours':'Тест','address':'Тест','terms':'Тест','privacy':'Тест','baseUrl':'https://example.test','live':True,'demoReview':'ПРОВЕРЕНО'})
            api('settings',x)
            page=dict(title='О программе',slug='closed',noindex=True,blocks=[dict(type='text',title='Мастерская',text='Уникальный набор работ',image=pic['path'])])
            api('page-publish',page)
            row=next(i for i in state()['pages'] if i['draft']['slug']=='closed')
            api('page-publish',dict(page,title='Вторая страница',slug='visible',noindex=False))
            api('redirect-add',{'from':'/old-address'},row['id'])
            api('redirect-add',{'from':'/visible'},row['id'],400)
            old=requests.get(base+'/old-address',allow_redirects=False)
            assert old.status_code==301 and old.headers['Location']=='/closed'
            html=requests.get(base+'/closed')
            assert html.ok and 'noindex' in html.text and 'Уникальный набор' in html.text
            xml=requests.get(base+'/sitemap.xml').text
            assert '/closed<' not in xml and '/visible<' in xml
            report=sess.get(base+'/admin?api=readiness').json()
            assert len([r for r in report['pages'] if r['path'] in ['/visible','/closed'] and 'Повтор содержимого' in str(r)])==2
            print('Content duplicates, per-page indexing, sitemap, 301 and conflict checks OK')
            other=upload()
            clean([other['id'],pic['id']],400)
            assert requests.get(base+other['path']).ok
            clean([other['id']])
            assert not (root/'public'/other['path'][1:]).exists()
            assert not list((root/'storage/image-cache').glob(other['path'].split('/')[-1]+'*'))
            assert requests.get(base+pic['path']).ok
            print('Bundled files and used images protected, batch recheck, selected file and copies removed OK')
        finally:
            proc.terminate();proc.wait()
