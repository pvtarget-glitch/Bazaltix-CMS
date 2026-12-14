"""Run from project directory with Python requests, against an empty disposable copy. Default SQLite; set SERVICE_CMS_STORAGE=json for minimal PHP."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19234'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19234','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
 try:
  time.sleep(.6); r=requests.get(base); assert r.ok and '<form' not in r.text and 'Set-Cookie' not in r.headers; assert requests.get(base+'/stiralnye-mashiny').ok; assert requests.get(base+'/admin?compact=1&api=state').status_code==401; assert requests.get(base+'/storage/local-dev.json').status_code==404
  print('Public pages, no cookies/forms, protected storage/API: OK')
  sess=requests.Session(); r=sess.get(base+'/admin'); csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]; r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'}); assert 'id="app"' in r.text; csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]; headers={'X-CSRF-Token':csrf}; assert sess.post(base+'/admin?compact=1&api=settings',json={}).status_code==403
  def api(a,data=None,id='',status=200):
   r=sess.post(base+'/admin?compact=1&api='+a,headers=headers,json={'id':id,'data':data or {}}); assert r.status_code==status,(r.status_code,r.text); return r.json()
  def state():return sess.get(base+'/admin?compact=1&api=state').json()
  d=state(); assert 'auth' not in d and len(d['pages'])==37
  def save(row,draft,rev,expected=200):
   body=dict(id=row['id'],revision=row['revision'],partial=True,siteRev=rev,data=draft)
   r=sess.post(base+'/admin?compact=1&api=page-save',headers=headers,json=body)
   assert r.status_code==expected,(r.status_code,r.text[:200])
   return r.json()
  row,other=d['pages'][:2]
  result=save(row,dict(row['draft'],title='First update'),d['rev'])
  assert 'state' not in result and result['page']['draft']['title']=='First update'
  save(row,dict(row['draft'],description='Stale update'),d['rev'],409)
  updated=save(other,dict(other['draft'],title='Second update'),d['rev'])
  assert updated['state']['pages'][0]['draft']['title']=='First update'
  fresh=state()
  row=fresh['pages'][0]
  block={'type':'text','title':'Item'}
  for patch in [{'title':'Я'*121},{'blocks':[block]*81},{'blocks':[dict(block,items=[{}]*101)]},
                {'blocks':[dict(block,priceIds=['a'*16]*201)]},{'blocks':[dict(block,text='a'*16001)]}]:
   save(row,{**row['draft'],**patch},fresh['rev'],400)
  assert state()['rev']==fresh['rev']
  out=save(row,dict(row['draft'],title='Я'*120,blocks=[block]*80),fresh['rev'])
  assert len(out['page']['draft']['blocks'])==80
  print('Draft conflicts, independent edits, partial response, byte and list boundaries: OK')
  code=r'''require "core.php";
  atomic("storage/notifications.json",j(["email_enabled"=>true,"email"=>"test@example.test"]));
  for($i=0;$i<10;$i++) enqueueNotice("login");
  $failed=dispatchNotices(fn()=>false);
  enqueueNotice("request-new");
  $second=dispatchNotices(fn($c,$cfg,$row)=>$row["event"]==="request-new");
  noticeQueue(function(&$q){foreach($q["rows"] as &$r)$r["retryAt"]["email"]=time()-1;});
  dispatchNotices(fn()=>false);
  echo j([$failed,$second,noticeStatus()["retrying"],noticeQueue(fn(&$q)=>$q["rows"][0]["retryAt"]["email"]-time(),false)]);'''
  import json
  failed,second,count,delay=json.loads(subprocess.check_output(['php','-r',code],cwd=root))
  assert failed['failed']==10 and second['sent']==1 and second['failed']==0 and count==10 and 115<=delay<=120
  print('Queue priority, individual retries and exponential delay: OK')
 finally:proc.terminate();proc.wait()
