"""Category appearance, movable structural slots, custom themes, reference counts."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,json
from release_fixture import release_version
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18795';pw='test-only-password-123'
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 if env.get('SERVICE_CMS_STORAGE')=='json':
  p=root/'storage/local-dev.json';d=json.loads(p.read_text());d['version']='0.9.3';d.pop('designThemes',None)
  for c in d['categories']:c.pop('design',None)
  for k in ['headerOrder','footerOrder']:d['settings'].pop(k,None)
  p.write_text(json.dumps(d))
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18795','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1];headers={'X-CSRF-Token':csrf}
   def state():return sess.get(base+'/admin?api=state').json()
   def api(a,data=None,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json().get('state')
   d=state();assert d['version']==release_version and len(d['pages'])==37 and d['designThemes']==[] and d['settings']['headerOrder']=='brand,menu,phone'
   cat=d['categories'][0];cid=cat['id'];url=base+'/'+cat['slug'];assert 'theme-blue' in requests.get(url).text
   assert requests.post(base+'/admin?api=category-design',json={'id':cid}).status_code==401
   assert sess.post(base+'/admin?api=category-design',json={'id':cid}).status_code==403
   d=api('category-design',{'theme':'green','accent':'#12685b','density':'airy','phone':'999','siteWidth':'bad"onclick'},cid);assert d['categories'][0]['design']=={'theme':'green','density':'airy','accent':'#12685b'}
   for path in ['', '/uslugi']:
    html=requests.get(url+path).text;assert 'theme-green' in html and 'site-density-airy' in html and '--accent:#12685b' in html
   assert 'theme-blue' in requests.get(base).text and 'theme-blue' in requests.get(base+'/legal').text
   d=api('category-save',cat,cid);assert d['categories'][0]['design']['theme']=='green'
   print('Category inheritance, scoped settings, input allow-list, auth and CSRF: OK')
   x=d['settings'];x.update({'phone':'+79991234567','headerOrder':'phone,brand,menu','footerOrder':'legal,identity'});d=api('settings',x);html=requests.get(base).text
   assert html.index('class="top-phone"')<html.index('class="brand"')<html.index('id="main-menu"');footer=html.split('<footer',1)[1];assert footer.index('href="/legal"')<footer.index('<strong>')
   x=d['settings'];x['footerOrder']='identity,evil';x['headerOrder']='brand,brand,menu';d=api('settings',x);assert d['settings']['footerOrder']=='identity,legal' and d['settings']['headerOrder']=='brand,menu,phone'
   print('Movable slots, fallback and mandatory legal link: OK')
   d=api('theme-save',{'title':'Моя тема','design':{'theme':'orange','accent':'#d95f13','phone':'secret','siteWidth':'wide'}});t=d['designThemes'][0];assert t['design']=={'theme':'orange','siteWidth':'wide','accent':'#d95f13'} and d['settings']['theme']=='blue';api('theme-save',{'title':'','design':{}},status=400)
   d=api('library-install');assert len(d['media'])==20;assert len(api('library-install')['media'])==20
   assert all(requests.get(base+m['path']).ok for m in d['media']);assert d['mediaUsage'];unused=d['media'][-1]['path'];assert unused not in d['mediaUsage']
   p={'title':'Image check','slug':'image-check','category':'','nav':False,'blocks':[{'type':'image','image':unused}]};d=api('page-save',p);row=next(r for r in d['pages'] if r['draft']['slug']=='image-check');assert d['mediaUsage'][unused]>=1;d=api('page-delete',{},row['id']);assert d['mediaUsage'][unused]>=1
   print('Custom theme isolation, eleven library assets, draft and trash usage counts: OK')
   php='require "core.php";require "restore.php";$d=readSite();$v=validateBackup($d);echo j([$v["categories"][0]["design"],$v["designThemes"],mediaUsage($v)]);';a=json.loads(subprocess.check_output(['php','-r',php],cwd=root,env=env,text=True));assert a[0]['theme']=='green' and a[1][0]['id']==t['id'] and a[2][unused]>=1
   d=api('category-design',{},cid);assert d['categories'][0]['design']==[] and 'theme-blue' in requests.get(url).text;d=api('theme-delete',{},t['id']);assert d['designThemes']==[]
   print('Backup schema round-trip, inheritance reset and custom theme deletion: OK')
  finally:proc.terminate();proc.wait()
