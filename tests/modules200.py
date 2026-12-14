"""Profile installation, public visibility, reversibility and the owner workflow."""
import os,subprocess as sp,sys,shutil,requests,re,tempfile,time
from pathlib import Path
src=Path(__file__).resolve().parents[1]
env=os.environ.copy()
env.pop('SERVICE_CMS_STORAGE',None)
pw='only-for-local-tests-4917'
base='http://127.0.0.1:19002'
def php(root,code):
 return sp.check_output(['php','-r','require "core.php";'+code],cwd=root,env=env).decode()
def copy(tmp,name):
 root=Path(tmp)/name
 shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__','vendor'))
 (root/'storage').mkdir()
 shutil.copy2(src/'storage/.htaccess',root/'storage/.htaccess')
 return root
def serve(root):
 return sp.Popen(['php','-S','127.0.0.1:19002','-t','public','router.php'],cwd=root,env=env,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
with tempfile.TemporaryDirectory() as tmp:
 root=copy(tmp,'cli')
 assert php(root,'''require "restore.php";foreach(SITE_PROFILES as $key=>$v){
    $d=installProfile(upgradeState(blankSite()),["profile"=>$key,"content"=>"starter"]);
    $r=validateBackup($d);
    if($r["siteConfig"]!==$d["siteConfig"]||count(publicPages($r))!==1||count($d["media"])||$d["demoContent"]||starterPages($d,$key))exit(1);
 }echo count(SITE_PROFILES);''')=='7'
 sp.run(['php','setup.php','--clean','--modules=products,requests','--theme=orange','--name=Тест'],cwd=root,env=env,text=True,input=pw+'\n',check=True)
 assert php(root,'''$d=readSite();echo count($d["pages"]).$d["settings"]["name"].$d["settings"]["theme"].implode(",",$d["siteConfig"]["modules"]);''')=='1Тестorangeproducts,requests'
 php(root,'''mutate(function($d){
    $d["settings"]["formsEnabled"]="yes";
    $d["products"]=productClean(["enabled"=>true,"groups"=>[],"items"=>[["id"=>id(),"title"=>"Лампа","sku"=>"L-123","slug"=>"lamp","price"=>"400","stock"=>"available","published"=>true]]],$d);
    $d["pages"][0]["draft"]["blocks"]=[block("reviews","Тест отзывов"),block("price","Тест прайса")];
    $d["pages"][0]["published"]=$d["pages"][0]["draft"];return $d;});''')
 proc=serve(root)
 try:
  time.sleep(.5)
  s=requests.Session()
  url=base+'/admin?compact=1&api='
  token=re.search('name="csrf" value="(.*?)"',s.get(base+'/admin').text)[1]
  r=s.post(base+'/admin',data=dict(csrf=token,password=pw,action='login'))
  s.headers['X-CSRF-Token']=re.search('name="csrf-token" content="(.*?)"',r.text)[1]
  def api(action,payload={},status=200):
   args=dict(files={'backup':('site.zip',payload)}) if action=='restore' else dict(json=payload)
   r=s.post(url+action,**args)
   if r.status_code==428:
    grant=api('step-confirm',dict(action=action,password=pw,binding=r.json()['binding']))['grant']
    r=s.post(url+action,**args,headers={'X-Step-Up':grant})
   assert r.status_code==status,(r.status_code,r.text[:300])
   return r.content if action=='backup' else r.json()
  def config():return s.get(url+'modules-list').json()
  def page(path):return requests.get(base+path)
  assert 'name="phone"' in page('/products/lamp').text and 'Тест отзывов' not in page('/').text
  assert s.get(url+'price-audit').status_code==403
  off=dict(profile='company',modules=['team','reviews','prices'],revision=config()['revision'],drafts=True)
  api('modules-save',dict(off,modules=['unknown']),400)
  assert api('modules-save',off)['added']==4
  api('modules-save',off,409)
  assert page('/products/lamp').status_code==404 and page('/team').status_code==404
  assert 'Тест отзывов' in page('/').text and 'Тест прайса' in page('/').text
  assert s.get(url+'products-list').status_code==403
  for action in ('requests-count','analytics-report','products-preview'):api(action,status=403)
  backup=api('backup')
  on=dict(profile='mixed',revision=config()['revision'],modules=['team','products','requests'])
  result=api('modules-save',on)['state']
  assert len(result['pages'])==5 and result['settings']['formsEnabled']=='no'
  assert 'L-123' in page('/products/lamp').text and 'name="phone"' not in page('/products/lamp').text
  assert 'Тест отзывов' not in page('/').text
  assert s.get(url+'products-list').json()['items'][0]['price']=='400'
  restored=api('restore',backup)['state']
  assert restored['siteConfig']['profile']=='company' and page('/products/lamp').status_code==404
  assert 'Тест отзывов' in page('/').text
  print('Profiles, CLI clean start, ZIP schema, API permissions, stale revision, product routes, prices, reviews, CRM off and back OK')
 finally:proc.terminate();proc.wait()
 if '--browser' in sys.argv:
  from playwright.sync_api import sync_playwright
  root=copy(tmp,'web')
  code=sp.check_output(['php','setup.php','--web'],cwd=root,env=env).decode().split()[-1]
  proc=serve(root)
  try:
   time.sleep(.5)
   with sync_playwright() as w:
    b=w.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    p=b.new_page(viewport=dict(width=390,height=844));p.set_default_timeout(6500)
    errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
    p.goto(base+'/admin')
    p.click('#guide-toggle')
    p.select_option('[name=profile]','custom')
    assert p.locator('#setup-custom').is_visible()
    p.select_option('[name=profile]','company')
    p.select_option('[name=theme]','green')
    p.select_option('[name=content]','starter')
    p.fill('[name=name]','Студия маяк')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    p.fill('[name=token]',code);p.fill('[name=password]',pw);p.click('.login button')
    p.wait_for_selector('nav [data-view=modules]')
    assert not p.locator('nav [data-view=products]').count()
    p.click('nav [data-view=modules]');p.select_option('#module-profile','showcase')
    p.check('#module-drafts')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    p.click('#module-save');p.fill('dialog input[name=password]',pw);p.click('dialog button.primary')
    p.wait_for_selector('nav [data-view=products]')
    assert not errors,errors
    assert php(root,'$d=readSite();echo count($d["pages"]).$d["settings"]["name"].$d["settings"]["theme"];')=='7Студия маякgreen'
    p.goto(base+'/');assert 'Студия маяк' in p.inner_text('body') and 'ТехноСервис' not in p.inner_text('body')
    b.close();print('Mobile installer, starter drafts and profile change OK')
  finally:proc.terminate();proc.wait()
