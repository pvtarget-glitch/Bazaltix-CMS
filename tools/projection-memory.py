#!/usr/bin/env python3
"""Compare PHP decoding of full state and public projection (not a SQLite/HTTP benchmark)."""
import importlib.util, json, os, pathlib, shutil, subprocess, tempfile
src=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('benchmark',src/'tools/benchmark.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
env=os.environ.copy();env['SERVICE_CMS_STORAGE']='json'
seed=m.SEED+"\nfile_put_contents('storage/public-projection-test.json',j(publicProjection($d)));"
read='''$t=hrtime(true);$d=json_decode(file_get_contents($argv[1]),true,512,JSON_THROW_ON_ERROR);echo json_encode(['decode_ms'=>round((hrtime(true)-$t)/1e6,2),'peak_mib'=>round(memory_get_peak_usage(true)/1048576,2)]);'''
print('PHP 128M; isolated JSON decode only; not a PDO SQLite or HTTP test',flush=True)
with tempfile.TemporaryDirectory(prefix='cms-projection-') as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
 subprocess.run(['php','setup.php'],cwd=root,env=env,input='benchmark-only-password-123\n',text=True,check=True,stdout=subprocess.DEVNULL)
 for n in (150,300,500):
  for hist in (0,15):
   seeded=subprocess.run(['php','-d','memory_limit=512M','-r',seed,'--',str(n),str(hist),str(n//5 if hist else 0)],cwd=root,env=env,text=True,capture_output=True,check=True,timeout=90);r=json.loads(seeded.stdout)
   for label,file in [('full','local-dev.json'),('public','public-projection-test.json')]:
    p=subprocess.run(['php','-d','memory_limit=128M','-r',read,'--','storage/'+file],cwd=root,env=env,text=True,capture_output=True,timeout=30)
    r[label]=json.loads(p.stdout) if p.returncode==0 else {'error':p.stderr[-300:]}
   assert 'error' not in r['public'],r
   print(json.dumps(r,ensure_ascii=False),flush=True)
