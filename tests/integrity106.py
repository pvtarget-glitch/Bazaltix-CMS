"""Integrity reference, modified/missing and unexpected file checks in an isolated copy."""
import pathlib, subprocess, tempfile, shutil
src=pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('__pycache__','*.log'))
 def check(status):
  p=subprocess.run(['php','tools/check-integrity.php'],cwd=root,text=True,capture_output=True);assert p.returncode==status,(p.returncode,p.stdout,p.stderr);return p.stdout
 assert 'OK' in check(0)
 f=root/'public/assets/admin.js';f.write_text(f.read_text()+'\n// synthetic change\n');assert 'public/assets/admin.js' in check(1);shutil.copy2(src/'public/assets/admin.js',f)
 f=root/'public/uploads/unexpected.php';f.write_text('<?php // inert fixture');assert 'unexpected.php' in check(1);f.unlink();(root/'public/uploads'/('a'*32+'.webp')).write_bytes(b'synthetic media');assert 'OK' in check(0)
 (root/'public/assets/site.js').unlink();assert 'public/assets/site.js' in check(1)
 print('Release integrity: original, changed, missing and unexpected public files: OK')
