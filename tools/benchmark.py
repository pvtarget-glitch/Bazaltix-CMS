#!/usr/bin/env python3
"""Benchmark an isolated synthetic copy of Bazaltix CMS, loopback only."""
import argparse, concurrent.futures, json, math, os, pathlib, shutil, socket, statistics, subprocess, tempfile, time, urllib.request
SEED=r'''
require 'core.php';
$n=(int)$argv[1];$hist=(int)$argv[2];$trash=(int)$argv[3];
$d=mutate(function($old)use($n,$hist,$trash){
$d=upgradeState(blankSite());$d['auth']=$old['auth'];$cat=$d['categories'][0]['id'];
$make=function($i)use($cat){$title='Тестовая услуга '.$i;$p=page($title,'bench-'.$i,$cat,[block('hero',$title,'Тестовое содержимое'),block('text','Описание',str_repeat('Диагностика, согласование стоимости и обслуживание техники. ',12)),block('price','Стоимость'),block('faq','Вопросы','',[['title'=>'Стоимость?','text'=>'После диагностики.','image'=>'','alt'=>'','link'=>'']]),block('call','Связаться с мастером')]);return ['id'=>$p['id'],'draft'=>$p,'published'=>$p,'history'=>[]];};
for($i=count($d['pages']);$i<$n;$i++)$d['pages'][]=$make($i);
for($i=0;$i<$trash;$i++){$r=$make(10000+$i);$r['deletedAt']=gmdate('c');$d['trash'][]=$r;}
$add=function(&$r)use($hist){for($v=0;$v<$hist;$v++){$p=$r['draft'];if(!$p['blocks'])$p['blocks'][]=block('text','Описание');$p['blocks'][0]['text'].=' Редакция '.$v;$r['history'][]=['at'=>gmdate('c'),'page'=>$p];}};
foreach($d['pages'] as &$r)$add($r);unset($r);foreach($d['trash'] as &$r)$add($r);unset($r);return $d;});
echo json_encode(['pages'=>count($d['pages']),'trash'=>count($d['trash']),'history_per_page'=>$hist,'payload_mib'=>round(strlen(j($d))/1048576,3),'public_mib'=>round(strlen(j(publicProjection($d)))/1048576,3),'route'=>pagePath(end($d['pages'])['published'],$d)]);
'''
READ=r'''require 'core.php';$t=hrtime(true);$d=readPublicSite();echo json_encode(['read_ms'=>(hrtime(true)-$t)/1e6,'peak_mib'=>memory_get_peak_usage(true)/1048576]);'''
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=pathlib.Path,default=pathlib.Path.cwd());p.add_argument('--mode',choices=['sqlite','json'],default='sqlite');p.add_argument('--requests',type=int,default=40,choices=range(10,201),metavar='10..200');p.add_argument('--memory-limit',choices=['128M','256M','512M'],default='128M');a=p.parse_args();src=a.root.resolve();env=os.environ.copy();env.pop('PHP_CLI_SERVER_WORKERS',None);env.pop('SERVICE_CMS_STORAGE',None);env.pop('http_proxy',None);env.pop('HTTP_PROXY',None);env.pop('ALL_PROXY',None)
 if a.mode=='json':env['SERVICE_CMS_STORAGE']='json'
 elif subprocess.run(['php','-r','exit(in_array("sqlite",PDO::getAvailableDrivers(),true)?0:2);']).returncode:p.error('PDO SQLite missing; JSON requires explicit --mode json')
 print('Local synthetic benchmark; one PHP development worker; mode='+a.mode+'; memory_limit='+a.memory_limit,flush=True)
 if a.mode=='json':print('JSON still reads the whole state. Use SQLite for the optimized path.',flush=True)
 failures=0
 with tempfile.TemporaryDirectory(prefix='cms-bench-') as tmp:
  root=pathlib.Path(tmp)/'cms';root.mkdir();(root/'storage').mkdir(mode=0o700);(root/'public').mkdir();(root/'public/uploads').mkdir()
  for f in src.glob('*.php'):shutil.copy2(f,root/f.name)
  for folder in ('api','domain'):shutil.copytree(src/folder,root/folder)
  shutil.copy2(src/'public/index.php',root/'public/index.php');shutil.copytree(src/'public/assets',root/'public/assets')
  for n in range(1,21):
   f=f'{n:032x}.webp';shutil.copy2(src/'public/uploads'/f,root/'public/uploads'/f)
  subprocess.run(['php','setup.php'],cwd=root,env=env,input='benchmark-only-password-123\n',text=True,check=True,stdout=subprocess.DEVNULL)
  for n in (150,300,500):
   for hist in (0,15):
    seeded=subprocess.run(['php','-d','memory_limit=512M','-r',SEED,'--',str(n),str(hist),str(n//5 if hist else 0)],cwd=root,env=env,text=True,capture_output=True,check=True,timeout=90);r=json.loads(seeded.stdout)
    read=subprocess.run(['php','-d','memory_limit='+a.memory_limit,'-r',READ],cwd=root,env=env,text=True,capture_output=True,timeout=30);r['read']=json.loads(read.stdout) if read.returncode==0 else {'error':read.stderr[-500:]}
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}';opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));logpath=pathlib.Path(tmp)/'server.log'
    def request(path):
     t=time.perf_counter()
     try:
      with opener.open(base+path,timeout=15) as res:
       data=res.read()
       if res.status!=200 or b'<html' not in data.lower() or 'Set-Cookie' in res.headers:raise RuntimeError('Unexpected HTTP response')
      return ((time.perf_counter()-t)*1000,None)
     except Exception as e:return ((time.perf_counter()-t)*1000,str(e))
    with logpath.open('w') as log:
     proc=subprocess.Popen(['php','-d','memory_limit='+a.memory_limit,'-S',f'127.0.0.1:{port}','-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
     try:
      for _ in range(100):
       if proc.poll() is not None:raise RuntimeError('PHP server failed to start')
       try:
        with socket.create_connection(('127.0.0.1',port),timeout=.1):break
       except OSError:time.sleep(.03)
      else:raise RuntimeError('PHP server not ready')
      paths=['/',r['route']];r['warmup_errors']=sum(request(x)[1] is not None for x in paths)
      for workers in (1,4):
       start=time.perf_counter()
       with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:samples=list(pool.map(request,[paths[i%2] for i in range(a.requests)]))
       times=sorted(t for t,e in samples if e is None);errors=[e for t,e in samples if e];r[f'clients_{workers}']={'requests':a.requests,'errors':len(errors),'first_error':errors[0] if errors else None,'median_ms':round(statistics.median(times),2) if times else None,'p95_ms':round(times[math.ceil(.95*len(times))-1],2) if times else None,'successful_rps':round(len(times)/(time.perf_counter()-start),2)}
     finally:
      proc.terminate()
      try:proc.wait(timeout=5)
      except subprocess.TimeoutExpired:proc.kill();proc.wait()
    if r['warmup_errors'] or r['clients_1']['errors'] or r['clients_4']['errors'] or 'error' in r['read']:failures+=1;r['server_log_tail']=logpath.read_text(errors='replace')[-1000:]
    print(json.dumps(r,ensure_ascii=False),flush=True)
 print('Completed. Scenarios with errors:',failures,flush=True);return int(bool(failures))
if __name__=='__main__':raise SystemExit(main())
