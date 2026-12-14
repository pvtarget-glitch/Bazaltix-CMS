"""Synthetic form requests, never use real customers' data. Full SQLite branch in --release."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,socket,sqlite3,json,io,zipfile
src=pathlib.Path(__file__).resolve().parents[1]
# Validation can be tested without PDO SQLite.
unit=r'''require "core.php"; $d=upgradeState(blankSite()); $d["auth"]=password_hash("test-only-password-123",PASSWORD_DEFAULT);
$x=&$d["settings"];foreach(["name"=>"Test","phone"=>"+70000000000","provider"=>"Test operator","status"=>"самозанятый","city"=>"Test","hours"=>"Test","address"=>"Test","terms"=>"Test","privacy"=>"Test policy","ownerEmail"=>"owner@example.test","privacyEmail"=>"privacy@example.test","logRetention"=>"Test logs","consentText"=>"Test consent","formsReview"=>"ПРОВЕРЕНО","formsEnabled"=>"yes","retentionDays"=>"1"] as $k=>$v)$x[$k]=$v;unset($x);
$p=$d["pages"][0]["published"]; $b=cleanBlock(["type"=>"form","title"=>"Test form","formName"=>true]);$p["blocks"][]=$b;$d["pages"][0]["published"]=$p;$d=publicProjection($d);$now=time();$nonce=str_repeat("a",32);$post=["page"=>$p["id"],"block"=>$b["id"],"issued"=>(string)$now,"nonce"=>$nonce,"signature"=>formToken($d,$p,$b,$now,$nonce),"phone"=>"+70000000000","name"=>"Test","consent"=>"yes","message"=>"NOT COLLECTED"];
$r=validateRequest($post,$d,$now);if($r["message"]!==""||$r["name"]!=="Test"||$r["expires"]!==$now+86400)throw new Exception("fields");
foreach([["consent"=>""],["signature"=>str_repeat("0",64)],["phone"=>"123"],["website"=>"bot"],["phone"=>["x"]]] as $v){$failed=false;try{validateRequest(array_replace($post,$v),$d,$now);}catch(RuntimeException $e){$failed=true;}if(!$failed)throw new Exception("bad accepted");}
$empty=$d;foreach(["provider","status","address","privacy","ownerEmail","privacyEmail","logRetention","consentText","formsReview"] as $k)$empty["settings"][$k]="";$fallback=$post;if(!formAccepts($empty["settings"],true)||formAccepts($empty["settings"],false)||!formAccepts($d["settings"],false))throw new Exception("local/public policy gate");$fallback["signature"]=formToken($empty,$p,$b,$now,$nonce);$rr=validateRequest($fallback,$empty,$now);if($rr["operator"]!==""||$rr["consent"]!==effectiveConsent($empty["settings"]))throw new Exception("independent consent");$old=$d;$d["settings"]["consentText"]="Changed";$failed=false;try{validateRequest($post,$d,$now);}catch(RuntimeException $e){$failed=true;}if(!$failed)throw new Exception("old consent accepted");$d=$old;$d["settings"]["formsEnabled"]="no";$failed=false;try{validateRequest($post,$d,$now);}catch(RuntimeException $e){$failed=true;}if(!$failed)throw new Exception("disabled accepted");echo "Form validation, local/public document gate, field minimization, consent/config signature, disabled rejection: OK\n";'''
subprocess.run(['php','-r',unit],cwd=src,check=True)
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 env=os.environ.copy();pw='test-only-password-123';is_json=env.get('SERVICE_CMS_STORAGE')=='json'
 subprocess.run(['php','setup.php'],cwd=root,input=pw+'\n',text=True,env=env,check=True)
 # Explicit legacy policy for feature-focused disposable fixture; secure defaults are tested separately.
 (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 base=f'http://127.0.0.1:{port}';endpoint=base+'/?submit-form=1'
 with open(root/'test-http.log','w') as log:
  proc=subprocess.Popen(['php','-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
  try:
   for _ in range(100):
    try: requests.get(base,timeout=.2);break
    except requests.RequestException:time.sleep(.03)
   assert requests.get(endpoint).status_code==405
   assert requests.post(endpoint,data={'phone':'+70000000000','consent':'yes'}).status_code==400
   public=requests.get(base);assert '<form' not in public.text and 'Set-Cookie' not in public.headers
   sess=requests.Session();r=sess.get(base+'/admin');csrf=re.search(r'name="csrf" value="([a-f0-9]+)"',r.text)[1];r=sess.post(base+'/admin',data={'csrf':csrf,'action':'login','password':pw});csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1];headers={'X-CSRF-Token':csrf}
   def api(a,data=None,id='',status=200,extra=None):
    r=sess.post(base+'/admin?compact=1&api='+a,headers=headers,json=extra if extra is not None else {'id':id,'data':data or {}});assert r.status_code==status,(r.status_code,r.text);return r.json()
   def state():return sess.get(base+'/admin?api=state&compact=1').json()
   d=state();x=d['settings'];assert x['formsEnabled']=='no';x['formsEnabled']='yes';api('settings',x,status=400 if is_json else 200);x['formsEnabled']='no';api('settings',x)
   p=d['pages'][0]['draft'];pid=d['pages'][0]['id'];p['blocks'].append({'type':'form','title':'Тест заявки','formName':True,'formMessage':False,'visible':True});p=next(r['draft'] for r in api('page-publish',p,pid)['state']['pages'] if r['id']==pid)
   assert '<form' not in requests.get(base).text
   preview=sess.post(base+'/admin?api=preview',headers=headers,json={'page':p,'id':pid});assert preview.ok and '<fieldset disabled>' in preview.text and 'name="signature"' not in preview.text
   assert requests.post(base+'/admin?api=requests-list',json={}).status_code==401
   assert sess.post(base+'/admin?api=requests-list',json={}).status_code==403
   if not is_json:
    cfg=root/'storage/notifications.json';cfg.write_text(json.dumps({'email_enabled':True,'email':'admin@example.test','events':['request-new']}));cfg.chmod(0o600)
    x['formsEnabled']='yes';api('settings',x);h=requests.get(base).text
    assert 'name="phone"' in h and 'Это базовый текст' in h and 'name="consent" value="yes" required' in h
    payload={**dict(re.findall(r'<input type="hidden" name="(page|block|issued|nonce|signature)" value="([a-f0-9]+)"',h)), 'phone':'+70000000000','consent':'yes'}
    assert requests.post(endpoint,data=payload).ok
    rows=api('requests-list',extra={})['rows'];assert len(rows)==1 and 'Это базовый текст' in rows[0]['consent'] and not rows[0]['operator']
    queue=json.loads((root/'storage/notification-queue.json').read_text());assert len(queue['rows'])==1 and queue['rows'][0]['event']=='request-new' and '+70000000000' not in json.dumps(queue)
    api('requests-delete',extra={'id':rows[0]['id']})
    x['formsEnabled']='no';api('settings',x)
    print('Independent form enable with empty legal fields, baseline consent evidence: OK')
   x.update({'name':'Тест','phone':'+70000000000','provider':'Тестовый оператор','status':'самозанятый','city':'Тест','hours':'Тест','address':'Тест','terms':'Тест','privacy':'Тестовая политика','ownerEmail':'owner@example.test','privacyEmail':'privacy@example.test','logRetention':'7 дней (тест)','consentText':'Отдельное тестовое согласие','retentionDays':'1','formsReview':'ПРОВЕРЕНО','formsEnabled':'yes'})
   if is_json:
    api('settings',x,status=400);print('Disabled by default, hidden even if published, inert preview, auth/CSRF, SQLite required: OK (JSON; submit storage not tested)');
   else:
    api('settings',x);html=requests.get(base);assert html.ok and 'Set-Cookie' not in html.headers and 'no-store' in html.headers['Cache-Control'];assert 'Тест заявки' in html.text and 'name="message"' not in html.text and 'name="consent" value="yes" required' in html.text
    def postdata():
     h=requests.get(base).text;return {**dict(re.findall(r'<input type="hidden" name="(page|block|issued|nonce|signature)" value="([a-f0-9]+)"',h)), 'phone':'+70000000000','name':'Synthetic test','consent':'yes'}
    payload=postdata();assert len(payload)==8
    for v in [{'consent':''},{'signature':'0'*64},{'website':'bot'},{'phone':'123'}]:assert requests.post(endpoint,data={**payload,**v}).status_code==400
    assert requests.post(endpoint,data=payload,headers={'Sec-Fetch-Site':'cross-site'}).status_code==400
    r=requests.post(endpoint,data=payload);assert r.ok and 'Заявка принята' in r.text and 'Set-Cookie' not in r.headers
    assert requests.post(endpoint,data=payload).status_code==400
    rows=api('requests-list',extra={})['rows'];assert len(rows)==1 and rows[0]['name']=='Synthetic test' and rows[0]['consent']=='Отдельное тестовое согласие'
    assert 'Synthetic test' not in json.dumps(state(),ensure_ascii=False) and 'Synthetic test' not in requests.get(base).text
    if 'zip' in subprocess.check_output(['php','-m'],text=True).splitlines():
     r=sess.post(base+'/admin?api=backup',headers=headers,json={});assert r.ok;assert b'Synthetic test' not in zipfile.ZipFile(io.BytesIO(r.content)).read('site.json')
    api('requests-delete',extra={'id':rows[0]['id']});assert api('requests-list',extra={})['total']==0;assert requests.post(endpoint,data=payload).status_code==400
    old=postdata();x['consentText']='Новая редакция согласия';api('settings',x);assert requests.post(endpoint,data=old).status_code==400
    old=postdata();p['blocks'][-1]['visible']=False;api('page-publish',p,pid);assert requests.post(endpoint,data=old).status_code==400 and '<form' not in requests.get(base).text
    p['blocks'][-1]['visible']=True;api('page-publish',p,pid);old=postdata();x['formsEnabled']='no';api('settings',x);assert requests.post(endpoint,data=old).status_code==400 and '<form' not in requests.get(base).text
    x['formsEnabled']='yes';api('settings',x);assert requests.post(endpoint,data=postdata()).ok
    with sqlite3.connect(root/'storage/site.sqlite') as db:db.execute('UPDATE form_requests SET expires=0')
    assert api('requests-list',extra={})['total']==0
    assert 'owner@example.test' in requests.get(base+'/legal').text
    print('Real SQLite: submission, authorization, consent evidence, replay after deletion, stale consent, hidden/off, backup exclusion, expiry: OK')
  finally:proc.terminate();proc.wait()
