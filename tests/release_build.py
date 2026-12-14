"""Build two releases from the same clean sources. No signing material leaves the fixture."""
from pathlib import Path
import hashlib
import posixpath
import re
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
    assert not (first/'release-channel.json').exists()
    assert (first/'migration-from-2.13.2.json').is_file()
    with zipfile.ZipFile(next(first.glob('*.zip'))) as z:
        runtime = json.loads(z.read(prefix+'INTEGRITY.json'))
        assert runtime['version']==before
        names = set(runtime['files'])
        assert sorted(z.namelist()) == sorted(prefix+n for n in names | {'INTEGRITY.json'})
        assert not (src/'composer.json').exists()
        assert 'composer.json' in names and 'tools/compat/composer-2.14.fixture' not in names
        smtp = json.loads(z.read(prefix+'composer-smtp.json'))
        assert smtp['name'] == 'bazaltix/optional-mailer' and smtp['config']['vendor-dir'] == 'vendor/smtp'
        assert {'composer-smtp.json','tools/recover-update.php','tools/stage-update.py','tools/offline-backup.py',
                'tools/check-integrity.php','tools/sign-release.php','LICENSE.md','README.md',
                'docs/install/UPDATE.md','public/assets/admin.js'} <= names
        for path, digest in runtime['files'].items():
            assert not path.startswith(('tests/','admin-src/','examples/','.git','docs/archive/',
                                        'docs/developer/','docs/reports/','tools/build-'))
            assert hashlib.sha256(z.read(prefix+path)).hexdigest()==digest
            if path == 'composer.json':
                assert digest == manifest['files']['tools/compat/composer-2.14.fixture']
            elif path != 'README.md':
                assert manifest['files'][path]==digest
        assert 'docs/install/UPDATE.md' in z.read(prefix+'README.md').decode()
        assert z.testzip() is None
        assert {n for n in names if n.startswith('storage/')} == {'storage/.htaccess'}
        assert not any(n.startswith('vendor/') or n.endswith(('.log','.key','.sqlite','.lock','.env')) for n in names)
        assert f'## {before} ' in z.read(prefix+'CHANGELOG.md').decode().splitlines()[0]
        assert (before+'-dev').encode() not in z.read(prefix+'public/assets/admin.js')
        assert f'bazaltix-cms-v{before}.zip' in z.read(prefix+'docs/install/UPDATES.md').decode()
        for name in sorted(n for n in names if n.endswith('.md')):
            for link in re.findall(r'\]\(([^)# ]+)',z.read(prefix+name).decode()):
                if ':' not in link:
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(name),link))
                    assert target in names | {'INTEGRITY.json'}, (name,link)
        z.extractall(work/'unpacked')
    site = work/'unpacked'/prefix
    subprocess.run(['php','tools/check-integrity.php'],cwd=site,check=True)
    subprocess.run(['php','setup.php'],cwd=site,input=b'fixture-password-12345\n',check=True)
    subprocess.run(['php','-r','require "core.php";if(count(readSite()["pages"])!==37)exit(1);'],cwd=site,check=True)
    for name in ['storage/fixture.json','.env','private.key','debug.log']:
        r=subprocess.run(['python3','tools/release_files.py','--write','--add',name],cwd=root,capture_output=True)
        if r.returncode==0 or b'Outside release inventory' not in r.stderr:
            raise AssertionError(name)
    print('Reproducible signed releases, exact inventory, private fixtures excluded OK')
