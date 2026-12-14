"""v0.5 demo content and catalog-page integration. Runs in disposable copy."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib
from html.parser import HTMLParser
src=pathlib.Path(__file__).resolve().parents[1]
class Links(HTMLParser):
 def __init__(self):super().__init__();self.links=set()
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  for k in ('href','src'):
   if a.get(k,'').startswith('/'):self.links.add(a[k])
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();base='http://127.0.0.1:18767'
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S','127.0.0.1:18767','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':'test-only-password-123'});headers={'X-CSRF-Token':re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]}
   def state():return sess.get(base+'/admin?api=state').json()
   def api(a,data,id='',status=200):
    r=sess.post(base+'/admin?api='+a,headers=headers,json={'id':id,'data':data});assert r.status_code==status,(r.status_code,r.text);return r.json()
   d=state();assert len(d['pages'])==37 and len(d['catalog'])==28 and len(d['media'])==9 and len(d['prices'])==8
   cat=d['categories'][0];links=Links()
   for row in d['pages']:
    p=row['published'];path=('/'+cat['slug'] if p['category'] else '')+('/'+p['slug'] if p['slug'] and p['slug']!='obzor' else '') or '/';r=requests.get(base+path);assert r.ok and '<form' not in r.text and 'Set-Cookie' not in r.headers and 'noindex' in r.text and 'tel:' not in r.text,(path,r.status_code);links.feed(r.text)
   for path in links.links:assert requests.get(base+path).ok,path
   print('37 demo pages, all internal links and local assets, no forms/phone/cookies, noindex: OK')
   entry=next(r for r in d['catalog'] if r['type']=='faults');entry['title']='Изменённый симптом';api('catalog-save',entry,entry['id']);assert 'Изменённый симптом' in requests.get(base).text
   old=set(r['id'] for r in state()['pages']);d=api('catalog-page',{'slug':'new-fault'},entry['id'])['state'];row=next(r for r in d['pages'] if r['id'] not in old);assert row['published'] is None and requests.get(base+'/stiralnye-mashiny/new-fault').status_code==404;api('catalog-page',{'slug':'new-fault'},entry['id'],400);row['draft']['blocks'][0]['layout']='reverse';api('page-publish',row['draft'],row['id']);assert 'layout-reverse' in requests.get(base+'/stiralnye-mashiny/new-fault').text
   x=state()['settings'];x.update({'name':'Тест','phone':'+79991234567','provider':'Тест','status':'самозанятый','city':'Тест','hours':'Тест','address':'Тест','terms':'Тест','privacy':'Тест','baseUrl':'https://example.test','live':True,'favicon':d['media'][0]['path']});api('settings',x);assert 'noindex' not in requests.get(base).text;x['demoReview']='ПРОВЕРЕНО';api('settings',x);html=requests.get(base).text;assert 'tel:+79991234567' in html and 'og:image' in html and 'rel="icon"' in html and 'noindex' not in html
   print('Shared homepage catalog, draft generation, collision check, layout, demo review, phone, favicon/Open Graph: OK')
  finally:proc.terminate();proc.wait()
