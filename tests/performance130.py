"""Run from project directory with Python requests, against an empty disposable copy. Default SQLite; set SERVICE_CMS_STORAGE=json for minimal PHP."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19293'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19293','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
 try:
  time.sleep(.6); r=requests.get(base); assert r.ok and '<form' not in r.text and 'Set-Cookie' not in r.headers; assert requests.get(base+'/stiralnye-mashiny').ok; assert requests.get(base+'/admin?compact=1&api=state').status_code==401; assert requests.get(base+'/storage/local-dev.json').status_code==404
  print('Public pages, no cookies/forms, protected storage/API: OK')
  sess=requests.Session(); r=sess.get(base+'/admin'); csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]; r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'}); assert 'id="app"' in r.text; csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]; headers={'X-CSRF-Token':csrf}; assert sess.post(base+'/admin?compact=1&api=settings',json={}).status_code==403
  def api(a,data=None,id='',status=200):
   r=sess.post(base+'/admin?compact=1&api='+a,headers=headers,json={'id':id,'data':data or {}}); assert r.status_code==status,(r.status_code,r.text); return r.json()
  def state():return sess.get(base+'/admin?compact=1&api=state').json()
  import sqlite3
  def visit(mode,path='/',client=requests):
   response=client.get(base+path)
   assert response.ok and response.headers.get('X-Service-Cache')==mode,(path,response.status_code,response.headers,response.text[:150])
   return response.text
  def control(op):
   r=sess.post(base+'/admin?api=cache-control',headers=headers,json={'operation':op})
   assert r.ok,r.text
   return r.json()['performance']
  def partial(action,row,data,rev):
   r=sess.post(base+'/admin?compact=1&api='+action,headers=headers,json=dict(id=row['id'],revision=row.get('revision',''),partial=True,siteRev=rev,data=data))
   assert r.ok,r.text[:200]
   return r.json()
  if env.get('SERVICE_CMS_STORAGE')=='json':
   visit('BYPASS')
   print('JSON fallback OK')
  else:
   assert requests.post(base+'/admin?api=cache-control',json={}).status_code==401
   assert sess.post(base+'/admin?api=cache-control',json={}).status_code==403
   control('clear')
   first=visit('MISS')
   assert first==visit('HIT')==visit('BYPASS','/?check=1')
   assert 'admin-toolbar' in visit('BYPASS','/',sess)
   assert 'admin-toolbar' not in visit('HIT')
   assert requests.head(base).headers['X-Service-Cache']=='BYPASS'
   row=state()['pages'][0]
   draft=row['draft'];draft['blocks'][0]['title']='Only draft 130'
   api('page-save',draft,row['id'])
   assert 'Only draft 130' not in visit('HIT')
   current=state()
   out=partial('page-publish',current['pages'][0],draft,current['rev'])
   assert 'state' not in out and out['page']['published']==out['page']['draft']
   assert 'Only draft 130' in visit('MISS')
   assert 'Only draft 130' in visit('HIT')
   d=state();p=d['prices'][0]
   out=partial('price-save',p,dict(p,title='Price 130'),d['rev'])
   assert 'state' not in out and out['price']['title']=='Price 130'
   visit('MISS')
   out=partial('price-save',p,p,d['rev'])
   assert 'state' in out
   visit('MISS')
   with sqlite3.connect(root/'storage/performance.sqlite') as db:
    db.execute('UPDATE html SET created=created-901')
   visit('MISS')
   assert control('disable')['enabled']==0
   visit('BYPASS')
   assert control('enable')['entries']==0
   visit('MISS');visit('HIT')
   perf=sess.get(base+'/admin?api=diagnostics').json()['performance']
   assert perf['hits']==1 and perf['misses']==1 and perf['routes']==37 and perf['entries']==1,perf
   cfg=state()['settings'];cfg['formsEnabled']='yes';api('settings',cfg)
   draft['blocks'].append({'type':'form','title':'Example form'})
   api('page-publish',draft,row['id'])
   x,y=visit('BYPASS'),visit('BYPASS')
   assert '<form' in x and x!=y
   visit('MISS','/stiralnye-mashiny')
   visit('HIT','/stiralnye-mashiny')
   with sqlite3.connect(root/'storage/site.sqlite') as db:
    assert db.execute('PRAGMA integrity_check').fetchone()==('ok',)
    db.execute('DELETE FROM public_state')
   assert requests.get(base+'/stiralnye-mashiny').status_code==503
   print('Cache lifecycle, isolation, partial responses, invalidation, TTL, forms, missing projection OK')
 finally:proc.terminate();proc.wait();log.close()
