"""Navigation and defensive regression checks in disposable local copy."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,copy
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18791';sessiondir=root/'sessions';sessiondir.mkdir()
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-d',f'session.save_path={sessiondir}','-S','127.0.0.1:18791','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session()
   def login(pw='test-only-password-123'):
    r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];old=sess.cookies.get('SERVICECMSADMIN');r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});assert 'id="app"' in r.text and sess.cookies.get('SERVICECMSADMIN')!=old
    return {'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   hdr=login()
   def api(a,data=None,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=hdr,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json().get('state')
   def state():return sess.get(base+'/admin?api=state').json()
   def nav(url,label):
    r=requests.get(base+url);assert r.ok;return re.search(r'<nav[^>]*aria-label="'+label+r'">(.*?)</nav>',r.text,re.S)[1]
   d=state();cat=d['categories'][0];path='/'+cat['slug'];assert 'class="is-active" href="'+path+'"' in nav(path,'Главное меню')
   sub=nav(path,'Раздел техники');assert 'href="'+path+'"' not in sub
   sub=nav(path+'/uslugi','Раздел техники');assert 'href="'+path+'"' not in sub and 'class="is-active" href="'+path+'/uslugi" aria-current="page"' in sub
   assert 'class="is-active" href="'+path+'"' in nav(path+'/uslugi','Главное меню')
   # Generated tree plus arbitrary category slug.
   d=api('kit-install',{'kit':'fridges'});cat=next(c for c in d['categories'] if c['slug']=='holodilniki');cat['slug']='holodosiki';d=api('category-save',cat,cat['id']);ids=[r['id'] for r in d['pages'] if r['draft']['category']==cat['id']];d=api('category-publish',{'ids':ids},cat['id']);tree=next(m for m in d['categoryMenus'] if m['id']==cat['id'])['root'];assert '/holodosiki' not in nav('/','Главное меню');tree['enabled']=True;api('category-menu-save',{'root':tree},cat['id']);main=nav('/holodosiki/simptom-1','Главное меню');assert 'depth-0 is-active' in main and 'depth-1 is-active' in main and 'href="/holodosiki/simptom-1" aria-current="page"' in main
   assert 'href="/holodosiki"' not in nav('/holodosiki','Раздел техники');print('Navigation: legacy and generated, exact and ancestor active, arbitrary slug, no duplicate overview, hidden tree preserved: OK')
   r=requests.get(base);assert not r.headers.get('Set-Cookie') and 'Permissions-Policy' in r.headers and "frame-ancestors 'none'" in r.headers['Content-Security-Policy']
   assert requests.get(base+'/admin?api=state').status_code==401 and sess.post(base+'/admin?api=settings',json={}).status_code==403
   for url in ['/storage/local-dev.json','/storage/install-code.txt','/core.php','/password.php','/uploads/invalid.php']:
    assert requests.get(base+url).status_code==404,url
   bad=sess.post(base+'/admin?api=upload',headers=hdr,files={'image':('invalid.png',b'not an image','image/png')});assert bad.status_code==400
   d=state();home=d['pages'][0];p=copy.deepcopy(home['draft']);p['blocks'][0]['title']='Проверка <текст>';p['blocks'][0]['image']='/uploads/'+'f'*32+'.png';api('page-publish',p,home['id']);r=requests.get(base);assert 'Проверка &lt;текст&gt;' in r.text and 'Проверка <текст>' not in r.text
   diag=sess.get(base+'/admin?api=diagnostics').json();assert any('Изображение отсутствует' in i['detail'] for i in diag['issues'])
   sid=sess.cookies.get('SERVICECMSADMIN');f=sessiondir/('sess_'+sid);content=f.read_text();f.write_text(re.sub(r'lastSeen\|i:\d+;', 'lastSeen|i:1;',content));assert 'admin-toolbar' not in sess.get(base).text;assert sess.get(base+'/admin?api=state').status_code==401
   hdr=login();subprocess.run(['php','password.php'],cwd=root,env=env,input='new-test-password-123\nnew-test-password-123\n',text=True,check=True);assert 'admin-toolbar' not in sess.get(base).text and sess.get(base+'/admin?api=state').status_code==401;hdr=login('new-test-password-123');assert sess.get(base+'/admin?api=state').ok
   wrong=requests.Session();r=wrong.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
   for _ in range(10):
    r=wrong.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'wrong-test-password'});assert 'Неверный пароль' in r.text
   r=wrong.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'wrong-test-password'});assert 'Слишком много попыток' in r.text
   print('Security: headers, CSRF, private files, invalid upload, output escaping, link diagnostics, session ID rotation, idle expiry, password reset revocation: OK')
  finally:proc.terminate();proc.wait()
