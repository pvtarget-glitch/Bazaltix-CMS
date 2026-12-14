"""TOTP vectors and end-to-end enrollment, login, replay, recovery and history."""
import os,re,subprocess,time,tempfile,shutil,pathlib,requests,base64,hmac,hashlib,struct
src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy();base='http://127.0.0.1:18793';pw='test-only-password-123';new='changed-password-123'
assert subprocess.check_output(['php','-r','require "core.php";echo totpAt("12345678901234567890",1)," ",base32Secret("foobar");'],cwd=src,text=True)=='287082 MZXW6YTBOI'
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','audit.json','__pycache__'))
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18793','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   def login(password=pw,code='',success=True):
    s=requests.Session();r=s.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=s.post(base+'/admin',data={'csrf':csrf,'action':'login','password':password,'code':code});assert ('id="app"' in r.text)==success,r.text
    return s,{'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   def api(s,h,a,data,status=200):
    r=s.post(base+'/admin?api='+a,headers=h,json=data);assert r.status_code==status,(r.status_code,r.text);return r.json()
   s,h=login();s2,h2=login();assert requests.get(base+'/admin?api=factor-status').status_code==401
   api(s,{},'factor-start',{'password':pw},403);api(s,h,'factor-start',{'password':'wrong'},400)
   secret=api(s,h,'factor-start',{'password':pw})['secret'];key=base64.b32decode(secret)
   def code(step):
    mac=hmac.new(key,struct.pack('>Q',step),hashlib.sha1).digest();o=mac[-1]&15;return str((int.from_bytes(mac[o:o+4],'big')&0x7fffffff)%1000000).zfill(6)
   step=int(time.time())//30
   api(s,h,'factor-enable',{'password':pw,'code':'bad'},400)
   codes=api(s,h,'factor-enable',{'password':pw,'code':code(step)})['codes'];assert len(codes)==len(set(codes))==10
   assert s2.get(base+'/admin?api=state').status_code==401
   login(code='',success=False);login(code=code(step),success=False)
   s,h=login(code=code(step+1));login(code=code(step+1),success=False)
   s,h=login(code=codes[0]);login(code=codes[0],success=False)
   assert s.get(base+'/admin?api=factor-status').json()=={'enabled':True,'remaining':9}
   d=s.get(base+'/admin?api=state').json();assert all(k not in d for k in ('auth','twoFactor','authEpoch'))
   assert secret not in str(d) and codes[0] not in str(d)
   api(s,h,'password-change',{'current':pw,'new':new,'confirm':new});login(password=new,success=False);s,h=login(password=new,code=codes[1])
   api(s,h,'factor-disable',{'password':new,'code':codes[1]},400);api(s,h,'factor-disable',{'password':new,'code':codes[2]});s,h=login(password=new)
   b=d['pages'][0]['draft']['blocks'][0];g=api(s,h,'global-publish',{'data':{'title':'Old','block':b}})['state']['globalBlocks'][0];b['title']='New';g=api(s,h,'global-save',{'id':g['id'],'data':{'title':'New','block':b}})['state']['globalBlocks'][0];assert g['history'][0]['title']=='Old' and g['published']['title']!=g['draft']['title']
   secret=api(s,h,'factor-start',{'password':new})['secret'];key=base64.b32decode(secret);codes=api(s,h,'factor-enable',{'password':new,'code':code(int(time.time())//30)})['codes']
   subprocess.run(['php','password.php'],cwd=root,input=pw+'\n'+pw+'\n',text=True,env=env,check=True);login(success=False);s,h=login(code=codes[0])
   subprocess.run(['php','password.php','--reset-2fa'],cwd=root,input=new+'\n'+new+'\nRESET\n',text=True,env=env,check=True);assert s.get(base+'/admin?api=state').status_code==401;s,h=login(password=new)
   assert s.get(base+'/admin?api=factor-status').json()=={'enabled':False,'remaining':0}
   print('TOTP RFC vector, setup, CSRF, password-only rejection, replay protection, recovery codes, session revocation, password change, CLI reset, history: OK')
  finally:proc.terminate();proc.wait()
