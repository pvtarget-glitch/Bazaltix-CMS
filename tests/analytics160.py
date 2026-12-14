"""Run from project directory with Python requests, against an empty disposable copy. Requires PDO SQLite."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19361'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19361','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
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
  def report(days=7):return call(owner,'analytics-report',dict(days=days))
  def control(op):return call(owner,'analytics-control',dict(operation=op))
  def send(event='views',visitor='a'*32,headers=None,**extra):
   payload=dict(event=event,visitor=visitor,page=pid,source='campaign',utm_source='yandex',utm_medium='cpc',utm_campaign='spring')
   r=requests.post(base+'/?cms-event=1',json={**payload,**extra},headers={'X-CMS-Metric':'1',**(headers or {})})
   assert r.status_code==204
  call(op,'analytics-report',status=403);call(op,'analytics-control',status=403)
  assert owner.post(url+'analytics-control',json=dict(operation='enable')).status_code==428
  assert 'data-metric-page' not in requests.get(base).text
  d=state(owner);home=d['pages'][0];pid=home['id']
  send();assert report()['total']['views']==0 and not report()['enabled']
  control('enable')
  assert 'data-metric-page' in requests.get(base).text
  cached=requests.get(base)
  assert 'data-metric-page' in cached.text and cached.headers.get('X-Service-Cache')=='HIT',cached.headers
  assert 'data-metric-page' not in owner.get(base).text
  send();send();send('calls');send('chats');send('leads');send(visitor='b'*32,utm_campaign='ignore@example.test')
  send(headers={'DNT':'1'});send(headers={'Sec-GPC':'1'});send(headers={'Sec-Fetch-Site':'cross-site'});send(page='ffffffffffffffff')
  r=report(30);assert len(r['daily'])==30 and r['total']==dict(views=3,calls=1,chats=1,leads=0,converted=0,visitors=2),r
  assert 'ignore@example' not in json.dumps(r) and len(r['top']['campaign'])==2
  assert len(report(90)['daily'])==90 and r['top']['page'][0]['label']=='/'
  x=dict(d['settings'],formsEnabled='yes',phone='+70000000000',telegramContact='test_admin',whatsappContact='70000000000')
  call(owner,'settings',dict(data=x))
  page=home['draft'];page['blocks'].append(dict(type='form',title='Test',visible=True,formName=True))
  call(owner,'page-publish',dict(id=pid,data=page))
  h=requests.get(base).text
  assert 'https://t.me/test_admin' in h and 'https://wa.me/70000000000' in h
  def submit(withMetrics):
   html=requests.get(base).text
   a=dict(re.findall(r'<input type="hidden" name="(page|block|issued|nonce|signature)" value="([a-f0-9]+)"',html))
   a.update(phone='+70000000000',consent='yes',name='Test customer')
   if withMetrics:a['metrics']=json.dumps(dict(visitor='a'*32,source='campaign',utm_source='yandex',utm_medium='cpc',utm_campaign='spring'))
   endpoint=base+'/?submit-form=1'
   assert requests.post(endpoint,data=a).ok
   assert requests.post(endpoint,data=a).status_code==400
  submit(True);submit(True);submit(False)
  r=report();assert r['total']['leads']==2 and r['total']['converted']==1 and r['crm']['new']==3,r
  assert 'Test customer' not in json.dumps(r) and '70000000000' not in json.dumps(r)
  assert 'metrics' not in json.dumps(call(owner,'requests-list'))
  backup=json.loads(zipfile.ZipFile(io.BytesIO(call(owner,'backup'))).read('site.json'))
  assert 'analyticsEnabled' not in backup and 'traffic_seen' not in json.dumps(backup)
  with sqlite3.connect(root/'storage/site.sqlite') as db:
   assert db.execute('select count(*) from traffic_seen').fetchone()==(2,)
   db.execute("insert into traffic_seen values('2000-01-01','expired',1,0)")
   db.execute("insert into traffic_daily(day,dimension,label) values('2000-01-01','all','')")
  subprocess.run(['php','tools/purge-requests.php'],cwd=root,check=True,env=env)
  with sqlite3.connect(root/'storage/site.sqlite') as db:
   for t in ['traffic_daily','traffic_seen']:assert not db.execute("select 1 from "+t+" where day='2000-01-01'").fetchall()
  print('Analytics opt-in, caching, owner permissions, UTM, limits, confirmed leads, CRM isolation and retention OK')
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    guest=browser.new_page();guest.set_default_timeout(6000);errors=[];guest.on('pageerror',lambda e: errors.append(str(e)))
    guest.goto(base+'/?utm_source=vk&utm_campaign=summer')
    guest.click('.metric-prompt [value=no]');guest.reload();assert report()['total']['views']==3
    guest.click('.metric-choice')
    with guest.expect_response(lambda r:'cms-event' in r.url) as beacon:guest.click('.metric-prompt [value=yes]')
    assert beacon.value.status==204 and report()['total']['views']==4
    guest.evaluate("document.addEventListener('click', e=>e.preventDefault(),true)")
    for sel in ['a[href^="tel:"]','a[href^="https://t.me/"]']:
     with guest.expect_response(lambda r:'cms-event' in r.url):guest.locator(sel).first.dispatch_event('click')
    guest.goto(base+'/');guest.fill('.request-form input[name=phone]','+70000000000');guest.check('.request-form input[name=consent]');guest.click('.request-form button[type=submit]')
    guest.wait_for_selector('h1:text("Заявка принята")')
    r=report();assert r['total']['leads']==3 and r['total']['calls']==2 and r['total']['chats']==2 and r['total']['converted']==2,r
    assert any('summer' in line['label'] and line['leads']==1 for line in r['top']['campaign'])
    page=browser.new_page();page.set_default_timeout(6000);page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(base+'/admin');page.fill('[name=password]',pw);page.click('.login button')
    page.wait_for_selector('#traffic-summary .crm-stats')
    page.click('nav [data-view=analytics]');page.wait_for_selector('.traffic-chart')
    page.click('[data-action=stats-days][data-index="30"]');page.locator('.traffic-chart > div').nth(29).wait_for()
    page.select_option('#metric-key','leads')
    for w in [1366,390]:
     page.set_viewport_size(dict(width=w,height=880))
     assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),w
    page.click('[data-action=stats-control][data-op=disable]')
    page.fill('dialog input[name=password]',pw);page.click('dialog button.primary')
    page.wait_for_selector('[data-action=stats-control][data-op=enable]')
    assert not report()['enabled']
    assert not errors,errors
    browser.close();print('Browser consent, refusal, real form, clicks, dashboards, charts and responsive layout OK')
  control('disable');prev=report()['total'];send();assert report()['total']==prev and 'data-metric-page' not in requests.get(base).text
  control('clear');assert not any(report()['total'].values()) and report()['crm']['new']>=3
  print('Disable and clear without deleting CRM requests OK')
 finally:
  proc.terminate();proc.wait();log.close()
