"""Trash, design presets, state migration and backup schema (no ZIP needed)."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,json
from release_fixture import release_version
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18794';pw='test-only-password-123'
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 # Simulate 0.9.2 state on disk if local JSON.
 if env.get('SERVICE_CMS_STORAGE')=='json':
  p=root/'storage/local-dev.json';d=json.loads(p.read_text());d['version']='0.9.2';d.pop('trash',None)
  for k in ['siteWidth','bodySize','density','buttonShape','headerPhone','headerSubtitle','footerHours']:d['settings'].pop(k,None)
  p.write_text(json.dumps(d))
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18794','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1];headers={'X-CSRF-Token':csrf}
   def state():return sess.get(base+'/admin?api=state').json()
   def api(a,data=None,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json().get('state')
   d=state();assert d['version']==release_version and len(d['pages'])==37 and d['trash']==[] and d['settings']['siteWidth']=='standard'
   assert 'site-width-standard' in requests.get(base).text
   print('0.9.2 state defaults: OK')
   p={'title':'Тест корзины','slug':'trash-test','category':'','nav':True,'blocks':[]};d=api('page-publish',p);row=next(r for r in d['pages'] if r['draft']['slug']=='trash-test');rid=row['id'];assert requests.get(base+'/trash-test').ok
   p['title']='Новый черновик';api('page-save',p,rid);d=api('page-delete',{},rid);assert requests.get(base+'/trash-test').status_code==404 and d['trash'][0]['draft']['title']=='Новый черновик' and d['trash'][0]['history']
   assert requests.post(base+'/admin?api=page-restore',json={'id':rid}).status_code==401
   assert sess.post(base+'/admin?api=page-restore',json={'id':rid}).status_code==403
   d=api('page-publish',p);other=next(r for r in d['pages'] if r['draft']['slug']=='trash-test');api('page-restore',{},rid,400);api('page-delete',{},other['id']);api('page-purge',{},other['id']);d=api('page-restore',{},rid);r=next(r for r in d['pages'] if r['id']==rid);assert r['published'] is None and r['draft']['title']=='Новый черновик' and r['history'];assert requests.get(base+'/trash-test').status_code==404;api('page-publish',r['draft'],rid);assert requests.get(base+'/trash-test').ok
   home=next(r for r in state()['pages'] if r['published'] and r['published']['slug']=='' and r['published']['category']=='');api('page-delete',{},home['id'],400);api('page-delete',{},rid)
   print('Trash lifecycle, conflict, CSRF, home protection, history: OK')
   x=state()['settings'];x.update({'siteWidth':'wide','bodySize':'large','density':'airy','buttonShape':'pill','headerPhone':'hide','headerSubtitle':'hide','footerHours':'hide','phone':'+79991234567','hours':'TEST HOURS'});d=api('settings',x);html=requests.get(base).text;assert 'site-width-wide site-size-large site-density-airy site-button-pill' in html and 'class="top-phone"' not in html and 'class="mobile-call"' in html and 'href="/legal"' in html
   x['siteWidth']='evil" onclick="alert(1)';d=api('settings',x);assert d['settings']['siteWidth']=='standard' and 'evil' not in requests.get(base).text
   print('Design presets, legal link, allow-list: OK')
   # Direct validation of exported state schema without ZipArchive.
   php='require "core.php";require "restore.php";$d=readSite();$v=validateBackup($d);echo j([count($v["trash"]),$v["settings"]["buttonShape"],$v["trash"][0]["draft"]["title"]]);';out=json.loads(subprocess.check_output(['php','-r',php],cwd=root,env=env,text=True));assert out==[1,'pill','Новый черновик'],out
   print('Backup schema round-trip with trash and design: OK (not ZIP)')
   api('page-purge',{},rid);assert state()['trash']==[]
  finally:proc.terminate();proc.wait()
