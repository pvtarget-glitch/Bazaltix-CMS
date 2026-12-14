"""Exercise no-SSH installation in a disposable copy. Python requests required."""
import os,re,subprocess,time,requests,tempfile,shutil,pathlib,secrets
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','install-code.txt','__pycache__'))
 base='http://127.0.0.1:18766'; log=open(root/'test-http.log','w'); proc=subprocess.Popen(['php','-S','127.0.0.1:18766','-t','public','router.php'],cwd=root,stdout=log,stderr=log)
 try:
  time.sleep(.5);sess=requests.Session();r=sess.get(base+'/admin');assert 'name="token"' not in r.text
  csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',r.text)[1]
  payload={'csrf':csrf,'action':'install','password':'test-only-password-456','token':'a'*64}
  r=sess.post(base+'/admin',data=payload);assert 'Неверный код' in r.text
  secret=secrets.token_hex(32); code=root/'storage/install-code.txt';code.write_text(secret+'\n');assert requests.get(base+'/storage/install-code.txt').status_code==404
  r=sess.get(base+'/admin');assert 'name="token"' in r.text and secret not in r.text
  payload['token']=secret;r=sess.post(base+'/admin',data=payload);assert 'id="app"' in r.text and not code.exists()
  r=requests.get(base+'/admin');assert 'name="token"' not in r.text and 'Вход в панель' in r.text
  print('No-code lock, wrong code rejection, private token, installation, token removal: OK')
 finally:proc.terminate();proc.wait();log.close()
