"""Authenticated notification configuration; synthetic destinations only, no outbound requests."""
import os, re, subprocess, time, tempfile, shutil, pathlib, requests, json, socket
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'));(root/'storage').mkdir(mode=0o700);shutil.copy2(src/'storage/.htaccess',root/'storage/.htaccess')
 env=os.environ.copy();pw='test-only-password-123';subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 base=f'http://127.0.0.1:{port}';proc=subprocess.Popen(['php','-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for i in range(80):
   try:
    if requests.get(base,timeout=.3).ok:break
   except requests.RequestException:time.sleep(.05)
  s=requests.Session();r=s.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=s.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});h={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
  def get(a):
   r=s.get(base+'/admin?api='+a);assert r.ok,(a,r.status_code,r.text);return r.json()
  def post(a,d,status=200,grant=None,headers=None):
   hd=dict(h if headers is None else headers);hd.update({'X-Step-Up':grant} if grant else {});r=s.post(base+'/admin?api='+a,json=d,headers=hd);assert r.status_code==status,(a,r.status_code,r.text);return r.json()
  def authorize(a,d,status=200):
   c=post(a,d,428);g=post('step-confirm',{'action':a,'binding':c['binding'],'password':pw})['grant'];return post(a,d,status,g)
  def cli(code):return json.loads(subprocess.check_output(['php','-r','require "core.php";'+code],cwd=root,env=env,text=True))
  old='old@example.test';new='new@example.test';token='123456789:abcdefghijklmnopqrstuvwxyz_12345';chat='123456789'
  assert requests.get(base+'/admin?api=notification-settings').status_code==401
  cfg=get('notification-settings');assert not cfg['emailEnabled'] and not cfg['tokenSet']
  d={'revision':cfg['revision'],'emailEnabled':True,'email':old,'telegramEnabled':True,'token':token,'chat':chat,'events':['login']}
  post('notifications-save',d,403,headers={});post('notifications-save',d,428);assert not (root/'storage/notifications.json').exists()
  assert authorize('notifications-save',d)['changed'];assert (root/'storage/notifications.json').stat().st_mode&0o777==0o600
  cfg=get('notification-settings');assert cfg['tokenSet'] and cfg['chatSet'] and cfg['emailSet']
  assert all(x not in json.dumps(cfg) for x in (old,token,chat));assert requests.get(base+'/storage/notifications.json').status_code==404
  # Stale settings and tampering with confirmed body are rejected.
  authorize('notifications-save',d,400)
  d.update(revision=cfg['revision'],email=new,token='',chat='',emailEnabled=False,telegramEnabled=False)
  c=post('notifications-save',d,428);g=post('step-confirm',{'action':'notifications-save','binding':c['binding'],'password':pw})['grant'];post('notifications-save',dict(d,email='other@example.test'),428,g);assert post('notifications-save',d,grant=g)['changed'];post('notifications-save',d,428,g)
  assert get('notification-status')['channels']==[];q=json.loads((root/'storage/notification-queue.json').read_text());assert len(q['rows'])==1 and q['rows'][0]['event']=='notifications-change-requested' and q['rows'][0]['routes']['email']==old
  assert (root/'storage/notification-queue.json').stat().st_mode&0o777==0o600;assert all(x not in json.dumps(get('notification-status')) for x in (old,token,chat))
  # Old channels remain routable after disabling BOTH channels, even without the old event selected.
  delivered=cli('$calls=[];$r=dispatchNotices(function($c,$cfg,$row)use(&$calls){$calls[]=[$c,$cfg,$row["event"]];return $c==="email";});echo j([$r,$calls]);');assert delivered[0]['sent']==1 and delivered[0]['failed']==1 and delivered[1][0][1]==old and delivered[1][1][1]['token']==token
  q=json.loads((root/'storage/notification-queue.json').read_text());assert q['rows'][0]['pending']==['telegram'] and 'email' not in q['rows'][0]['routes']
  assert cli('noticeQueue(function(&$q){foreach($q["rows"] as &$r)$r["retryAt"]["telegram"]=time()-1;});echo j(dispatchNotices(fn()=>true));')['sent']==1;assert not json.loads((root/'storage/notification-queue.json').read_text())['rows']
  cfg=get('notification-settings');d.update(revision=cfg['revision'],email='',emailEnabled=True,telegramEnabled=False);authorize('notifications-save',d);assert json.loads((root/'storage/notifications.json').read_text())['email']==new
  post('notifications-test',{},428);authorize('notifications-test',{});assert cli('echo j(dispatchNotices(fn($c,$cfg,$row)=>$c==="email"&&$row["event"]==="test"));')['sent']==1
  post('notifications-dispatch',{},428);assert authorize('notifications-dispatch',{})['sent']==0
  assert token not in (root/'storage/audit.json').read_text() and pw not in (root/'storage/audit.json').read_text()
  post('emergency-lock',{},428);assert authorize('emergency-lock',{})['logout'];assert s.get(base+'/admin?api=state').status_code==503 and requests.get(base+'/admin').status_code==503 and requests.get(base).ok
  subprocess.run(['php','tools/admin-lock.php','unlock'],cwd=root,env=env,check=True);assert s.get(base+'/admin?api=state').status_code==401 and requests.get(base+'/admin').ok
  print('Emergency lock: mandatory proof, public page unchanged, CLI unlock, old sessions invalid: OK')
  print('Notification GUI API: default protection, CSRF, exact proof, masked secrets, stale config, old channels after disable, retry, test queue, manual dispatch: OK (simulated transport)')
 finally:proc.terminate();proc.wait()
