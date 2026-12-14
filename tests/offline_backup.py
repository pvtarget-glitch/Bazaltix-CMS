"""SQLite snapshot and recovery staging, including a >16 MiB archive row set."""
import tempfile, pathlib, sqlite3, subprocess, json, shutil, os
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'old';(root/'storage').mkdir(parents=True);(root/'public/uploads').mkdir(parents=True);shutil.copy2(src/'core.php',root/'core.php')
 # Native SQLite fixture; not a PHP migration test. A large archive need not be materialized by backup.
 fixture=json.loads(subprocess.check_output(['php','-r','require "core.php"; $d=blankSite();$d["auth"]="synthetic-test";echo j($d);'],cwd=src,text=True));fixture['media']=[]
 dbpath=root/'storage/site.sqlite'
 with sqlite3.connect(dbpath) as db:
  db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA user_version=1');db.executescript('CREATE TABLE state(id INTEGER PRIMARY KEY,payload TEXT);CREATE TABLE public_state(id INTEGER PRIMARY KEY,payload TEXT);CREATE TABLE page_history(owner TEXT PRIMARY KEY,payload TEXT);CREATE TABLE global_history(owner TEXT PRIMARY KEY,payload TEXT);CREATE TABLE trash(position INTEGER PRIMARY KEY,payload TEXT);')
  db.execute('INSERT INTO state VALUES(1,?)',(json.dumps(fixture),));db.execute("INSERT INTO public_state VALUES(1,'{}')")
  for n in range(20):db.execute('INSERT INTO page_history VALUES(?,?)',(str(n),json.dumps(['x'*1024*1024])))
  db.commit()
  snap=pathlib.Path(tmp)/'private';tool=src/'tools/offline-backup.py'
  def call(*args,ok=True):
   r=subprocess.run(['python3',str(tool),*map(str,args)],capture_output=True,text=True);assert (r.returncode==0)==ok,(r.stdout,r.stderr);return r
  call('create',root,snap,ok=False);call('create',root,snap,'--offline');call('verify',snap)
  assert (snap/'storage/site.sqlite').stat().st_size>16*1024*1024 and (snap.stat().st_mode&0o077)==0
  call('create',root,snap,'--offline',ok=False)
  dest=pathlib.Path(tmp)/'restored';subprocess.run(['python3',str(src/'tools/stage-update.py'),str(snap),str(src),str(dest),'--offline','--verify-data'],check=True)
  with sqlite3.connect(dest/'storage/site.sqlite') as restored:
   assert restored.execute('SELECT count(*) FROM page_history').fetchone()==(20,);assert restored.execute('SELECT payload FROM state').fetchone()==db.execute('SELECT payload FROM state').fetchone()
  extra=snap/'storage/manifest.json'
  extra.write_text('{}');call('verify',snap,ok=False);extra.unlink()
  (snap/'core.php').write_text('tampered');call('verify',snap,ok=False)
  refused=pathlib.Path(tmp)/'refused'
  result=subprocess.run(['python3',str(src/'tools/stage-update.py'),str(snap),str(src),str(refused),'--offline'],capture_output=True,text=True)
  assert result.returncode and 'манифест' in result.stderr and not refused.exists(), result
 print('Offline SQLite backup >16 MiB, checksums, no overwrite, staged recovery, tamper rejection: OK (Python SQLite fixture)')
