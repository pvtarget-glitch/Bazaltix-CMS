"""Disposable localhost account, registry, exact one-use confirmation, no real data."""
import os,re,subprocess,time,tempfile,shutil,pathlib,requests,json,socket
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__','admin-sessions.json','security-policy.json','price-audit.json','audit.json'))
 env=os.environ.copy();pw='test-only-password-123';sessions=pathlib.Path(tmp)/'sessions';sessions.mkdir()
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 base=f'http://127.0.0.1:{port}';proc=subprocess.Popen(['php','-d',f'session.save_path={sessions}','-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for i in range(60):
   try:
    if requests.get(base,timeout=.3).ok:break
   except requests.RequestException:time.sleep(.05)
  def login(code=''):
   s=requests.Session();r=s.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=s.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw,'code':code});assert 'id="app"' in r.text,r.text
   return s,{'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
  def api(s,h,a,data=None,status=200,grant=None):
   hdr=dict(h);hdr.update({'X-Step-Up':grant} if grant else {});r=s.post(base+'/admin?compact=1&api='+a,headers=hdr,json=data or {});assert r.status_code==status,(a,r.status_code,r.text);return r.json()
  def get(s,a,status=200):
   r=s.get(base+'/admin?api='+a);assert r.status_code==status,(a,r.status_code,r.text);return r.json()
  def proof(s,h,a,data,password=pw,code='',status=200):
   challenge=api(s,h,a,data,428);return api(s,h,'step-confirm',{'action':a,'binding':challenge['binding'],'password':password,'code':code},status).get('grant')
  def authorized(s,h,a,data,code=''):
   return api(s,h,a,data,grant=proof(s,h,a,data,code=code))
  s,h=login();t,k=login();p=get(s,'session-status')['policy'];assert p['profile']=='balanced' and p['protectPrices'] and p['protectPublish'] and p['protectRequests'] and not p['protectEditing'];assert get(s,'session-status')['needsSetup']
  d=get(s,'state');page=d['pages'][0];draft=dict(page['draft'],title='Synthetic draft');body={'id':page['id'],'data':draft};api(s,h,'page-save',body);assert get(s,'state')['pages'][0]['draft']['title']=='Synthetic draft';api(s,h,'page-publish',body,428)
  design=dict(d['settings'],accent='#12685b');api(s,h,'settings',{'data':design});contact={'data':dict(design,phone='+70000000000')};api(s,h,'settings',contact,428)
  price=d['prices'][0];data={'id':price['id'],'data':dict(price,price='SYNTHETIC-107')};api(s,h,'price-save',data,428)
  api(s,{},'trusted-start',{'minutes':5},403);proof(s,h,'trusted-start',{'minutes':5},password='wrong-password',status=400);assert not get(s,'session-status')['trustedUntil']
  authorized(s,h,'trusted-start',{'minutes':5});deadline=get(s,'session-status')['trustedUntil'];assert int(time.time())<deadline<=int(time.time())+300
  api(s,h,'price-save',data);api(s,h,'page-publish',body);assert get(s,'session-status')['trustedUntil']==deadline;api(t,k,'price-save',data,428);assert not get(t,'session-status')['trustedUntil']
  # Window never covers secrets, contact changes, irreversible operations or private requests.
  for a in ('notifications-save','security-policy','session-revoke-all','emergency-lock','requests-list','page-purge','category-delete','requests-purge','page-delete','page-unpublish','password-change','trusted-start'):
   api(s,h,a,{},428)
  archive=s.post(base+'/admin?api=restore',headers=h,files={'backup':('synthetic.zip',b'not a real archive','application/zip')});assert archive.status_code==428
  api(s,h,'settings',contact,428);authorized(s,h,'settings',contact)
  api(s,h,'trusted-stop',{});assert not get(s,'session-status')['trustedUntil'];api(s,h,'price-save',data,428)
  authorized(s,h,'trusted-start',{'minutes':5});registry=root/'storage/admin-sessions.json';rows=json.loads(registry.read_text());handle=next(x['id'] for x in get(s,'session-status')['sessions'] if x['current']);rows[handle]['trustedUntil']=int(time.time())-1;registry.write_text(json.dumps(rows));api(s,h,'price-save',data,428);assert not get(s,'session-status')['trustedUntil']
  authorized(s,h,'trusted-start',{'minutes':5});authorized(t,k,'trusted-start',{'minutes':5});authorized(t,k,'security-policy',{'idle':30,'absolute':12,'profile':'basic'});assert not get(s,'session-status')['trustedUntil'] and not get(t,'session-status')['trustedUntil'];assert not get(s,'session-status')['needsSetup'];api(s,h,'price-save',data);api(s,h,'settings',{'data':dict(design,phone='+70000000001')},428);api(s,h,'page-purge',{},428)
  authorized(s,h,'security-policy',{'idle':30,'absolute':12,'profile':'strict'});api(s,h,'page-save',body,428);authorized(s,h,'trusted-start',{'minutes':5});api(s,h,'page-save',body);api(s,h,'settings',{'data':dict(design,phone='+70000000002')},428)
  custom={'idle':15,'absolute':4,'profile':'custom','protectPrices':True,'protectPublish':False,'protectEditing':False,'protectSensitive':False,'protectRequests':True};authorized(s,h,'security-policy',custom);assert get(s,'session-status')['policy']==custom;api(s,h,'price-save',data,428);api(s,h,'page-publish',body)
  # Fresh factor required to start window; recovery codes also work once as documented.
  secret=api(s,h,'factor-start',{'password':pw})['secret'];import base64,hmac,hashlib,struct
  key=base64.b32decode(secret);step=int(time.time())//30;mac=hmac.new(key,struct.pack('>Q',step),hashlib.sha1).digest();off=mac[-1]&15;code=str((int.from_bytes(mac[off:off+4],'big')&0x7fffffff)%1000000).zfill(6)
  codes=api(s,h,'factor-enable',{'password':pw,'code':code})['codes'];get(s,'state',401);s,h=login(codes[0]);proof(s,h,'trusted-start',{'minutes':5},code='',status=400);proof(s,h,'trusted-start',{'minutes':5},code=codes[0],status=400);authorized(s,h,'trusted-start',{'minutes':5},code=codes[1]);api(s,h,'price-save',data);proof(s,h,'trusted-start',{'minutes':5},code=codes[1],status=400)
  api(s,h,'trusted-stop',{});step2=max(step+1,int(time.time())//30);mac=hmac.new(key,struct.pack('>Q',step2),hashlib.sha1).digest();off=mac[-1]&15;fresh=str((int.from_bytes(mac[off:off+4],'big')&0x7fffffff)%1000000).zfill(6);authorized(s,h,'trusted-start',{'minutes':5},code=fresh);proof(s,h,'trusted-start',{'minutes':5},code=fresh,status=400)
  authorized(s,h,'session-revoke-all',{},code=codes[2]);get(s,'state',401)
  print('Profiles: balanced default, free drafts/design, protected contact changes, custom/strict/basic, bounded per-session trusted window, stop/expiry/policy revocation, fresh 2FA and critical exclusions: OK')
 finally:proc.terminate();proc.wait()
