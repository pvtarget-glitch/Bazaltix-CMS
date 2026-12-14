"""Bazaltix CMS geometry integration test (requires working loopback access)."""
import os,subprocess,time,tempfile,shutil,pathlib
from playwright.sync_api import sync_playwright
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__'))
 (root/'storage').mkdir(mode=0o700,exist_ok=True);shutil.copy2(src/'storage'/'.htaccess',root/'storage'/'.htaccess')
 env=os.environ.copy();base='http://127.0.0.1:19280';subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:19280','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5)
   with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--no-proxy-server'])
    page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(base+'/admin',timeout=8000);page.locator('main.login form input[name=password]').fill('test-only-password-123',timeout=5000);page.locator('main.login form').get_by_role('button',name='Войти',exact=True).click()
    page.locator('aside nav').wait_for(timeout=10000)
    page.set_default_timeout(25000)
    page.on('dialog',lambda d:d.accept('Секция студии') if d.type=='prompt' else d.accept())
    page.locator('aside nav [data-view=pages]').click()
    page.locator('[data-action=edit]').first.click()
    page.click('[data-canvas=wide]')
    f=page.frame_locator('#preview')
    hero=f.locator('.type-hero').first
    def shot(name):
     if 'SHOTS' in os.environ:page.screenshot(path=os.environ['SHOTS']+'/'+name+'-280.png')
    def coords(el):
     el.scroll_into_view_if_needed()
     b=el.bounding_box()
     return b['x']+b['width']/2,b['y']+b['height']/2
    def gesture(el,dx,dy,cancel=False):
     x,y=coords(el)
     page.mouse.move(x,y)
     page.mouse.down()
     page.mouse.move(x+dx,y+dy,steps=8)
     if cancel:page.keyboard.press('Escape')
     page.mouse.up()
    def data(i=0):return page.evaluate('i=>editor.blocks[i]',i)
    w=hero.locator('.resize-x')
    h=hero.locator('.resize-y')
    w.wait_for()
    assert not f.locator('script[src="/assets/site.js"]').count()
    start=data()
    gesture(w,-70,0,True)
    assert data()==start
    gesture(w,-70,0)
    width=int(data()['sectionWidth'])
    print('Width',width)
    assert 75<width<100 and page.evaluate('editing.undo.length')==1
    page.click('[data-canvas=undo]')
    f.locator('.type-hero:not(.has-sectionWidth) .resize-x').first.wait_for()
    assert data()==start
    gesture(h,0,48)
    assert int(data()['minHeight'])>100
    h.press('Enter')
    page.fill('.size-panel [name=sectionWidth]','84')
    page.fill('.size-panel [name=minHeight]','510')
    page.fill('.size-panel [name=padTop]','42')
    page.fill('.size-panel [name=phoneWidth]','90')
    page.fill('.size-panel [name=phoneHeight]','310')
    shot('sizes')
    page.click('.size-panel button.primary')
    f.locator('.has-sectionWidth').first.wait_for()
    assert data()['padTop']==42
    assert hero.evaluate('e=>getComputedStyle(e).minHeight')=='510px'
    shot('editor')
    hero.click(button='right',position={'x':24,'y':20})
    page.click('[data-op=copy]')
    second=f.locator('[data-edit-block]').nth(1)
    original=data(1)
    second.click(button='right',position={'x':28,'y':22})
    shot('context')
    page.click('.style-parts [data-op=size]')
    assert data(1)['sectionWidth']=='84'
    for k in ['text','title','image','items','bg','id','type']:
     assert original.get(k)==data(1).get(k),k
    print('Scoped paste OK')
    page.click('[data-screen=mobile]')
    f.locator('.has-phoneWidth').first.wait_for()
    assert hero.evaluate('e=>getComputedStyle(e).minHeight')=='310px'
    w.press('ArrowLeft')
    assert data()['phoneWidth']=='89' and data()['sectionWidth']=='84'
    page.click('[data-screen=desktop]')
    w.wait_for()
    bars=f.locator('.preview-controls')
    grip=bars.first.locator('.grip')
    grip.evaluate("el=>el.scrollIntoView({block:'start',behavior:'instant'})")
    x,y=coords(grip)
    frame=page.locator('#preview').bounding_box()
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+2,y+7)
    page.mouse.move(x+10,frame['y']+frame['height']-12,steps=4)
    page.wait_for_function('()=>document.querySelector("#preview").contentWindow.scrollY>180',timeout=4000)
    # Follow the same target after the automatic edge scroll.
    page.mouse.move(x,frame['y']+frame['height']/2)
    box=second.bounding_box()
    page.mouse.move(box['x']+60,box['y']+box['height']*.75)
    page.mouse.up()
    page.wait_for_function('id=>editor.blocks[1].id===id',arg=start['id'],timeout=5500)
    print('Move below OK')
    page.click('[data-canvas=undo]')
    f.locator('.type-hero.has-sectionWidth').first.wait_for()
    assert data()['id']==start['id']
    page.click('[data-canvas=wide]')
    page.click('[data-action=publish]')
    proof=page.locator('dialog.step-proof')
    def confirm_step(text):
     proof.or_(page.get_by_text(text,exact=True)).first.wait_for()
     if proof.is_visible():
      proof.locator('[name=password]').fill('test-only-password-123')
      proof.get_by_role('button',name='Подтвердить').click()
     page.get_by_text(text,exact=True).wait_for(state='attached')
    confirm_step('Страница опубликована.')
    guest=browser.new_page()
    guest.goto(base+'/')
    assert guest.locator('script[src="/assets/site.js"]').count()==1
    public=guest.locator('.type-hero').first
    for vw,expected,minimum in [(1440,84,510),(390,89,310),(320,89,310)]:
     guest.set_viewport_size(dict(width=vw,height=800))
     actual=public.evaluate("""e=>{const p=e.parentNode,s=getComputedStyle(p);return e.getBoundingClientRect().width*100/(p.clientWidth-parseFloat(s.paddingRight)-parseFloat(s.paddingLeft))}""")
     assert abs(actual-expected)<1,(vw,actual)
     assert public.evaluate('e=>parseInt(getComputedStyle(e).minHeight)')==minimum
     assert guest.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    assert not guest.locator('.section-grip,.preview-controls').count()
    assert not errors,errors
    print('Geometry: cancel, undo, exact sizes, selective style, mobile settings, drag and published page OK')
    browser.close()
  finally:
   proc.terminate();proc.wait()
