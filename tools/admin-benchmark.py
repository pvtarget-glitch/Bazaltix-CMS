#!/usr/bin/env python3
"""Isolated SQLite benchmark: authenticated compact editor and public requests."""
import argparse, concurrent.futures, json, os, pathlib, re, shutil, signal, socket, statistics, subprocess, tempfile, time
import requests
from benchmark import SEED

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--memory-limit',choices=['128M','256M','512M'],default='128M');p.add_argument('--workers',type=int,choices=[1,4],default=4);p.add_argument('--requests',type=int,choices=range(5,101),default=20,metavar='5..100');a=p.parse_args()
 if subprocess.run(['php','-r','exit(in_array("sqlite",PDO::getAvailableDrivers(),true)?0:2);']).returncode:p.error('PDO SQLite required')
 if a.workers>1 and os.name!='posix':p.error('Use --workers 1 on non-POSIX systems')
 src=pathlib.Path(__file__).resolve().parents[1];env=os.environ.copy();env.pop('SERVICE_CMS_STORAGE',None);env.pop('PHP_CLI_SERVER_WORKERS',None)
 if a.workers>1:env['PHP_CLI_SERVER_WORKERS']=str(a.workers)
 print(f'Isolated SQLite admin benchmark, requested PHP development workers={a.workers}, limit={a.memory_limit}',flush=True)
 failures=0
 with tempfile.TemporaryDirectory(prefix='cms-admin-bench-') as tmp:
  root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','__pycache__','*.log'));(root/'storage').mkdir(mode=0o700);shutil.copy2(src/'storage/.htaccess',root/'storage/.htaccess')
  pw='benchmark-only-password-123';subprocess.run(['php','setup.php'],cwd=root,env=env,input=pw+'\n',text=True,check=True,stdout=subprocess.DEVNULL)
  # Benchmark editor data operations, excluding human confirmation time.
  (root/'storage/security-policy.json').write_text('{"idle":30,"absolute":12,"protectPrices":false,"protectSensitive":false}');(root/'storage/security-policy.json').chmod(0o600)
  for n in (150,300,500):
   seeded=subprocess.run(['php','-d','memory_limit=512M','-r',SEED,'--',str(n),'15',str(n//5)],cwd=root,env=env,text=True,capture_output=True,check=True,timeout=120);r=json.loads(seeded.stdout)
   with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
   base=f'http://127.0.0.1:{port}';logpath=pathlib.Path(tmp)/'server.log'
   with logpath.open('w') as log:
    proc=subprocess.Popen(['php','-d','memory_limit='+a.memory_limit,'-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log,start_new_session=os.name=='posix')
    try:
     sess=requests.Session();sess.trust_env=False
     for _ in range(100):
      try: sess.get(base,timeout=.2);break
      except requests.RequestException:time.sleep(.03)
     login=sess.get(base+'/admin',timeout=10);token=re.search(r'name="csrf" value="([a-f0-9]+)"',login.text)[1]
     login=sess.post(base+'/admin',data={'csrf':token,'action':'login','password':pw},timeout=15);csrf=re.search(r'name="csrf-token" content="([a-f0-9]+)"',login.text)[1];headers={'X-CSRF-Token':csrf}
     def call(action,data=None):
      t=time.perf_counter();url=base+'/admin?compact=1&api='+action
      q=sess.get(url,timeout=30) if data is None else sess.post(url,json=data,headers=headers,timeout=30)
      q.raise_for_status();return q.json(),round((time.perf_counter()-t)*1000,2),len(q.content)
     state,ms,size=call('state');r['compact_state_ms']=ms;r['compact_state_mib']=round(size/1048576,3);assert not any(x['history'] for x in state['pages']);assert len(state['trash'])==n//5
     target=state['pages'][-1];rid=target['id'];history,ms,size=call('history',{'kind':'pages','id':rid});r['history_ms']=ms;r['history_bytes']=size;assert len(history['history'])==15
     draft=target['draft'];draft['title']+=' — saved'
     def guest(_):
      with requests.Session() as s:
       s.trust_env=False;t=time.perf_counter();q=s.get(base+r['route'],timeout=30);q.raise_for_status();assert 'Set-Cookie' not in q.headers;return (time.perf_counter()-t)*1000
     with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
      futures=[pool.submit(guest,i) for i in range(a.requests)];result,ms,size=call('page-save',{'id':rid,'data':draft});r['save_ms']=ms;r['save_response_mib']=round(size/1048576,3);times=[f.result() for f in futures]
     r['mixed_public_median_ms']=round(statistics.median(times),2);assert next(x for x in result['state']['pages'] if x['id']==rid)['draft']['title']==draft['title'];assert len(call('history',{'kind':'pages','id':rid})[0]['history'])==15
     current=result['state']
     saved=next(x for x in current['pages'] if x['id']==rid)
     draft['title']+=' v2'
     changed,ms,size=call('page-save',dict(id=rid,data=draft,partial=True,revision=saved['revision'],siteRev=current['rev']))
     assert changed['page']['draft']['title']==draft['title'] and 'state' not in changed
     r['partial_bytes']=size;r['partial_ms']=ms
     usage,ms,_=call('media-usage',{});r['media_usage_ms']=ms
     # Legacy backup must reject large logical archives without reconstructing them.
     if r['payload_mib']>16:
      b=sess.post(base+'/admin?compact=1&api=backup',json={},headers=headers,timeout=30);assert b.status_code==400 and '16' in b.json()['error'];r['legacy_backup_limit']='clean rejection'
     # Exercise trash gap handling on the same large site, preserving other entries.
     result,ms,_=call('page-delete',{'id':rid,'data':{}});r['trash_delete_ms']=ms;assert len(result['state']['trash'])==n//5+1
     result,ms,_=call('page-restore',{'id':rid,'data':{}});r['trash_restore_ms']=ms;assert len(result['state']['trash'])==n//5;assert len(call('history',{'kind':'pages','id':rid})[0]['history'])==15
     r['status']='OK'
    except Exception as e:failures+=1;r['status']='FAIL';r['error']=str(e);r['server_tail']=logpath.read_text(errors='replace')[-1000:]
    finally:
     if os.name=='posix':os.killpg(proc.pid,signal.SIGTERM)
     else:proc.terminate()
     try:proc.wait(timeout=5)
     except subprocess.TimeoutExpired:proc.kill();proc.wait()
   print(json.dumps(r,ensure_ascii=False),flush=True)
 print('Admin benchmark completed. Scenarios with errors:',failures,flush=True);return int(bool(failures))
if __name__=='__main__':raise SystemExit(main())
