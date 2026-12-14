"""Run from project directory with Python requests, against an empty disposable copy. Requires PDO SQLite."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19391'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19391','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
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
   return r.content if a in ('backup','requests-export','products-export') and r.ok else r.json()
  def state(s):return s.get(url+'state').json()
  owner=login()
  def staff():return {u['login']:u for u in owner.get(url+'users-list').json()['users']}
  def create(name,role):
   a=dict(login=name,role=role,blocked=False,password=sp)
   assert owner.post(url+'users-save',json=a).status_code==428
   call(owner,'users-save',a)
   return login(name,sp)
  op=create('desk','operator')
  def data():return owner.get(url+'products-list').json()
  def change(kind,status=200,**opts):
   return call(owner,'products-save',{'revision':data()['revision'],'kind':kind,**opts},status=status)
  def get(path):return requests.get(base+'/products'+path)
  assert get('').status_code==404 and not data()['enabled']
  assert op.get(url+'products-list').status_code==403
  call(op,'products-save',status=403)
  d=state(owner)
  group=change('groups',data=dict(title='Мебель',slug='mebel'))['groups'][0]
  for act in ['products-preview','products-read','products-export']:call(op,act,status=403)
  def preview(mode='import',status=200,**opts):
   spec=dict(kind='batch',mode=mode,revision=data()['revision'],**opts)
   result=call(owner,'products-preview',spec,status=status)
   if status==200:spec['token']=result['token']
   return spec,result
  def apply(spec,status=200):return call(owner,'products-save',spec,status=status)
  def upload(name,blob,status=200):return call(owner,'products-read',files=dict(table=(name,blob)),status=status)
  for ext in ['xlsx','csv']:
   template=upload('products.'+ext,(root/'examples'/('products.'+ext)).read_bytes())
   lookup={v:k for k,v in data()['fields'].items()}
   req,res=preview(map=[lookup[h] for h in template['headers']],rows=template['rows'])
   assert len(res['changes'])==3
  print('Both templates OK')
  if '--large' in sys.argv:
   rows=[]
   for n in range(500):
    sku=f'A-{n}'
    rows.extend([[sku,'Модель '+str(n),'100','',''],[sku+'-1','','120',sku,'Синий'],[sku+'-2','','130',sku,'Белый']])
   request,plan=preview(map=['sku','title','price','parent','label'],rows=rows)
   assert len(plan['changes'])==1500
   assert len(apply(request)['items'])==500
   content=call(owner,'products-export',dict(format='xlsx'))
   x=upload('catalog.xlsx',content)
   assert len(x['rows'])==1500
   assert not preview(map=list(data()['fields']),rows=x['rows'])[1]['changes']
   assert not apply(preview('undo')[0])['items']
   print('500 models, 1000 variants, XLSX round trip, rollback OK')
  cols=['sku','title','price','stock','group','parent','label','published']
  source='Код;Название;Цена;Наличие;Адрес категории;Артикул модели;Вариант;Опубликован\r\nV-01;;500;Под заказ;;001;Синий;\r\n001;Шкаф;1000,25;В наличии;mebel;;;Да\r\n2;=тест;50;;;;;\r\n'
  upload('bad.csv',b'Code;Price\n001;"12',400)
  raw=upload('stock.csv',source.encode('utf-8-sig'))
  assert len(raw['rows'])==3
  spec,check=preview(map=cols,rows=raw['rows'])
  assert not data()['items'] and len(check['changes'])==3
  preview(map=cols,rows=raw['rows']+[['v-01']],status=400)
  preview(map=['sku','sku'],rows=[['a','b']],status=400)
  preview(map=cols,rows=raw['rows']+[['Z','Ошибка','-1']],status=400)
  apply(dict(spec,token='wrong'),409)
  assert not data()['items']
  result=apply(spec)
  assert result['undo'] and len(result['items'])==2 and not result['items'][1]['published']
  assert result['items'][0]['variants'][0]['sku']=='V-01'
  assert 'productUndo' not in state(owner)
  apply(spec,409)
  for fmt in ['csv','xlsx']:
   body=call(owner,'products-export',dict(format=fmt))
   if fmt=='csv':assert "'=тест" in body.decode('utf-8-sig')
   if fmt=='xlsx':
    assert zipfile.ZipFile(io.BytesIO(body)).testzip() is None
    if '--excel' in sys.argv:
     import openpyxl
     book=openpyxl.load_workbook(io.BytesIO(body))
     assert book.active['A2'].value=='001' and book.active['C2'].value==1000.25
     assert book.active['B4'].data_type=='s'
     temp=io.BytesIO();book.save(temp)
     assert upload('office.xlsx',temp.getvalue())['rows'][0][0]=='001'
     book.active['C2']='=2+2';temp=io.BytesIO();book.save(temp)
     upload('formula.xlsx',temp.getvalue(),400)
   parsed=upload('roundtrip.'+fmt,body)
   assert parsed['headers']==list(data()['fields'].values())
   assert not preview(map=list(data()['fields']),rows=parsed['rows'])[1]['changes']
  print('CSV, XLSX, mapping, duplicate and validation checks OK',flush=True)
  partial,_=preview(map=['sku','price','title'],rows=[['001','1200',''],['v-01','700']])
  updated=apply(partial)
  assert updated['items'][0]['title']=='Шкаф' and updated['items'][0]['variants'][0]['price']=='700'
  old=updated['items']
  bulk,_=preview('edit',ids=[old[0]['id']],fields=dict(percent='-10',variants=True,published=False,stock='order'))
  edited=apply(bulk)
  assert edited['items'][0]['price']=='1080' and edited['items'][0]['variants'][0]['price']=='630'
  assert not edited['items'][0]['published']
  undo,_=preview('undo')
  assert apply(undo)['items']==old and not data()['undo']
  preview('undo',status=400)
  print('Partial updates, batch prices, flags, variants, stale revision, undo OK',flush=True)
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page();page.set_default_timeout(6000);errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
    def proof():
     page.fill('dialog input[name=password]',pw);page.click('dialog button.primary')
    page.goto(base+'/admin');page.fill('[name=password]',pw);page.click('.login button')
    page.click('nav [data-view=products]')
    page.click('[data-job=import]')
    page.set_input_files('#batch-work input[type=file]',dict(name='items.csv',mimeType='text/csv',buffer='Код;Цена\n001;1450'.encode()))
    page.locator('#batch-columns select').first.select_option('sku')
    page.click('#batch-check');page.wait_for_selector('#batch-preview b:text-is("1450")')
    page.click('#batch-apply');proof()
    page.wait_for_selector('#goods-items small:text-matches("1450")')
    page.click('[data-job=edit]');page.click('#batch-all');page.fill('[data-batch=percent]','10')
    page.click('#batch-check');page.wait_for_selector('#batch-preview b:text-is("1595")')
    page.set_viewport_size(dict(width=390,height=844))
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    page.click('#batch-apply');proof()
    page.wait_for_selector('#goods-items small:text-matches("1595")')
    page.click('[data-job=undo]');page.click('#batch-apply');proof()
    page.wait_for_selector('#goods-items small:text-matches("1450")')
    with page.expect_download() as dl:
     page.click('[data-job=xlsx]');proof()
    assert dl.value.suggested_filename=='products.xlsx'
    assert not errors,errors
    browser.close();print('Browser mapping, import, edit, undo, download and mobile OK')
 finally:
  proc.terminate();proc.wait();log.close()
