"""Run from release folder. Uses only a temporary installation."""
import os,re,sys,subprocess as sp,requests,time,shutil,tempfile
from pathlib import Path
src=Path(__file__).resolve().parents[1]
env=os.environ.copy()
env.pop('SERVICE_CMS_STORAGE',None)
base='http://127.0.0.1:19210'
keys='repair build auto furniture factory estate beauty photo office landing'.split()
pw='temporary-test-only-926'
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)/'cms'
 shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','vendor','__pycache__'))
 (root/'storage').mkdir()
 shutil.copy2(src/'storage/.htaccess',root/'storage/.htaccess')
 def php(code):
  return sp.check_output(['php','-r','require "core.php";'+code],cwd=root,env=env).decode()
 assert php('''require "restore.php";foreach(industries() as $key=>$v){
    $d=installProfile(upgradeState(blankSite()),["content"=>"industry","industry"=>$key]);
    $r=validateBackup($d);
    if($r["pages"][0]["published"]["blocks"][0]["heroArt"]!==$key||count(publicPages($r))!==($key==="landing"?1:4)||$d["settings"]["live"]||!$d["demoContent"])exit(1);
 }echo count(industries());''')=='10'
 proc=sp.Popen(['php','-S','127.0.0.1:19210','-t','public','router.php'],cwd=root,env=env,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
 try:
  time.sleep(.5)
  def preview(key):return base+'/admin?industryPreview='+key
  assert requests.get(preview('build')).status_code==403
  code=sp.check_output(['php','setup.php','--web'],cwd=root,env=env).decode().split()[-1]
  assert requests.get(preview('missing')).status_code==404
  for key in keys:
   res=requests.get(preview(key));html=res.text
   assert res.ok and 'class="industry-art"' in html and 'noindex' in html and 'no-store' in res.headers.get('Cache-Control',''),(key,res.status_code,html[:200])
   links=set(re.findall(r'href="(/admin\?industryPreview=[^"]+)"',html))
   if key in ['estate','furniture','factory']:
    cat=requests.get(preview(key)+'&section=products').text
    assert 'action="/admin"' in cat and cat.count('class="tile"')==3
    assert requests.get(preview(key)+'&section=products&q=DEMO-'+key.upper()+'-1').text.count('class="tile"')==1
    assert 'DEMO-' in requests.get(preview(key)+'&section=products/'+dict(estate='flat',furniture='desk',factory='box')[key]).text
   assert len(links)==(2 if key=='landing' else 6 if key in ['estate','furniture','factory'] else 5),(key,links)
   for href in links:assert requests.get(base+href.replace('&amp;','&')).ok
  print('All ten isolated previews, routes and ZIP schema OK')
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as w:
    browser=w.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    p=browser.new_page(viewport=dict(width=390,height=844));p.set_default_timeout(7000)
    errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
    for key in keys:
     p.goto(preview(key))
     assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),key
    p.goto(base+'/admin')
    p.click('#guide-toggle')
    p.select_option('[name=content]','industry')
    p.select_option('[name=industry]','furniture')
    assert p.locator('#industry-preview').get_attribute('href').endswith('=furniture')
    with p.expect_popup() as pop:p.click('#industry-preview')
    example=pop.value;example.wait_for_selector('.industry-art')
    assert 'Мебель по вашим размерам' in example.inner_text('h1')
    example.close()
    p.fill('[name=token]',code);p.fill('[name=password]',pw);p.fill('[name=name]','Тест мебели');p.click('.login button')
    p.click('nav [data-view=industries]');p.wait_for_selector('[data-industry=auto]')
    assert p.locator('[data-industry]').count()==10
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    before=requests.get(base).text
    assert 'Тест мебели' in before and 'Мебель по вашим размерам' in before
    assert requests.get(preview('repair')).status_code==403
    def add():
     p.click('[data-industry=auto]');p.fill('dialog input[name=password]',pw);p.click('dialog button.primary')
    add()
    p.wait_for_selector('#messages .success')
    assert php('echo count(readSite()["pages"]);')=='8'
    assert requests.get(base+'/demo-auto').status_code==404 and requests.get(base).text==before
    p.click('nav [data-view=industries]');add();p.wait_for_selector('#messages .error')
    assert php('echo count(readSite()["pages"]);')=='8'
    assert not errors,errors
    browser.close();print('Mobile gallery, installation, draft-only import and duplicate rejection OK')
 finally:proc.terminate();proc.wait()
