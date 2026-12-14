"""Run from project directory with Python requests, against an empty disposable copy. Default SQLite; set SERVICE_CMS_STORAGE=json for minimal PHP."""
import os,re,subprocess,time,requests, tempfile, shutil, pathlib
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy(); base='http://127.0.0.1:18765'; log=open(root/'test-http.log','w')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 proc=subprocess.Popen(['php','-S','127.0.0.1:18765','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
 try:
  time.sleep(.6); r=requests.get(base); assert r.ok and '<form' not in r.text and 'Set-Cookie' not in r.headers; assert requests.get(base+'/stiralnye-mashiny').ok; assert requests.get(base+'/admin?api=state').status_code==401; assert requests.get(base+'/storage/local-dev.json').status_code==404
  print('Public pages, no cookies/forms, protected storage/API: OK')
  sess=requests.Session(); r=sess.get(base+'/admin'); csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1]; r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'}); assert 'id="app"' in r.text; csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]; headers={'X-CSRF-Token':csrf}; assert sess.post(base+'/admin?api=settings',json={}).status_code==403
  def api(a,data=None,id='',status=200):
   r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data or {}}); assert r.status_code==status,(r.status_code,r.text); return r.json()
  def state():return sess.get(base+'/admin?api=state').json()
  d=state(); assert 'auth' not in d and len(d['pages'])==37
  print('Login, CSRF, private credentials: OK')
  d=api('category-save',{'title':'Холодильники','slug':'holodilniki','description':'Ремонт холодильников','enabled':True})['state']; cat=next(x for x in d['categories'] if x['slug']=='holodilniki'); pages=[r for r in d['pages'] if r['draft']['category']==cat['id']]; assert len(pages)==5 and all(not r['published'] for r in pages); row=next(x for x in pages if x['draft']['slug']=='obzor'); p=row['draft']; p['blocks'][0]['title']='Ремонт холодильников'; r=sess.post(base+'/admin?api=preview',headers=headers,json={'page':p,'id':row['id']}); assert r.ok and 'Ремонт холодильников' in r.text and '<form' not in r.text
  api('page-save',p,row['id']); assert requests.get(base+'/holodilniki').status_code==404; api('page-publish',p,row['id']); assert 'Ремонт холодильников' in requests.get(base+'/holodilniki').text
  print('Category with five draft pages, preview, publication: OK')
  p['blocks'][0]['title']='Новый заголовок'; api('page-save',p,row['id']); assert 'Новый заголовок' not in requests.get(base+'/holodilniki').text; assert state()['pages'][-5]['history']; api('page-publish',p,row['id']); assert 'Новый заголовок' in requests.get(base+'/holodilniki').text
  d=api('price-save',{'title':'Диагностика холодильника','price':'500 ₽','note':'Условия','category':cat['id']})['state']; price=d['prices'][-1]; next(b for b in p['blocks'] if b['type']=='price')['priceIds']=[price['id']]; api('page-publish',p,row['id']); assert '500 ₽' in requests.get(base+'/holodilniki').text; price['price']='700 ₽'; api('price-save',price,price['id']); assert '700 ₽' in requests.get(base+'/holodilniki').text
  api('template-save',{'title':'Тест','page':p}); assert len(state()['templates'])==1
  print('Draft isolation, revision history, shared prices, templates: OK')
  from png_fixture import png_rgb
  png=png_rgb(1,1); r=sess.post(base+'/admin?api=upload',headers=headers,files={'image':('test.png',png,'image/png')}); assert r.ok,r.text; m=r.json()['media']; assert requests.get(base+m['path']).ok
  settings=state()['settings']; settings['phone']='+7 999 123-45-67'; api('settings',settings); assert 'tel:+79991234567' in requests.get(base).text; settings['live']=True; api('settings',settings); assert 'noindex' not in requests.get(base).text; settings['live']=False; api('settings',settings); assert 'Disallow: /' in requests.get(base+'/robots.txt').text
  print('Image upload, global phone, independent indexing toggle: OK')
  d=api('catalog-save',{'type':'cards','category':cat['id'],'title':'Сервис холодильника','text':'Описание'})['state']; entry=d['catalog'][-1]; next(b for b in p['blocks'] if b['type']=='cards')['catalog']=True; p['blocks'][0]['variant']='outline'; api('page-publish',p,row['id']); html=requests.get(base+'/holodilniki').text; assert 'Сервис холодильника' in html and 'variant-outline' in html and 'data-edit-field' not in html; assert 'Сервис холодильника' not in requests.get(base).text; entry['title']='Уточнённая услуга'; api('catalog-save',entry,entry['id']); assert 'Уточнённая услуга' in requests.get(base+'/holodilniki').text
  preview=sess.post(base+'/admin?api=preview',headers=headers,json={'page':p,'id':row['id']}); assert 'data-edit-field="title"' in preview.text and 'data-edit-block' in preview.text
  home=state()['pages'][0]; api('menu-save',{'menu':[{'page':home['id'],'label':'Старт','children':[{'page':row['id'],'label':'Холодильники меню'}]}]}); assert 'Холодильники меню' in requests.get(base).text; api('menu-save',{'menu':[{'page':'fake','children':[]}]},status=400)
  print('Catalog filtering, style variants, preview edit hooks, nested navigation: OK')
  # v0.4: media metadata, inline card hooks, redirect tracking (including category renames)
  api('media-save',{'title':'Фото холодильника','folder':'Холодильники'},m['id']); assert state()['media'][-1]['folder']=='Холодильники'
  card=next(b for b in p['blocks'] if b['type']=='cards'); card['items']=[{'title':'Локальная карточка','text':'Локальное описание','image':'','link':''}]; api('page-publish',p,row['id']); preview=sess.post(base+'/admin?api=preview',headers=headers,json={'page':p,'id':row['id']}); assert 'data-edit-item="0"' in preview.text and 'data-edit-item="1"' not in preview.text
  child=next(r for r in state()['pages'] if r['draft']['category']==cat['id'] and r['draft']['slug']=='uslugi'); cp=child['draft']; api('page-publish',cp,child['id']); cp['slug']='remont'; api('page-save',cp,child['id']); assert requests.get(base+'/holodilniki/uslugi',allow_redirects=False).status_code==200; api('page-publish',cp,child['id']); rr=requests.get(base+'/holodilniki/uslugi',allow_redirects=False); assert rr.status_code==301 and rr.headers['Location']=='/holodilniki/remont'
  cat['slug']='holod'; api('category-save',cat,cat['id']); rr=requests.get(base+'/holodilniki/uslugi',allow_redirects=False); assert rr.status_code==301 and rr.headers['Location']=='/holod/remont'; assert 'aria-current="page"' in requests.get(base+'/holod/remont').text
  api('redirect-delete',{'from':'/holodilniki/uslugi'}); assert requests.get(base+'/holodilniki/uslugi').status_code==404
  cat['slug']='holodilniki'; api('category-save',cat,cat['id']); assert requests.get(base+'/holodilniki').ok
  import json
  legal=state()['settings']; legal.update({'name':'Тестовый сайт','phone':'+79991234567','provider':'Тест','status':'самозанятый','city':'Тест','hours':'Тест','address':'Тест','terms':'Тест','privacy':'Тест','baseUrl':'https://example.test','live':True,'demoReview':'ПРОВЕРЕНО'}); api('settings',legal); html=requests.get(base+'/holodilniki/remont').text; ld=json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',html)[1]); assert ld['@type']=='BreadcrumbList' and ld['itemListElement'][-1]['item']=='https://example.test/holodilniki/remont'; legal['live']=False; api('settings',legal); assert 'application/ld+json' not in requests.get(base+'/holodilniki/remont').text
  print('Media metadata, local inline card hooks, breadcrumbs, chained category/page changes, redirect removal: OK')
  # The ZIP/GD branches run only if the extensions are available.
  if 'zip' in subprocess.check_output(['php','-m'],text=True).splitlines():
   backup=sess.post(base+'/admin?api=backup',headers=headers,json={}); assert backup.ok,backup.text
   assert 'bazaltix-cms-backup-' in backup.headers['Content-Disposition']
   assert not list((root/'storage').glob('backup-*'))
   photo=root/'public'/m['path'].lstrip('/')
   original=photo.read_bytes()
   try:
    with photo.open('wb') as out:out.truncate(5_000_001)
    failed=sess.post(base+'/admin?api=backup',headers=headers,json={})
    assert failed.status_code==400 and 'офлайн' in failed.json()['error'],failed.text[:200]
    assert not list((root/'storage').glob('backup-*'))
   finally:photo.write_bytes(original)
   before=state(); checked=sess.post(base+'/admin?api=backup-check',headers=headers,files={'backup':('site.zip',backup.content,'application/zip')}); assert checked.ok,checked.text; assert checked.json()['checked']['pages']==len(before['pages']) and state()==before
   badcheck=sess.post(base+'/admin?api=backup-check',headers=headers,files={'backup':('bad.zip',b'invalid','application/zip')}); assert badcheck.status_code==400 and state()==before
   api('catalog-delete',{},entry['id']); assert 'Уточнённая услуга' not in requests.get(base+'/holodilniki').text
   r=sess.post(base+'/admin?api=restore',headers=headers,files={'backup':('site.zip',backup.content,'application/zip')}); assert r.ok,r.text; assert 'Уточнённая услуга' in requests.get(base+'/holodilniki').text; assert not state()['settings']['live']
   bad=sess.post(base+'/admin?api=restore',headers=headers,files={'backup':('bad.zip',b'invalid','application/zip')}); assert bad.status_code==400; print('ZIP export/restore and invalid archive: OK')
  else: print('ZIP extension absent: skipped archive integration')
  api('page-unpublish',{},row['id']); assert requests.get(base+'/holodilniki').status_code==404
  print('Unpublish: OK')
 finally:
  proc.terminate();proc.wait();log.close()
