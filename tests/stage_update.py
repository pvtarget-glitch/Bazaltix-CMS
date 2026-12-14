import importlib.util,tempfile,pathlib,shutil
src=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('stage',src/'tools/stage-update.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t);old=p/'old';rel=p/'release';out=p/'new'
 for x in (old,rel):
  (x/'storage').mkdir(parents=True);(x/'public/uploads').mkdir(parents=True);(x/'core.php').write_text('test');(x/'storage/.htaccess').write_text('deny')
 (old/'storage/local-dev.json').write_text('original');(old/'storage/audit.json').write_text('journal');(old/'storage/install-code.txt').write_text('old secret')
 name='a'*32+'.webp';(old/'public/uploads'/name).write_bytes(b'old');(rel/'public/uploads'/name).write_bytes(b'collision')
 try:m.stage(old,rel,out);raise AssertionError('collision')
 except ValueError:pass
 assert not out.exists();(rel/'public/uploads'/name).unlink();(rel/'public/uploads'/('b'*32+'.webp')).write_bytes(b'new')
 m.stage(old,rel,out);assert (out/'storage/local-dev.json').read_text()=='original' and (out/'storage/audit.json').read_text()=='journal';assert not (out/'storage/install-code.txt').exists();assert (out/'public/uploads'/name).read_bytes()==b'old';assert (out/'public/uploads'/('b'*32+'.webp')).is_file();assert (old/'storage/local-dev.json').read_text()=='original'
 assert (out/'storage/local-dev.json').stat().st_mode&0o077==0
 try:m.stage(old,rel,out);raise AssertionError('overwrite')
 except ValueError:pass
 (old/'storage/bad').symlink_to('/tmp')
 try:m.stage(old,rel,p/'another');raise AssertionError('symlink')
 except ValueError:pass
 print('Offline staging, image collision, preserved data, no overwrite and symlink rejection: OK')

# Verify actual JSON/SQLite storage on the staged copy; invalid source never becomes destination.
import json,sqlite3
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t);old=p/'old';rel=p/'release'
 for x in (old,rel):
  (x/'storage').mkdir(parents=True);(x/'public/uploads').mkdir(parents=True);(x/'core.php').write_text('test')
 f=old/'storage/local-dev.json';f.write_text('broken')
 try:m.stage(old,rel,p/'bad',verify=True);raise AssertionError('invalid JSON')
 except ValueError:pass
 assert not (p/'bad').exists() and f.read_text()=='broken'
 data={'settings':{},'pages':[{'id':'test'}],'categories':[],'auth':'test-hash'};f.write_text(json.dumps(data));m.stage(old,rel,p/'json',verify=True);assert m.verify_storage(p/'json')==1
 f.unlink();dbpath=old/'storage/site.sqlite'
 with sqlite3.connect(dbpath) as db:
  db.execute('CREATE TABLE state (id INTEGER PRIMARY KEY,payload TEXT NOT NULL)');db.execute('INSERT INTO state VALUES(1,?)',(json.dumps(data),))
 m.stage(old,rel,p/'sqlite',verify=True);assert m.verify_storage(p/'sqlite')==1
 f.write_text(json.dumps(data))
 try:m.stage(old,rel,p/'ambiguous',verify=True);raise AssertionError('ambiguous database')
 except ValueError:pass
 assert not (p/'ambiguous').exists()
 print('Staged JSON schema, corrupt JSON rejection, SQLite quick_check, ambiguous mode rejection: OK (Python SQLite)')

# Identical built-in assets must have public file permissions after staging,
# without changing permissions or bytes of either input tree.
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t);old=p/'old';rel=p/'release';out=p/'new'
 for x in (old,rel):
  (x/'storage').mkdir(parents=True);(x/'public/uploads').mkdir(parents=True);(x/'core.php').write_text('test')
 (old/'storage/local-dev.json').write_text('original')
 same='c'*32+'.webp';copied='d'*32+'.webp'
 a=old/'public/uploads'/same;b=rel/'public/uploads'/same;c=old/'public/uploads'/copied
 for x in (a,b,c): x.write_bytes(b'identical');x.chmod(0o600)
 m.stage(old,rel,out)
 for name in (same,copied):
  x=out/'public/uploads'/name
  assert x.read_bytes()==b'identical' and x.stat().st_mode&0o777==0o644
 assert all(x.stat().st_mode&0o777==0o600 for x in (a,b,c))
 print('Staging: identical existing and newly copied images mode 0644; sources unchanged: OK')

with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t);old=p/'old';rel=p/'release';out=p/'new'
 for x in (old,rel):
  (x/'storage').mkdir(parents=True);(x/'public/uploads').mkdir(parents=True);(x/'core.php').write_text('test')
 for name in ('local-dev.json','admin-sessions.json','admin-sessions.lock','security-policy.json','price-audit.json'):
  (old/'storage'/name).write_text('synthetic')
 m.stage(old,rel,out)
 assert not (out/'storage/admin-sessions.json').exists() and not (out/'storage/admin-sessions.lock').exists()
 assert all((out/'storage'/name).read_text()=='synthetic' for name in ('security-policy.json','price-audit.json'))
 assert (old/'storage/admin-sessions.json').is_file()
 print('Staging: active registry excluded; policy and price audit preserved: OK')

# Preserve the implicit 1.0.6 policy during official upgrade.
with tempfile.TemporaryDirectory() as t:
 p=pathlib.Path(t);old=p/'old';rel=p/'release';out=p/'new'
 for x in (old,rel):
  (x/'storage').mkdir(parents=True);(x/'public/uploads').mkdir(parents=True);(x/'core.php').write_text("<?php const VERSION='1.0.6';")
 (old/'storage/local-dev.json').write_text('synthetic');m.stage(old,rel,out)
 assert json.loads((out/'storage/security-policy.json').read_text())=={'idle':30,'absolute':12,'profile':'strict'}
 assert not (old/'storage/security-policy.json').exists()
 print('Staging: implicit 1.0.6 strict defaults preserved: OK')
