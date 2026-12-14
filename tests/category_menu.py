"""Generated navigation: visibility, nested links, sync, validation, migration."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18770'
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18770','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   def state():return sess.get(base+'/admin?api=state').json()
   def api(a,data=None,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json().get('state')
   def nav(url=''):
    r=requests.get(base+url);assert r.ok;return re.search(r'<nav[^>]*aria-label="Главное меню">(.*?)</nav>',r.text,re.S)[1]
   def allnodes(n):return [n]+[z for c in n['children'] for z in allnodes(c)]
   initial=state();original=nav();assert initial['categoryMenus']==[]
   assert requests.get(base+'/admin?api=diagnostics').status_code==401
   diag=sess.get(base+'/admin?api=diagnostics').json();assert len(diag['checks'])>=10 and diag['hiddenMenus']==0 and diag['drafts']==0
   d=api('kit-install',{'kit':'fridges'});cat=next(c for c in d['categories'] if c['slug']=='holodilniki');cid=cat['id'];tree=d['categoryMenus'][0]['root'];assert not tree['enabled'];assert len(allnodes(tree))==17 and len(tree['children'])==4;assert sorted(len(n['children']) for n in tree['children'])==[0,4,4,4];assert nav()==original
   rows={r['id']:r for r in d['pages'] if r['draft']['category']==cid}
   for r in rows.values():api('page-publish',r['draft'],r['id'])
   assert nav()==original and 'class="subnav"' not in requests.get(base+'/holodilniki').text
   tree['enabled']=True;tree['label']='Холодильники — меню';api('category-menu-save',{'root':tree},cid);assert 'Холодильники — меню' in nav() and 'href="/holodilniki/simptom-1"' in nav()
   faults=next(n for n in tree['children'] if n['label']=='Неисправности');leaf=faults['children'][0];leaf['enabled']=False;api('category-menu-save',{'root':tree},cid);assert 'href="/holodilniki/simptom-1"' not in nav() and 'href="/holodilniki/simptom-2"' in nav()
   faults['enabled']=False;api('category-menu-save',{'root':tree},cid);assert 'href="/holodilniki/simptom-2"' not in nav();faults['enabled']=True;api('category-menu-save',{'root':tree},cid)
   row=rows[faults['children'][1]['page']];api('page-unpublish',{},row['id']);assert 'href="/holodilniki/simptom-2"' not in nav();row['draft']['slug']='new-symptom';api('page-publish',row['draft'],row['id']);assert 'href="/holodilniki/new-symptom"' in nav()
   # Add a new catalog page and merge it into the tree only after explicit sync.
   d=api('catalog-save',{'type':'faults','category':cid,'title':'Новая неисправность'});entry=d['catalog'][-1];d=api('catalog-page',{'slug':'new-fault'},entry['id']);newrow=d['pages'][-1];api('page-publish',newrow['draft'],newrow['id']);assert 'href="/holodilniki/new-fault"' not in nav()
   d=api('category-menu-sync',{},cid);new=d['categoryMenus'][0]['root'];assert new['label']==tree['label'] and new['enabled'];fresh=next(n for n in allnodes(new) if n['page']==newrow['id']);assert not fresh['enabled'];assert 'href="/holodilniki/new-fault"' not in nav();assert len(allnodes(api('category-menu-sync',{},cid)['categoryMenus'][0]['root']))==18
   fresh['enabled']=True;api('category-menu-save',{'root':new},cid);assert 'href="/holodilniki/new-fault"' in nav();api('page-delete',{},newrow['id']);assert not any(n['page']==newrow['id'] for n in allnodes(state()['categoryMenus'][0]['root']))
   # Invalid cross-category reference and duplicate page rejected.
   import copy
   bad=copy.deepcopy(state()['categoryMenus'][0]['root']);bad['children'].append({'page':initial['pages'][0]['id'],'enabled':True,'children':[]});api('category-menu-save',{'root':bad},cid,400)
   bad=copy.deepcopy(state()['categoryMenus'][0]['root']);bad['children'].append(copy.deepcopy(bad['children'][0]));api('category-menu-save',{'root':bad},cid,400)
   tree=state()['categoryMenus'][0]['root'];tree['enabled']=False;api('category-menu-save',{'root':tree},cid);assert nav()==original
   api('menu-save',{'menu':None});assert '/holodilniki' not in nav()
   d=api('category-save',{'title':'Сушильные машины','slug':'sushilnye','enabled':True});other=d['categories'][-1];assert len(allnodes(d['categoryMenus'][-1]['root']))==5 and not d['categoryMenus'][-1]['root']['enabled']
   # Backup validation without ZipArchive; legacy state keeps manual menu.
   raw=state();import json
   fixture=root/'fixture.json';fixture.write_text(json.dumps(raw,ensure_ascii=False));out=subprocess.check_output(['php','-r','require "core.php";require "restore.php";$d=validateBackup(json_decode(file_get_contents("fixture.json"),true));echo j($d["categoryMenus"]);'],cwd=root,env=env,text=True);assert json.loads(out)==raw['categoryMenus']
   raw['version']='0.6.0';raw.pop('categoryMenus');fixture.write_text(json.dumps(raw,ensure_ascii=False));out=subprocess.check_output(['php','-r','require "core.php";require "restore.php";$d=validateBackup(json_decode(file_get_contents("fixture.json"),true));echo j($d["categoryMenus"]);'],cwd=root,env=env,text=True);assert json.loads(out)==[]
   print('Generated tree: 5/17 nodes, initial hiding, publish independent, nested switches, sync, stable IDs, pruning, validation, backup and migration: OK')
  finally:proc.terminate();proc.wait()
