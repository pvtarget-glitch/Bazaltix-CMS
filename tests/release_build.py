"""Build two releases from the same clean sources. No signing material leaves the fixture."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import tempfile
import zipfile

src = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    root = work / 'source'
    manifest = json.loads((src / 'INTEGRITY.json').read_bytes())
    extras = {'INTEGRITY.json','.gitignore','.gitattributes','storage/.gitkeep'}
    tracked = set(manifest['files']) | extras
    for name in tracked:
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / name, dest)
    secret = work / 'test.key'
    public = work / 'test.pub'
    public.write_bytes(subprocess.check_output(['php','tools/sign-release.php','keygen',secret],cwd=root))
    before = manifest['version']
    prefix = 'service-cms-v' + before + '/'
    def build(label):
        dest = work / label
        subprocess.run(['python3','tools/build-release.py',dest,'--previous','2.13.2','2.13.1',
                        '--secret',secret,'--public',public], cwd=root,check=True)
        return dest
    first = build('first')
    for name in ['storage/fixture.json','.env','private.key','debug.log']:
        (root/name).write_text('private fixture')
    second = build('second')
    def sums(folder):
        return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
    if sums(first)!=sums(second):
        raise AssertionError('Release assets differ')
    with zipfile.ZipFile(next(first.glob('*.zip'))) as z:
        if sorted(z.namelist())!=sorted(prefix+n for n in tracked):
            raise AssertionError('Unexpected archive inventory')
        for path, digest in manifest['files'].items():
            if hashlib.sha256(z.read(prefix+path)).hexdigest()!=digest:
                raise AssertionError(path)
    for name in ['storage/fixture.json','.env','private.key','debug.log']:
        r=subprocess.run(['python3','tools/release_files.py','--write','--add',name],cwd=root,capture_output=True)
        if r.returncode==0 or b'Outside release inventory' not in r.stderr:
            raise AssertionError(name)
    print('Reproducible signed releases, exact inventory, private fixtures excluded OK')
