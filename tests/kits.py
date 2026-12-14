"""Starter packs, linked catalog pages, typography and backward compatibility."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18768'
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18768','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   def state():return sess.get(base+'/admin?api=state').json()
   def api(a,data,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data});assert r.status_code==status,(r.status_code,r.text);return r.json()
   old=state();home=requests.get(base).text;api('kit-install',{'kit':'washers'},status=400);api('kit-install',{'kit':'unknown'},status=400)
   d=api('kit-install',{'kit':'fridges'})['state'];assert len(d['pages'])==54 and len(d['catalog'])==40 and len(d['prices'])==12;assert old['pages']==d['pages'][:37] and requests.get(base).text==home
   cat=next(x for x in d['categories'] if x['slug']=='holodilniki');rows=[r for r in d['pages'] if r['draft']['category']==cat['id']];assert len(rows)==17 and all(r['published'] is None for r in rows);assert requests.get(base+'/holodilniki').status_code==404
   assert all(not p['price'] for p in d['prices'] if p['category']==cat['id']);api('kit-install',{'kit':'fridges'},status=400)
   overview=next(r for r in rows if r['draft']['slug']=='obzor');p=overview['draft'];b=p['blocks'][0];b.update(titleSize='large',textSize='small',textAlign='center',titleColor='#123456',textColor='#345678',buttonLabel='Связаться с сервисом');api('page-publish',p,overview['id']);html=requests.get(base+'/holodilniki').text;assert 'title-size-large' in html and 'text-size-small' in html and 'text-align-center' in html and '--block-title:#123456' in html and 'Связаться с сервисом' in html and '<form' not in html
   entry=next(r for r in d['catalog'] if r['category']==cat['id'] and r['type']=='faults');row=next(r for r in rows if r['id']==entry['pageId']);assert '/holodilniki/'+row['draft']['slug'] not in html;api('page-publish',row['draft'],row['id']);assert '/holodilniki/'+row['draft']['slug'] in requests.get(base+'/holodilniki').text
   row['draft']['slug']='new-symptom';api('page-publish',row['draft'],row['id']);assert '/holodilniki/new-symptom' in requests.get(base+'/holodilniki').text
   d=api('kit-install',{'kit':'dishwashers'})['state'];assert len(d['pages'])==71 and len(d['catalog'])==52 and len(d['media'])==11
   x=d['settings'];x.update(headerLayout='center',footerLayout='compact');api('settings',x);html=requests.get(base).text;assert 'header-center' in html and 'footer-compact' in html
   # Bad input must not reach inline CSS.
   p['blocks'][0]['titleColor']='red;position:fixed';p['blocks'][0]['titleSize']='invalid';r=api('page-save',p,overview['id']);b=next(z for z in r['state']['pages'] if z['id']==overview['id'])['draft']['blocks'][0];assert b['titleColor']=='' and b['titleSize']=='auto'
   print('Starter packs, no overwrites, 17 drafts each, price isolation, typography validation, linked pages and redirects, header/footer: OK')
  finally:proc.terminate();proc.wait()
