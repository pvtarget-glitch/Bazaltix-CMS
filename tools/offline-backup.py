#!/usr/bin/env python3
"""Private offline SQLite snapshot, without materializing revision JSON in PHP."""
import argparse, hashlib, json, os, re, shutil, sqlite3, tempfile
from contextlib import closing
from pathlib import Path

def digest(p):
    checksum = hashlib.sha256()
    with p.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(chunk)
    return checksum.hexdigest()


def check_tree(p):
    if p.is_symlink() or not p.is_dir(): raise ValueError(f'Некорректный каталог: {p}')
    for x in p.rglob('*'):
        if x.is_symlink() or not (x.is_file() or x.is_dir()): raise ValueError(f'Недопустимый файл: {x}')

def inspect(dbpath):
    with closing(sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True)) as db:
        if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise ValueError('SQLite quick_check failed')
        if db.execute('PRAGMA user_version').fetchone()!=(1,): raise ValueError('Требуется схема SQLite layout 1')
        row=db.execute('SELECT payload FROM state WHERE id=1').fetchone()
        if not row: raise ValueError('Нет состояния сайта')
        state=json.loads(row[0]);
        if not state.get('auth') or not isinstance(state.get('pages'),list): raise ValueError('CMS не установлена')
        if not db.execute('SELECT 1 FROM public_state WHERE id=1').fetchone(): raise ValueError('Нет публичной проекции')
        counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('page_history','global_history','trash')}
        return state,counts

def verify(root):
    check_tree(root)
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    if not isinstance(manifest,dict) or manifest.get('format')!='service-cms-private-snapshot-1': raise ValueError('Неизвестный формат')
    files={str(p.relative_to(root)):digest(p) for p in root.rglob('*') if p.is_file() and p != root/'manifest.json'}
    if files!=manifest['files']: raise ValueError('Контрольные суммы или состав файлов не совпадают')
    if any((root/'storage'/n).exists() for n in ('site.sqlite-wal','site.sqlite-shm')): raise ValueError('Снимок не должен содержать WAL/SHM')
    state,counts=inspect(root/'storage/site.sqlite')
    for m in state.get('media',[]):
        name=m.get('path','')
        if not re.fullmatch(r'/uploads/[a-f0-9]{32}\.(jpg|png|webp)',name) or not (root/('public'+name)).is_file(): raise ValueError('Отсутствует файл медиатеки: '+name)
    # read-only SQLite on a WAL-mode DB can create temporary sidecars; snapshot uses DELETE mode.
    return {'pages':len(state['pages']),**counts}

def create(src,dest):
    if src.is_symlink() or dest.is_symlink(): raise ValueError('Символьные ссылки запрещены')
    src,dest=src.resolve(),dest.resolve()
    if src==dest or src in dest.parents or dest in src.parents or dest.exists() or not dest.parent.is_dir(): raise ValueError('Назначение должно быть новым отдельным каталогом вне сайта')
    for part in ('storage','public/uploads'): check_tree(src/part)
    if (src/'storage/local-dev.json').exists() or not (src/'storage/site.sqlite').is_file(): raise ValueError('Нужна единственная база SQLite')
    if not (src/'core.php').is_file() or (src/'core.php').is_symlink(): raise ValueError('Нет core.php')
    os.umask(0o077)
    tmp=Path(tempfile.mkdtemp(prefix='.cms-private-',dir=dest.parent))
    try:
        (tmp/'storage').mkdir(mode=0o700);(tmp/'public/uploads').mkdir(parents=True,mode=0o700)
        # Backup API includes committed WAL data, without reading the whole DB into RAM.
        source_uri = (src/'storage/site.sqlite').as_uri() + '?mode=ro'
        with closing(sqlite3.connect(source_uri, uri=True)) as old, closing(sqlite3.connect(tmp/'storage/site.sqlite')) as new:
            old.backup(new,pages=128);new.execute('PRAGMA journal_mode=DELETE')
        for p in (src/'public/uploads').iterdir():
            if p.name in ('.htaccess','.gitkeep'): continue
            if not p.is_file() or not re.fullmatch(r'[a-f0-9]{32}\.(jpg|png|webp)',p.name): raise ValueError('Недопустимый файл: '+p.name)
            shutil.copyfile(p,tmp/'public/uploads'/p.name)
        # stage-update needs the source marker; never execute it from a snapshot.
        shutil.copyfile(src/'core.php',tmp/'core.php')
        for name in ('audit.json','price-audit.json','security-policy.json','admin-lock.json'):
            if (src/'storage'/name).is_file(): shutil.copyfile(src/'storage'/name,tmp/'storage'/name)
        for p in tmp.rglob('*'):p.chmod(0o700 if p.is_dir() else 0o600)
        files={str(p.relative_to(tmp)):digest(p) for p in tmp.rglob('*') if p.is_file()}
        (tmp/'manifest.json').write_text(json.dumps({'format':'service-cms-private-snapshot-1','files':files},ensure_ascii=False,indent=2),encoding='utf-8')
        result=verify(tmp)
        if dest.exists():raise ValueError('Каталог назначения уже существует')
        tmp.rename(dest);return result
    finally:shutil.rmtree(tmp,ignore_errors=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    c=sub.add_parser('create');c.add_argument('source',type=Path);c.add_argument('destination',type=Path);c.add_argument('--offline',action='store_true')
    v=sub.add_parser('verify');v.add_argument('snapshot',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='create' and not a.offline:p.error('Остановите сервер и фоновые записи; подтвердите --offline')
        print(json.dumps(create(a.source,a.destination) if a.cmd=='create' else verify(a.snapshot.absolute()),ensure_ascii=False));print('Private snapshot verification OK')
    except (ValueError,OSError,sqlite3.Error,KeyError,TypeError) as e:p.exit(1,f'Ошибка резервной копии: {e}\n')
