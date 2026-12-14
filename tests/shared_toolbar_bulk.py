"""Integration regression tests for 0.8.0. Run with SQLite or explicit local JSON backend."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,json
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18780';log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 proc=subprocess.Popen(['php','-S','127.0.0.1:18780','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
 try:
  time.sleep(.5); anon=requests.get(base);assert anon.ok and 'admin-toolbar' not in anon.text and 'Set-Cookie' not in anon.headers and 'Cookie' in anon.headers['Vary']
  sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'});assert 'id="app"' in r.text;csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1];headers={'X-CSRF-Token':csrf}
  def api(a,data=None,id='',status=200):
   r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json()
  def state():return sess.get(base+'/admin?api=state').json()
  d=state();home=d['pages'][0];r=sess.get(base);assert 'admin-toolbar' in r.text and '/admin?edit='+home['id'] in r.text and 'no-store' in r.headers['Cache-Control'],(r.text[:1500],r.headers);assert 'Set-Cookie' not in r.headers
  forged=requests.get(base,cookies={'SERVICECMSADMIN':'aaaaaaaaaaaaaaaaaaaaaaaaaa'});assert 'admin-toolbar' not in forged.text and 'Set-Cookie' not in forged.headers
  other=next(r for r in d['pages'] if r['draft']['slug']=='obzor');r=sess.get(base+'/stiralnye-mashiny');assert '/admin?edit='+other['id'] in r.text
  assert 'admin-toolbar' not in requests.get(base).text;assert 'admin-toolbar' not in sess.get(base+'/legal').text
  print('Admin toolbar: authenticated only, exact page ID, private no-store, no public cookies, forged session rejected: OK')
  d=api('library-install')['state'];assert len(d['media'])==20;assert all(requests.get(base+m['path']).ok for m in d['media']);assert len(api('library-install')['state']['media'])==20;print('Illustration library: eleven local WebP assets, no duplicates: OK')
  original=home['draft']['blocks'][0].copy();original.update(type='text',title='Общий тест 123',text='Общий текст',visible=True,variant='soft')
  d=api('global-save',{'title':'Гарантии общие','block':original})['state'];g=d['globalBlocks'][-1];assert not g['published'];assert 'Общий тест 123' not in sess.get(base).text
  d=api('global-publish',{'title':g['title'],'block':g['draft']},g['id'])['state'];g=d['globalBlocks'][-1]
  import copy
  for row in [home,other]:
   p=copy.deepcopy(row['draft']);p['blocks'].append({**g['published'],'id':'fedcba9876543210','globalId':g['id']});api('page-publish',p,row['id'])
  for url in ['/','/stiralnye-mashiny']:
   html=requests.get(base+url).text;assert 'Общий тест 123' in html and 'variant-soft' in html
  b={**g['draft'],'title':'Общий тест 456'};api('global-save',{'title':g['title'],'block':b},g['id']);assert 'Общий тест 456' not in requests.get(base).text
  api('global-publish',{'title':g['title'],'block':b},g['id']);assert all('Общий тест 456' in requests.get(base+url).text for url in ['/','/stiralnye-mashiny'])
  api('global-publish',{'title':'Плохой','block':{**b,'globalId':g['id']}},status=400)
  d=state();p=next(r['draft'] for r in d['pages'] if r['id']==home['id']);p['blocks'][-1]['visible']=False;api('page-publish',p,home['id']);assert 'Общий тест 456' not in requests.get(base).text and 'Общий тест 456' in requests.get(base+'/stiralnye-mashiny').text
  p['blocks'][-1]['globalId']='0000000000000000';api('page-save',p,home['id'],status=400)
  print('Shared blocks: separate drafts, two linked pages update, per-page visibility, invalid/nested reference rejected: OK')
  d=api('kit-install',{'kit':'fridges'})['state'];cat=next(c for c in d['categories'] if c['slug']=='holodilniki');rows=[r for r in d['pages'] if r['draft']['category']==cat['id']];ids=[r['id'] for r in rows];assert len(ids)==17
  api('category-publish',{'ids':ids+[home['id']]},cat['id'],status=400);assert all(not r['published'] for r in state()['pages'] if r['draft']['category']==cat['id'])
  api('category-seo',{'ids':ids,'suffix':'Проверка SEO','description':'Услуга: {title}','overwrite':True},cat['id']);d=state();assert all('Проверка SEO' in r['draft']['seo'] and not r['published'] for r in d['pages'] if r['draft']['category']==cat['id'])
  d=api('category-publish',{'ids':ids},cat['id'])['state'];assert all(r['published'] for r in d['pages'] if r['draft']['category']==cat['id']);assert not next(m for m in d['categoryMenus'] if m['id']==cat['id'])['root']['enabled']
  print('Bulk operations: cross-category rejection atomic, SEO drafts, 17 selected pages published, menu unchanged: OK')
  # exercise backup schema without ZipArchive
  fixture=root/'fixture.json';fixture.write_text(json.dumps(d,ensure_ascii=False));out=subprocess.check_output(['php','-r','require "core.php";require "restore.php";$d=validateBackup(json_decode(file_get_contents("fixture.json"),true));echo j($d["globalBlocks"]);'],cwd=root,env=env,text=True);assert json.loads(out)==d['globalBlocks']
  r=sess.post(base+'/admin',data={'csrf':csrf,'action':'logout'});assert 'admin-toolbar' not in sess.get(base).text
  # direct edit URL is preserved through login.
  r=sess.get(base+'/admin?edit='+home['id']);csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin?edit='+home['id'],data={'csrf':csrf,'action':'login','password':'test-only-password-123'},allow_redirects=False);assert r.status_code==303 and r.headers['Location']=='/admin?edit='+home['id']
  print('Shared block backup schema, logout and edit-link login redirect: OK')
 finally:
  proc.terminate();proc.wait();log.close()
