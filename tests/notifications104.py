"""Private outbox, security events and price changes. No real network deliveries."""
import json, os, pathlib, re, shutil, socket, subprocess, tempfile, time
import requests
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__','notifications.json','notification-queue.json'))
 env=os.environ.copy();pw='test-only-password-123'
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 def php(code):return subprocess.check_output(['php','-r','require "core.php";'+code],cwd=root,env=env,text=True)
 assert json.loads(php('enqueueNotice("login");echo j(noticeStatus());'))['channels']==[]
 assert not (root/'storage/notification-queue.json').exists()
 cfg={'email_enabled':True,'email':'admin@example.test','telegram_enabled':True,'telegram_token':'123456789:abcdefghijklmnopqrstuvwxyz_12345','telegram_chat_id':'123456789','events':['login','login-failed','price-change','request-new','test']}
 cfile=root/'storage/notifications.json';cfile.write_text(json.dumps(cfg));cfile.chmod(0o600)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 base=f'http://127.0.0.1:{port}';proc=subprocess.Popen(['php','-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for i in range(50):
   try:
    if requests.get(base,timeout=.3).ok:break
   except requests.RequestException:time.sleep(.05)
  assert requests.get(base+'/admin?api=notification-status').status_code==401
  assert requests.get(base+'/storage/notifications.json').status_code==404
  session=requests.Session();r=session.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]
  session.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'wrong-password'})
  r=session.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1];h={'X-CSRF-Token':csrf}
  def api(a,data=None,id='',status=200):
   r=session.post(base+'/admin?compact=1&api='+a,headers=h,json={'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json().get('state')
  def rows():return json.loads((root/'storage/notification-queue.json').read_text())['rows']
  assert [r['event'] for r in rows()]==['login-failed','login']
  state=session.get(base+'/admin?api=state&compact=1').json();price=state['prices'][0].copy()
  price['price']='SYNTHETIC-123';api('price-save',price,price['id']);assert rows()[-1]['event']=='price-change';n=len(rows())
  api('price-save',price,price['id']);assert len(rows())==n
  api('price-save',{'title':''},price['id'],400);assert len(rows())==n
  p={'title':'Synthetic price','slug':'notice-price','category':'','blocks':[{'type':'price','title':'Price','items':[{'title':'test','text':'101'}]}]};state=api('page-publish',p);row=next(r for r in state['pages'] if r['draft']['slug']=='notice-price');assert len(rows())==n+1
  p=row['draft'];p['title']='Title changed';api('page-save',p,row['id']);assert len(rows())==n+1
  p['blocks'][0]['items'][0]['text']='202';api('page-save',p,row['id']);assert len(rows())==n+2
  st=session.get(base+'/admin?api=notification-status');assert st.ok and st.json()['channels']==['email','telegram'] and st.json()['pending']==len(rows())
  assert all(s not in st.text for s in (cfg['email'],cfg['telegram_token'],cfg['telegram_chat_id']))
  raw=(root/'storage/notification-queue.json').read_text();assert all(s not in raw for s in (pw,'wrong-password','SYNTHETIC-123',cfg['email'],cfg['telegram_token'],cfg['telegram_chat_id'],'127.0.0.1'))
  assert all(set(r)=={'id','at','event','pending'} for r in rows());assert (root/'storage/notification-queue.json').stat().st_mode&0o777==0o600
  php('enqueueNotice("request-new");enqueueNotice("login-failed");enqueueNotice("arbitrary-secret");');assert rows()[-1]['event']=='request-new' and len(rows())==n+3
  total=len(rows());res=json.loads(php('echo j(dispatchNotices(fn($channel,$config,$row)=>$channel==="email"));'));assert res['sent']==total and res['failed']==total and all(r['pending']==['telegram'] for r in rows())
  res=json.loads(php('noticeQueue(function(&$q){foreach($q["rows"] as &$r)$r["retryAt"]["telegram"]=time()-1;});echo j(dispatchNotices(fn()=>true));'));assert res['sent']==total and not rows()
  # Expiry, bounded queue, no token exposure on config error.
  php('for($i=0;$i<205;$i++)enqueueNotice("test");');assert len(rows())==200
  assert json.loads(php('echo j(noticeStatus());'))['dropped']==5
  php('noticeQueue(function(&$q){$q["rows"][0]["at"]=time()-8*86400;});');assert json.loads(php('echo j(noticeStatus());'))['pending']==199
  cfile.chmod(0o644);assert json.loads(php('echo j(noticeStatus());'))['error'];cfile.chmod(0o600)
  print('Notification outbox: login, price change, local price block, no-op/rejected writes, privacy, auth, per-channel retry, limit and expiry: OK (simulated delivery)')
 finally:proc.terminate();proc.wait()
