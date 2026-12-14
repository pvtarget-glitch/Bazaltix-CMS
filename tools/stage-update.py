#!/usr/bin/env python3
"""Prepare a trusted, unpacked release with offline site data; never switch a live server."""
import subprocess, sys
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

def verify_storage(target):
    """Validate a staged database only. Never open the original for writing."""
    storage=target/'storage'
    sqlite=storage/'site.sqlite'; local=storage/'local-dev.json'
    if sqlite.is_file() and local.is_file(): raise ValueError('Одновременно обнаружены SQLite и JSON: выберите рабочее хранилище до обновления')
    try:
        if sqlite.is_file():
            with closing(sqlite3.connect(sqlite.as_uri()+'?mode=ro', uri=True)) as db:
                if db.execute('PRAGMA quick_check').fetchall()!=[('ok',)]: raise ValueError('SQLite quick_check: повреждение базы')
                row=db.execute('SELECT payload FROM state WHERE id=1').fetchone()
                if not row: raise ValueError('В SQLite отсутствует состояние сайта')
                data=json.loads(row[0])
        elif local.is_file(): data=json.loads(local.read_text(encoding='utf-8'))
        else: raise ValueError('Не найдено хранилище сайта')
    except (sqlite3.Error, UnicodeError, json.JSONDecodeError) as exc: raise ValueError('Не удалось прочитать подготовленное хранилище') from exc
    if not isinstance(data,dict) or not isinstance(data.get('settings'),dict) or not isinstance(data.get('pages'),list) or not isinstance(data.get('categories'),list) or not isinstance(data.get('auth'),str) or not data['auth']:
        raise ValueError('Некорректная структура состояния или CMS не установлена')
    return len(data['pages'])

def stage(old, release, dest, verify=False):
    old,release,dest=map(Path,(old,release,dest))
    if any(p.is_symlink() for p in (old,release,dest)): raise ValueError('Символьные ссылки запрещены')
    old,release,dest=(p.resolve() for p in (old,release,dest))
    if any(a==b or a in b.parents or b in a.parents for a,b in [(old,release),(old,dest),(release,dest)]): raise ValueError('Каталоги должны быть независимыми')
    if dest.exists() or not dest.parent.is_dir(): raise ValueError('Новый каталог должен отсутствовать, родитель — существовать')
    for p in (old,release):
        if not (p/'core.php').is_file(): raise ValueError(f'Нет core.php: {p}')
        for d in ('storage','public/uploads'): check_tree(p/d)
    if (old/'manifest.json').exists() or (old/'manifest.json').is_symlink():
        # Use the verifier installed alongside this tool, never code from the snapshot.
        verifier = Path(__file__).resolve().with_name('offline-backup.py')
        if subprocess.run([sys.executable, str(verifier), 'verify', str(old)]).returncode:
            raise ValueError('Не удалось проверить манифест резервной копии')
    check_tree(release)
    if any(x.name not in {'.gitkeep','.htaccess'} for x in (release/'storage').iterdir()): raise ValueError('Новая версия должна быть чистой')
    if not any((old/'storage'/x).is_file() for x in ('site.sqlite','local-dev.json')): raise ValueError('В старой версии нет базы')
    for x in (old/'public/uploads').iterdir():
        if x.name in {'.gitkeep','.htaccess'}: continue
        if not x.is_file() or not re.fullmatch(r'[a-f0-9]{32}\.(jpg|png|webp)',x.name): raise ValueError(f'Нестандартный файл медиатеки: {x.name}')
        y=release/'public/uploads'/x.name
        if y.exists() and digest(x)!=digest(y): raise ValueError(f'Конфликт изображения: {x.name}')
    os.umask(0o077)
    tmp=Path(tempfile.mkdtemp(prefix='.cms-stage-',dir=dest.parent))
    try:
        shutil.copytree(release,tmp/'site',dirs_exist_ok=False)
        target=tmp/'site';target.chmod(0o700)
        for x in (old/'storage').iterdir():
            if x.name in {'.gitkeep','.htaccess','write.lock','install-code.txt','admin-sessions.json','admin-sessions.lock'}: continue
            if x.name in {'performance.sqlite','performance.sqlite-shm','performance.sqlite-wal','performance.sqlite-journal'}: continue
            y=target/'storage'/x.name
            if x.is_dir(): shutil.copytree(x,y)
            else: shutil.copy2(x,y)
        # 1.0.6 defaulted to strict even without an explicit policy file.
        policy=target/'storage/security-policy.json'
        if not policy.exists() and re.search(r"\bVERSION\s*=\s*['\"]1\.0\.6['\"]",(old/'core.php').read_text(encoding='utf-8')):
            policy.write_text('{"idle":30,"absolute":12,"profile":"strict"}',encoding='utf-8')
            policy.chmod(0o600)
        for x in (old/'public/uploads').iterdir():
            if x.name in {'.gitkeep','.htaccess'}: continue
            y=target/'public/uploads'/x.name
            if not y.exists(): shutil.copy2(x,y)
            y.chmod(0o644)
        # Data remains private; hosting owner permissions must be configured by operator.
        for p in (target/'storage').rglob('*'): p.chmod(0o700 if p.is_dir() else 0o600)
        (target/'storage').chmod(0o700)
        if verify: print('Хранилище проверено. Страниц:',verify_storage(target))
        if dest.exists(): raise ValueError('Каталог назначения появился во время копирования')
        target.rename(dest)
    finally: shutil.rmtree(tmp,ignore_errors=True)
    return dest

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old');p.add_argument('release');p.add_argument('destination');p.add_argument('--offline',action='store_true',help='Подтверждаю остановку всех записей и наличие полной резервной копии');p.add_argument('--verify-data',action='store_true',help='Проверить структуру состояния и SQLite quick_check на новой копии');a=p.parse_args()
    if not a.offline: p.error('Остановите сервер и фоновые задачи, сделайте закрытую резервную копию; затем укажите --offline')
    try: print('Подготовлено:',stage(a.old,a.release,a.destination,verify=a.verify_data),'\nСтарый сайт не изменён. Проверьте новую копию перед переключением document root.')
    except (ValueError,OSError) as exc: p.exit(1,f'Обновление не выполнено: {exc}\n')
