"""Compact editor API and archive isolation. Test data only, isolated copy."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,json,sqlite3,socket,concurrent.futures
from release_fixture import release_version
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();pw='test-only-password-123'
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 base=f'http://127.0.0.1:{port}';is_json=env.get('SERVICE_CMS_STORAGE')=='json'
 with open(root/'test-http.log','w') as log:
  # Concurrent clients; the development server has one worker unless configured otherwise.
  proc=subprocess.Popen(['php','-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   for _ in range(100):
    try: requests.get(base,timeout=.2);break
    except requests.RequestException:time.sleep(.03)
   sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1];headers={'X-CSRF-Token':csrf}
   def state(compact=False):
    r=sess.get(base+'/admin?api=state'+('&compact=1' if compact else ''));assert r.ok,r.text;return r.json()
   def api(a,data=None,id='',status=200,extra=None):
    r=sess.post(base+'/admin?compact=1&api='+a,headers=headers,json=extra if extra is not None else {'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json()
   def verify_transport():
    normal=state(True)
    packed=sess.get(base+'/admin?api=state&compact=1',headers={'X-Bazaltix-State':'shared-v1'}).json()
    assert any(p['published']=='@draft' for p in packed['pages'])
    for row in packed['pages']:
     if row['published']=='@draft':row['published']=row['draft']
    assert packed==normal
   verify_transport()
   old=state();assert old['version']==state(True)['version']==release_version;print('Full and compact API version: OK',flush=True)
   p=old['pages'][0];other=old['pages'][1];rid=p['id'];other_id=other['id'];img=old['media'][0]['path'];draft=p['draft'];draft['blocks'][0]['image']=img
   api('page-save',draft,rid);draft['blocks'][0]['image']='';api('page-save',draft,rid)
   d=other['draft'];d['title']+=' — changed';api('page-save',d,other_id)
   verify_transport()
   full=state();compact=state(True);assert full['pages'][0]['history'] and full['pages'][1]['history'];assert not any(r['history'] for r in compact['pages']);assert 'mediaUsage' not in compact and not any(k in compact for k in ['auth','twoFactor','authEpoch'])
   assert api('history',extra={'kind':'pages','id':rid})['history']==full['pages'][0]['history'];assert api('history',extra={'kind':'bad','id':rid},status=400)
   assert requests.post(base+'/admin?api=history',json={'kind':'pages','id':rid}).status_code==401
   assert sess.post(base+'/admin?api=history',json={'kind':'pages','id':rid}).status_code==403
   assert api('media-usage')['usage']==full['mediaUsage']
   # Ordinary saves and account-only writes must preserve unrelated archive rows.
   history=full['pages'][1]['history'];d=draft.copy();d['title']+=' — saved';api('page-save',d,rid);assert state()['pages'][1]['history']==history
   api('menu-save',{'menu':None});assert state()['pages'][1]['history']==history
   # Create, revise, trash, and restore via compact API; metadata must not contain body/history.
   p={'title':'Archive check','slug':'archive-check','category':'','blocks':[]};x=api('page-save',p)['state'];tid=next(r['id'] for r in x['pages'] if r['draft']['slug']=='archive-check');p['title']='Archive changed';api('page-save',p,tid);x=api('page-delete',{},tid)['state'];assert set(x['trash'][0])=={'id','draft','deletedAt'} and set(x['trash'][0]['draft'])=={'title','slug','category'}
   assert state()['trash'][0]['history'];assert api('media-usage')['usage']==state()['mediaUsage'];api('page-restore',{},tid);assert next(r for r in state()['pages'] if r['id']==tid)['history']
   # Preserve ordering and full archive payloads across a hole in the trash positions.
   ids=[]
   for i in range(3):
    a={'title':'Gap '+str(i),'slug':'gap-'+str(i),'category':'','blocks':[]};x=api('page-save',a)['state'];k=next(r['id'] for r in x['pages'] if r['draft']['slug']==a['slug']);ids.append(k);api('page-delete',{},k)
   api('page-purge',{},ids[1]);assert [r['id'] for r in state(True)['trash']]==[ids[0],ids[2]]
   api('page-restore',{},ids[0]);assert [r['id'] for r in state()['trash']]==[ids[2]];api('page-purge',{},ids[2]);assert not state()['trash']
   print('Compact state, targeted history, CSRF, media usage, scoped writes and trash metadata: OK',flush=True)
   # Simultaneous clients (single development worker unless externally configured).
   with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    jobs=[pool.submit(requests.get,base,timeout=10) for _ in range(12)];d['title']+=' simultaneous';api('page-publish',d,rid);assert all(j.result().ok for j in jobs)
   assert state()['pages'][1]['history']==history
   if not is_json:
    # Corrupt unrelated archive row; compact reads and scoped writes must not decode it.
    with sqlite3.connect(root/'storage/site.sqlite') as db: db.execute('UPDATE page_history SET payload=? WHERE owner=?',('invalid',other_id))
    assert state(True)['pages'];api('page-save',d,rid);assert requests.get(base).ok
    with sqlite3.connect(root/'storage/site.sqlite') as db:assert db.execute('SELECT payload FROM page_history WHERE owner=?',(other_id,)).fetchone()==('invalid',);db.execute('UPDATE page_history SET payload=? WHERE owner=?',(json.dumps(history,ensure_ascii=False),other_id))
    print('SQLite: unrelated archive not read or overwritten by compact operations: OK',flush=True)
   print('Mixed public requests and admin save: OK',flush=True)
  finally:proc.terminate();proc.wait()

 if not is_json:
  # Full recovery from a real PHP-created SQLite database, after stopping the server.
  expected=subprocess.check_output(['php','-r','require "core.php";echo j(readSite());'],cwd=root,env=env,text=True)
  snap=pathlib.Path(tmp)/'snapshot';dest=pathlib.Path(tmp)/'restored';tool=src/'tools/offline-backup.py'
  subprocess.run(['python3',str(tool),'create',str(root),str(snap),'--offline'],check=True)
  subprocess.run(['python3',str(tool),'verify',str(snap)],check=True)
  subprocess.run(['python3',str(src/'tools/stage-update.py'),str(snap),str(src),str(dest),'--offline','--verify-data'],check=True)
  actual=subprocess.check_output(['php','-r','require "core.php";echo j(readSite());'],cwd=dest,env=env,text=True)
  assert json.loads(actual)==json.loads(expected)
  print('Real PHP SQLite private snapshot recovery, complete state equality: OK',flush=True)
