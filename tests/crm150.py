"""Run from project directory with Python requests, against an empty disposable copy. Requires PDO SQLite."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19351'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19351','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
 try:
  import csv,sqlite3,io,zipfile,json,sys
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
   return r.content if a in ('backup','requests-export') and r.ok else r.json()
  def state(s):return s.get(url+'state').json()
  owner=login()
  def staff():return {u['login']:u for u in owner.get(url+'users-list').json()['users']}
  def create(name,role):
   a=dict(login=name,role=role,blocked=False,password=sp)
   assert owner.post(url+'users-save',json=a).status_code==428
   call(owner,'users-save',a)
   return login(name,sp)
  op=create('desk','operator')
  call(owner,'users-save',dict(login='reader',role='operator',rights=['requests'],password=sp,blocked=False))
  reader=login('reader',sp)
  assert call(op,'requests-count')=={'count':0}
  now=int(time.time())
  dbfile=root/'storage/site.sqlite'
  with sqlite3.connect(dbfile) as db:
   for i in range(24):
    row=dict(id=f'{i:016x}',nonce=str(i),phone='+7 (000) 000-00-00',name='Тест клиента' if i==23 else 'Guest',message='=2+2',path='/home',form='Форма',created=now+i-100,expires=now+86400,operator='Team',consent='OK',consentHash='hash')
    db.execute('INSERT INTO form_requests VALUES(?,?,?,?,?)',(row['id'],row['nonce'],row['created'],row['expires'],json.dumps(row)))
  assert call(owner,'requests-count')=={'count':24}
  assert op.post(url+'requests-update',json={}).status_code==428
  assert owner.post(url+'requests-export',json={}).status_code==428
  assert owner.post(url+'requests-list',json={}).status_code==428
  call(op,'requests-export',status=403);call(reader,'requests-update',status=403)
  first=call(op,'requests-list',password=sp)
  assert first['total']==24 and first['stats']['new']==24 and len(first['rows'])==20 and first['team']==['owner','desk']
  assert len(call(owner,'requests-list',dict(page=2))['rows'])==4
  a=dict(id=row['id'],revision=0,nextStatus='active',assignee='desk',kind='call',comment='Private note <b>тест</b>')
  for bad in [dict(assignee='reader'),dict(nextStatus='bad'),dict(comment='a'*501),dict(kind='bad'),dict(to='2026-02-31')]:
   call(owner,'requests-update',dict(a,**bad),status=400)
  updated=call(op,'requests-update',a,sp)
  assert updated['stats']['active']==1 and updated['unassigned']==23 and call(op,'requests-count')=={'count':23}
  entry=updated['rows'][0]
  assert entry['timeline'][0]['user']=='desk' and entry['timeline'][0]['kind']=='call' and entry['expires']==row['expires'] and 'nonce' not in entry
  call(owner,'requests-update',a,status=409)
  call(owner,'requests-delete',dict(id=row['id'],revision=0),status=409)
  call(owner,'requests-delete',dict(id=row['id']),status=409)
  selected=call(owner,'requests-list',dict(query='тЕСТ КЛИЕНТА',agent='desk',status='active',page=2))
  assert selected['rows']==[entry] and selected['page']==1
  assert call(owner,'requests-list',dict(query='70000000000',agent='-'))['total']==23
  assert call(owner,'requests-list',dict(to='2000-01-01'))['total']==0
  filtered=call(owner,'requests-export',dict(agent='desk'))
  csvrows=list(csv.reader(io.StringIO(filtered.decode('utf-8-sig')),delimiter=';'))
  assert len(csvrows)==2 and csvrows[1][4]=='Тест клиента' and csvrows[1][6]=="'=2+2" and csvrows[1][5].startswith("'+7")
  assert len(call(owner,'requests-export').splitlines())==25
  assert b'Private note' not in filtered and 'Private note' not in json.dumps(state(owner)) and 'Private note' not in (root/'storage/audit.json').read_text()
  assert b'Private note' not in zipfile.ZipFile(io.BytesIO(call(owner,'backup'))).read('site.json')
  print('CRM permissions, confirmations, legacy rows, history, conflicts, pagination, filters, counts and CSV OK')
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1366,'height':900})
    page.set_default_timeout(6500);errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
    page.on('dialog',lambda dialog:dialog.accept())
    page.goto(base+'/admin');page.fill('[name=password]',pw);page.click('.login button')
    def proof():
     page.fill('dialog input[name=password]',pw);page.click('dialog button.primary')
    def click(a):page.click('[data-action='+a+']')
    page.wait_for_selector('.crm-count');page.click('nav [data-view=requests]');proof()
    page.fill('#crm-filters [name=query]','Тест клиента');click('crm-filter');proof()
    page.locator('.crm-card').nth(1).wait_for(state='detached');assert page.locator('.crm-card').count()==1
    page.click('.crm-edit summary');page.select_option('.crm-edit [name=nextStatus]','done');page.fill('.crm-edit textarea','Успешно');click('crm-save');proof()
    page.wait_for_selector('.crm-done');page.click('.crm-card details:nth-of-type(2) summary')
    assert 'Успешно' in page.inner_text('.crm-history') and not page.locator('.crm-history b').count()
    with page.expect_download() as downloaded:
     click('crm-export');proof()
    assert len(downloaded.value.path().read_bytes().splitlines())==2
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    assert not errors,errors
    browser.close();print('CRM browser: badge, filtering, updates, history, CSV download, mobile layout OK')
  with sqlite3.connect(dbfile) as db:db.execute('UPDATE form_requests SET expires=0 WHERE id=?',(row['id'],))
  assert call(owner,'requests-list',dict(agent='desk'))['total']==0
  with sqlite3.connect(dbfile) as db:assert not db.execute('SELECT 1 FROM form_requests WHERE id=?',(row['id'],)).fetchall()
  print('Expiry removes request including timeline OK')
 finally:
  proc.terminate();proc.wait();log.close()
