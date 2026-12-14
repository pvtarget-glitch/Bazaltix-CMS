"""New starter kits, readonly release checks, version migration and access control."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,json
from release_fixture import release_version
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18796';pw='test-only-password-123'
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 if env.get('SERVICE_CMS_STORAGE')=='json':
  p=root/'storage/local-dev.json';d=json.loads(p.read_text());d['version']='0.9.4';p.write_text(json.dumps(d))
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18796','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   def state():return sess.get(base+'/admin?api=state').json()
   def report():
    r=sess.get(base+'/admin?api=readiness');assert r.ok,r.text;return r.json()
   def api(a,data=None,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json().get('state')
   old=state();assert old['version']==release_version and len(old['pages'])==37
   assert requests.get(base+'/admin?api=readiness').status_code==401
   r=report();assert r['published']==37 and not r['indexing'] and r['assetBytes']>0 and len(r['steps'])==10
   assert all(p['resourceBytes']>=r['assetBytes'] for p in r['pages']);assert state()==old
   assert 'auth' not in r and 'twoFactor' not in r and not sess.post(base+'/admin?api=readiness',headers=headers,json={}).ok
   homepage=requests.get(base).text
   packs={'televisions':'televizory','ovens':'duhovye-shkafy','hobs':'varochnye-paneli','airconditioners':'kondicionery','microwaves':'mikrovolnovye-pechi'}
   for key,slug in packs.items():
    d=api('kit-install',{'kit':key});cat=next(c for c in d['categories'] if c['slug']==slug);cid=cat['id'];rows=[r for r in d['pages'] if r['draft']['category']==cid];assert len(rows)==17 and all(r['published'] is None for r in rows)
    assert len([p for p in d['prices'] if p['category']==cid and not p['price']])==4
    assert len([p for p in d['catalog'] if p['category']==cid])==12
    assert not next(m for m in d['categoryMenus'] if m['id']==cid)['root']['enabled']
    assert requests.get(base+'/'+slug).status_code==404
    api('kit-install',{'kit':key},status=400)
   assert len(d['pages'])==122 and d['pages'][:37]==old['pages'] and requests.get(base).text==homepage and report()['published']==37
   print('Five new starter kits, 85 drafts, no overwrites, hidden menus: OK')
   title='Test duplicate';p={'title':title,'slug':'seo-check-one','category':'','seo':title,'description':'','blocks':[]};d=api('page-publish',p)
   p['slug']='seo-check-two';d=api('page-publish',p);r=report();assert r['published']==39
   for row in [p for p in r['pages'] if p['path'].startswith('/seo-check-')]:
    assert 'Повторяющийся Title' in row['issues'] and 'Нет Description' in row['issues'] and 'Нет видимых блоков' in row['issues']
   assert state()==d
   print('Authenticated readonly readiness, duplicate SEO, missing descriptions, resource estimates: OK')
  finally:proc.terminate();proc.wait()
