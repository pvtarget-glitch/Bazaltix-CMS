"""Run from project directory with Python requests, against an empty disposable copy. Requires PDO SQLite."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:19371'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 proc=subprocess.Popen(['php','-S','127.0.0.1:19371','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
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
  def data():return owner.get(url+'products-list').json()
  def change(kind,status=200,**opts):
   return call(owner,'products-save',{'revision':data()['revision'],'kind':kind,**opts},status=status)
  def get(path):return requests.get(base+'/products'+path)
  assert get('').status_code==404 and not data()['enabled']
  assert op.get(url+'products-list').status_code==403
  call(op,'products-save',status=403)
  d=state(owner)
  group=change('groups',data=dict(title='Мебель',slug='mebel'))['groups'][0]
  child=change('groups',data=dict(title='Столы',slug='tables',parent=group['id']))['groups'][1]
  change('groups',400,data=dict(group,parent=child['id']),id=group['id'])
  change('groups',400,id=group['id'],remove=True)
  product=dict(title='Стол Сфера',slug='sfera',group=child['id'],sku='S-01',price='12000',old='15000',stock='order',images=[m['path'] for m in d['media'][:2]],specs='Высота: 77 см',popular=True,new=True,seo='SEO Сфера',description='Модель Сфера',published=True)
  item=change('items',data=product)['items'][0]
  change('items',400,data=dict(product,sku='s-01',slug='duplicate'))
  change('items',400,data=dict(product,old='11000'),id=item['id'])
  change('items',400,data=dict(product,images=['/missing']),id=item['id'])
  change('items',409,data=product,revision='stale')
  change('items',data=dict(product,title='Скрытый',slug='hidden',sku='S-02',published=False))
  assert get('/sfera').status_code==404
  change('enabled',value=True)
  assert 'products' not in state(owner) and 'products' not in state(op)
  for path in ('','/mebel','/tables','/sfera'):
   h=get(path);assert h.ok and 'Стол Сфера' in h.text and 'Скрытый' not in h.text,(path,h.status_code,h.text[:150])
  assert get('/hidden').status_code==404
  home=requests.get(base).text
  assert all(k in home for k in ['Популярные товары','Новинки','Акции','/products/sfera'])
  assert get('/sfera').headers['X-Service-Cache']=='HIT'
  html=get('/sfera').text
  assert all(k in html for k in ['S-01','SEO Сфера','12 000 ₽','−20%','77 см','Под заказ',*item['images']])
  call(owner,'settings',dict(data=dict(d['settings'],formsEnabled='yes')))
  def form():
   h=get('/sfera');assert 'name="phone"' in h.text and h.headers['X-Service-Cache']!='HIT'
   return dict(re.findall(r'<input type="hidden" name="(page|block|issued|nonce|signature)" value="([a-f0-9]+)"',h.text),phone='+70000000000',consent='yes')
  endpoint=base+'/?submit-form=1'
  assert requests.post(endpoint,data=form()).ok
  pending=form()
  change('items',id=item['id'],data=dict(item,price='11000'))
  assert requests.post(endpoint,data=pending).status_code==400
  assert '11 000 ₽' in get('/sfera').text
  crm=call(owner,'requests-list',dict(query='S-01'))
  assert crm['total']==1 and crm['rows'][0]['product']['price']=='12000'
  v=dict(label="Синий",sku="BLUE-7",stock="available",price="9900,99",old="12000")
  product=dict(item,price="11000",variants=[v])
  for bad in (dict(v,sku="s-02"),dict(v,price="-1"),dict(v,label=""),dict(v,stock="wrong")):
   change("items",400,id=item["id"],data=dict(product,variants=[bad]))
  change("items",id=item["id"],data=product)
  for n,price in enumerate(["","10700"]):
   change("items",data=dict(item,title="Тумба "+str(n),slug="model-"+str(n),sku="K-"+str(n),price=price,old=""))
  def tiles(**params):
   html=requests.get(base+"/products/mebel",params=params).text
   return re.findall(r'<article class="tile"><a href="([^"]+)"',html)
  variant="/sfera?variant=BLUE-7"
  assert tiles(q="сФеРА СИНИЙ",stock="available",sale="1",max="9900,99")==["/products"+variant]
  assert not tiles(q="blue-7",stock="order") and not tiles(stock="available",min="10000")
  assert not tiles(min="12",max="10") and not tiles(q="Скрытый")
  assert tiles(sort="asc")==["/products"+variant,"/products/model-1","/products/model-0"]
  assert tiles(sort="desc")==["/products/sfera","/products/model-1","/products/model-0"]
  assert len(tiles(q="77 см"))==3 and len(tiles(sort="title"))==3
  assert 'name="phone"' not in get("/sfera?variant=missing").text
  html=get(variant).text
  assert "9 900,99 ₽" in html and "В наличии" in html
  def variant_form():
   return dict(re.findall(r'<input type="hidden" name="(page|block|issued|nonce|signature)" value="([a-f0-9]+)"',get(variant).text),phone="+70000000000",consent="yes",price="1",sku="fake")
  assert requests.post(endpoint,data=variant_form()).ok
  pending=variant_form()
  change("items",id=item["id"],data=dict(product,variants=[dict(v,price="9800")]))
  assert requests.post(endpoint,data=pending).status_code==400
  saved=call(owner,"requests-list",dict(query="BLUE-7"))["rows"][0]["product"]
  assert saved["sku"]=="BLUE-7" and saved["price"]=="9900.99" and saved["title"].endswith("Синий")
  print("Catalog filters, sorting, variant validation, CRM price snapshot and stale variant forms OK")
  archive=call(owner,'backup')
  change('enabled',value=False)
  assert get('').status_code==404 and 'Стол Сфера' not in requests.get(base).text
  assert data()['items'][0]['sku']=='S-01'
  call(owner,'restore',files={'backup':('site.zip',archive)})
  assert get('/sfera').ok and data()['items'][0]['sku']=='S-01'
  assert "9 800 ₽" in get(variant).text
  print('Products: categories, cycles, unique SKU, SEO, gallery, price, hidden products, stale forms, CRM snapshot, cache and ZIP OK')
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page();page.set_default_timeout(7000);errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(base+'/admin');page.fill('[name=password]',pw);page.click('.login button')
    page.click('nav [data-view=products]')
    page.click('[data-action=goods-edit][data-kind=items]:not([data-id])')
    for k,v in dict(title='Тест',slug='test-model',sku='M1',price='999').items():page.fill('#goods-editor [name='+k+']',v)
    page.get_by_text('+ Добавить вариант',exact=True).click()
    for k,v in dict(label="Белый",sku="WHITE",price="899").items():page.fill('#goods-editor [data-offer='+k+']',v)
    page.check('#goods-editor [name=published]');page.click('[data-action=goods-save]')
    page.fill('dialog input[name=password]',pw);page.click('dialog button.primary')
    page.wait_for_selector('#goods-items strong:text-is("Тест")')
    page.fill('#goods-search','M1');assert page.locator('#goods-items .goods-row').count()==1
    page.set_viewport_size(dict(width=390,height=844))
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    page.goto(base+'/products/test-model');page.wait_for_selector('h1:text-is("Тест")')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    page.goto(base+'/products')
    page.fill('.pc-filter [name=q]','white')
    page.click('.pc-filter button')
    page.wait_for_selector('.pc-grid a[href*="variant=WHITE"]')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    page.click('.pc-grid a')
    page.wait_for_selector('.pc-links [aria-current]:text-is("Белый")')
    assert "899 ₽" in page.locator(".pc-money").inner_text()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    page.click('.pc-links a:text-is("Основной")')
    assert "999 ₽" in page.locator(".pc-money").inner_text()
    assert not errors,errors
    browser.close();print('Browser product creation, search and mobile layout OK')
 finally:
  proc.terminate();proc.wait();log.close()
