"""Run from project directory with Python requests, against an empty disposable copy. Default SQLite; set SERVICE_CMS_STORAGE=json for minimal PHP."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19341'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19341','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
 try:
  import base64,hmac,hashlib,struct,io,zipfile,json,sys
  time.sleep(.4)
  pw='test-only-password-123'; sp='staff-password-123'
  url=base+'/admin?compact=1&api='
  def login(name='',password=pw,code='',success=True):
   s=requests.Session()
   token=re.search('name="csrf" value="(.*?)"',s.get(base+'/admin').text)[1]
   r=s.post(base+'/admin',data=dict(csrf=token,login=name,password=password,action='login',code=code))
   assert ('id="app"' in r.text)==success,(name,r.text[:900])
   s.headers['X-CSRF-Token']=re.search('name="csrf-token" content="(.*?)"',r.text)[1]
   return s
  def call(s,a,data={},password=pw,status=200,files=None):
   args=dict(files=files) if files else dict(json=data)
   r=s.post(url+a,**args)
   if r.status_code==428:
    grant=call(s,'step-confirm',dict(action=a,password=password,binding=r.json()['binding']))['grant']
    r=s.post(url+a,headers={'X-Step-Up':grant},**args)
   assert r.status_code==status,(a,r.status_code,r.text[:300])
   return r.content if a=='backup' and r.ok else r.json()
  def state(s):return s.get(url+'state').json()
  owner=login()
  def staff():return {u['login']:u for u in owner.get(url+'users-list').json()['users']}
  def create(name,role):
   a=dict(login=name,role=role,blocked=False,password=sp)
   assert owner.post(url+'users-save',json=a).status_code==428
   call(owner,'users-save',a)
   return login(name,sp)
  ed=create('writer','editor');seo=create('meta','seo');op=create('desk','operator');admin=create('boss','admin')
  for s in [ed,seo,op,admin]:
   assert s.get(url+'users-list').status_code==403
   for a in ['users-save','settings','restore','security-policy','session-revoke-all','backup','update-status','update-inspect','update-install','update-rollback','media-clean','extension-change','redirect-add']:call(s,a,status=403)
   assert 'staff' not in state(s)
   if s in (seo,op):
    assert s.get(url+'state',headers={'X-Bazaltix-State':'shared-v1'}).json()==state(s)
  assert 'admin-toolbar' in ed.get(base).text and 'admin-toolbar' not in op.get(base).text
  assert state(op)['pages']==[] and 'settings' not in state(op)
  assert 'rows' in call(op,'requests-list',password=sp)
  call(op,'requests-delete',status=403)
  call(ed,'requests-list',status=403)
  call(ed,'page-publish',status=403)
  row=state(ed)['pages'][0]
  draft=dict(row['draft'],title='staff edit')
  call(ed,'page-save',dict(id=row['id'],data=draft))
  assert state(owner)['pages'][0]['updatedBy']=='writer'
  m=state(seo)['pages'][0]
  assert 'blocks' not in m['draft']
  call(seo,'page-save',status=403)
  call(seo,'seo-save',dict(id=m['id'],data=dict(title='other'),revision=m['revision']),status=400)
  change=dict(id=m['id'],data=dict(seo='SEO update'),revision=m['revision'])
  call(seo,'seo-save',change)
  call(seo,'seo-save',change,status=409)
  updated=state(admin)['pages'][0]
  assert updated['draft']==dict(draft,seo='SEO update') and updated['published']==row['published']
  call(admin,'page-publish',dict(id=row['id'],data=updated['draft']),sp)
  assert any(e['user']=='writer' and e['event']=='page-save' for e in admin.get(url+'audit').json()['events'])
  session=staff()['writer']['sessions'][0]
  call(op,'session-revoke',dict(id=session['id']),sp,400)
  call(owner,'session-revoke',dict(id=session['id']))
  assert ed.get(url+'state').status_code==401 and len(staff()['desk']['sessions'])==1
  ed=login('writer',sp)
  call(owner,'users-save',dict(staff()['writer'],blocked=True))
  assert ed.get(url+'state').status_code==401
  login('writer',sp,success=False)
  call(owner,'users-save',dict(staff()['writer'],blocked=False,rights=['requests','erase']))
  ed=login('writer',sp)
  call(ed,'page-save',status=403)
  assert 'rows' in call(ed,'requests-list',password=sp)
  new='new-only-for-writer'
  call(ed,'password-change',dict(current=sp,new=new,confirm=new),sp)
  ed=login('writer',new)
  assert len(list((root/'storage').glob('password-change-*.lock')))==1
  key=base64.b32decode(call(ed,'factor-start',dict(password=new))['secret'])
  mac=hmac.new(key,struct.pack('>Q',int(time.time())//30),hashlib.sha1).digest()
  offset=mac[-1]&15
  code=str((int.from_bytes(mac[offset:offset+4],'big')&0x7fffffff)%1000000).zfill(6)
  codes=call(ed,'factor-enable',dict(password=new,code=code))['codes']
  assert not owner.get(url+'factor-status').json()['enabled']
  login('writer',new,success=False)
  ed=login('writer',new,codes[0])
  login('writer',new,codes[0],False)
  assert ed.get(url+'factor-status').json()['remaining']==9
  assert len(list((root/'storage').glob('factor-attempts-*.lock')))>=2
  archive=call(owner,'backup')
  body=json.loads(zipfile.ZipFile(io.BytesIO(archive)).read('site.json'))
  assert 'staff' not in body and 'auth' not in body
  call(owner,'restore',files={'backup':('site.zip',archive)})
  assert state(owner)['pages'][0]['updatedBy']=='boss'
  assert staff()['writer']['factor'] and state(ed)['account']['login']=='writer'
  print('Roles, grants, isolation, sessions, revocation, author, SEO conflicts, password, TOTP, ZIP restore OK')
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    errors=[]
    def visit(name,password):
     page=browser.new_page();page.set_default_timeout(4500);page.on('pageerror',lambda e:errors.append(str(e)))
     page.goto(base+'/admin');page.fill('[name=login]',name);page.fill('[name=password]',password);page.click('.login button')
     page.wait_for_selector('aside')
     return page
    page=visit('owner',pw);page.click('nav [data-view=users]');page.fill('#team-login','fresh');page.fill('#team-pass',sp)
    page.click('[data-action=user-save]');page.fill('dialog input[name=password]',pw);page.click('dialog button.primary')
    page.wait_for_selector('[data-id=fresh]')
    page=visit('fresh',sp);assert not page.locator('nav [data-view=users]').count()
    page.click('[data-action=edit]');page.wait_for_selector('[data-action=save]');assert not page.locator('[data-action=publish]').count()
    page.click('nav [data-view=security]');page.wait_for_selector('#factor-panel button');assert not page.locator('#session-policy-form').count()
    page=visit('meta',sp);page.click('details.panel summary');page.fill('details[open] input','UI SEO');page.click('details[open] button');page.wait_for_selector('#messages .success')
    page=visit('desk',sp);page.fill('dialog input[name=password]',sp);page.click('dialog button.primary');page.wait_for_selector('#requests-list .actions',state='attached');assert 'Заявок нет' in page.inner_text('#requests-list')
    assert not errors,errors
    browser.close();print('Browser user creation, editor, security, SEO and requests OK')
 finally:
  proc.terminate();proc.wait();log.close()
