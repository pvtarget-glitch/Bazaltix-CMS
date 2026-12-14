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
  s,h=login();t,k=login();u,l=login();overview=get(s,'session-status');assert overview['policy']['profile']=='balanced' and overview['policy']['protectPrices'] is True and overview['policy']['protectSensitive'] is False;assert len(overview['sessions'])==3 and sum(x['current'] for x in overview['sessions'])==1
  assert set(overview['sessions'][0])=={'id','current','started','lastSeen','expires'}
  assert all(s.cookies.get('SERVICECMSADMIN') not in str(overview) for _ in [0]);get(requests.Session(),'session-status',401)
  assert requests.get(base+'/storage/admin-sessions.json').status_code==404
  target=next(x['id'] for x in get(t,'session-status')['sessions'] if x['current']);api(s,{},'session-revoke',{'id':target},403)
  assert authorized(s,h,'session-revoke',{'id':target})['logout'] is False;get(t,'state',401);get(u,'state');get(s,'state')
  policy={'idle':5,'absolute':1,'profile':'strict','protectPrices':True,'protectPublish':True,'protectEditing':True,'protectSensitive':True,'protectRequests':True};proof(s,h,'security-policy',policy,password='wrong-password',status=400);assert get(s,'session-status')['policy']['idle']==30
  authorized(s,h,'security-policy',policy);assert get(s,'session-status')['policy']==policy
  price=get(s,'state')['prices'][0].copy();old=price['price'];price['price']='SYNTHETIC-105';data={'id':price['id'],'data':price}
  grant=proof(s,h,'price-save',data);changed={'id':price['id'],'data':dict(price,price='DIFFERENT')};api(s,h,'price-save',changed,428,grant=grant);api(u,l,'price-save',data,428,grant=grant);api(s,h,'price-delete',{'id':price['id']},428,grant=grant)
  assert get(s,'state')['prices'][0]['price']==old
  api(s,h,'price-save',data,grant=grant);api(s,h,'price-save',data,428,grant=grant)
  events=get(s,'price-audit')['events'];assert events[0]['count']>=1 and any('SYNTHETIC-105' in str(x['after']) for x in events[0]['changes'])
  authorized(s,h,'price-save',data);assert len(get(s,'price-audit')['events'])==len(events)
  # Reauthentication also covers indirect pricing mutations and critical data export.
  for a in ('page-save','page-publish','global-save','category-publish','page-delete','settings','backup','requests-list','password-change'):
   api(s,h,a,{},428)
  # Fake expiry by altering only disposable server-side metadata. Never use real account cookies.
  registry=root/'storage/admin-sessions.json';handle=next(x['id'] for x in get(u,'session-status')['sessions'] if x['current']);rows=json.loads(registry.read_text());past=int(time.time())-3601;rows[handle]['started']=past;registry.write_text(json.dumps(rows));file=sessions/('sess_'+u.cookies.get('SERVICECMSADMIN'));file.write_text(re.sub(r'started\|i:\d+;',f'started|i:{past};',file.read_text()));get(u,'state',401)
  u,l=login();handle=next(x['id'] for x in get(u,'session-status')['sessions'] if x['current']);rows=json.loads(registry.read_text());past=int(time.time())-301;rows[handle]['started']=past-1;rows[handle]['seen']=past;registry.write_text(json.dumps(rows));file=sessions/('sess_'+u.cookies.get('SERVICECMSADMIN'));file.write_text(re.sub(r'lastSeen\|i:\d+;',f'lastSeen|i:{past};',re.sub(r'started\|i:\d+;',f'started|i:{past-1};',file.read_text())));get(u,'state',401)
  grant=proof(s,h,'price-save',data);file=sessions/('sess_'+s.cookies.get('SERVICECMSADMIN'));file.write_text(re.sub(r's:5:"until";i:\d+;', 's:5:"until";i:1;',file.read_text()));api(s,h,'price-save',data,428,grant=grant)
  # A used session proof cannot disable policy without a fresh password.
  api(s,h,'security-policy',dict(policy,protectPrices=False),428)
  # Enable 2FA with one fresh code, then verify proof requires a separate valid factor.
  secret=api(s,h,'factor-start',{'password':pw})['secret'];import base64,hmac,hashlib,struct
  key=base64.b32decode(secret);step=int(time.time())//30;mac=hmac.new(key,struct.pack('>Q',step),hashlib.sha1).digest();off=mac[-1]&15;code=str((int.from_bytes(mac[off:off+4],'big')&0x7fffffff)%1000000).zfill(6)
  codes=api(s,h,'factor-enable',{'password':pw,'code':code})['codes'];s,h=login(codes[0]);t,k=login(codes[1]);proof(s,h,'price-save',data,code='',status=400);proof(s,h,'price-save',data,code=codes[0],status=400);authorized(s,h,'price-save',data,code=codes[2]);proof(s,h,'price-save',data,code=codes[2],status=400)
  # Fresh real TOTP for an operation (separate time-step from enrollment).
  step2=max(step+1,int(time.time())//30);mac=hmac.new(key,struct.pack('>Q',step2),hashlib.sha1).digest();off=mac[-1]&15;fresh=str((int.from_bytes(mac[off:off+4],'big')&0x7fffffff)%1000000).zfill(6)
  authorized(s,h,'price-save',data,code=fresh)
  proof(t,k,'price-save',data,code=fresh,status=400)
  authorized(s,h,'session-revoke-all',{},code=codes[3]);get(s,'state',401);get(t,'state',401)
  assert requests.get(base).headers.get('Set-Cookie') is None
  assert not any(x in (root/'storage/audit.json').read_text() for x in [pw,*codes])
  print('Session registry: distinct sessions, private handles, individual/all revocation, idle/absolute expiry; step-up: CSRF, password, exact action/body, expiry, replay, fresh 2FA, indirect operations; price audit: changes/no-op: OK')
 finally:proc.terminate();proc.wait()
