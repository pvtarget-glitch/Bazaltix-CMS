"""Password change, recovery, audit privacy, and mobile menu HTML; disposable copy."""
import os,re,subprocess,time,tempfile,shutil,pathlib,requests,json
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','audit.json','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18792';old='test-only-password-123';new='new-only-password-123';recovery='recovery-only-password-123'
 subprocess.run(['php','setup.php'],cwd=root,input=old+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18792','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   def login(pw,session=None,success=True):
    s=session or requests.Session();r=s.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=s.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});assert ('id="app"' in r.text)==success,r.text
    return s,{'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   def change(s,h,current,new,confirm=None,status=200):
    r=s.post(base+'/admin?api=password-change',headers=h,json={'current':current,'new':new,'confirm':new if confirm is None else confirm});assert r.status_code==status,(r.status_code,r.text);return r
   s,h=login(old);s2,h2=login(old)
   assert requests.get(base+'/admin?api=audit').status_code==401
   change(requests.Session(),{},old,new,status=401);change(s,{},old,new,status=403)
   change(s,h,old,new,'mismatch',400);change(s,h,old,'short',status=400);change(s,h,old,old,status=400)
   change(s,h,old,'x'*73,status=400);change(s,h,old,'x'*12+'\0',status=400)
   change(s,h,'wrong-password',new,status=400)
   assert s.get(base+'/admin?api=state').ok and s2.get(base+'/admin?api=state').ok
   assert change(s,h,old,new).json()=={'ok':True}
   assert s.get(base+'/admin?api=state').status_code==401 and s2.get(base+'/admin?api=state').status_code==401
   assert 'admin-toolbar' not in s2.get(base).text
   login(old,success=False);s,h=login(new)
   for _ in range(5):change(s,h,'wrong-password',recovery,status=400)
   assert 'Слишком много попыток' in change(s,h,new,recovery,status=400).text
   assert s.get(base+'/admin?api=state').ok
   # Failed CLI confirmation must not change the password.
   p=subprocess.run(['php','password.php'],cwd=root,input=recovery+'\nwrong-confirmation\n',text=True,env=env,capture_output=True);assert p.returncode!=0 and s.get(base+'/admin?api=state').ok
   subprocess.run(['php','password.php'],cwd=root,input=recovery+'\n'+recovery+'\n',text=True,env=env,check=True)
   assert s.get(base+'/admin?api=state').status_code==401; s,h=login(recovery)
   d=s.get(base+'/admin?api=state').json();assert 'auth' not in d and 'audit' not in d
   home=d['pages'][0];r=s.post(base+'/admin?api=page-save',headers=h,json={'id':home['id'],'data':home['draft']});assert r.ok,r.text
   audit=s.get(base+'/admin?api=audit');assert audit.ok;events=audit.json()['events'];names={e['event'] for e in events};assert {'login','login-failed','password-change','password-change-failed','password-recovery','page-save'}<=names,names
   raw=(root/'storage/audit.json').read_text();assert all(x not in raw for x in [old,new,recovery,'wrong-password','127.0.0.1',h['X-CSRF-Token']]);assert all(set(e)=={'at','event','user'} for e in events)
   assert requests.get(base+'/storage/audit.json').status_code==404
   r=requests.get(base);assert r.ok and not r.headers.get('Set-Cookie') and '<form' not in r.text and 'aria-controls="main-menu"' in r.text and 'id="main-menu"' in r.text and requests.get(base+'/assets/site.js').ok
   assert 'admin-toolbar' not in r.text
   # Limit and timestamp format, isolated CLI writes.
   subprocess.run(['php','-r','require "core.php";for($i=0;$i<205;$i++)auditEvent("test-event");'],cwd=root,env=env,check=True)
   assert len(s.get(base+'/admin?api=audit').json()['events'])==200
   print('Password change: current password, confirmation, limits, CSRF, revocation of two sessions, old/new login, persistent throttle, CLI recovery: OK')
   print('Audit: event capture, no credential/IP leakage, protected file/API, bounded 200 records; mobile navigation HTML and anonymous no cookies/forms: OK')
  finally:proc.terminate();proc.wait()
