"""Shared inventory for the source checkout, integrity checks and signed distributions."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'INTEGRITY.json'
EXTRA = ('.gitignore', '.gitattributes', 'storage/.gitkeep')
# Installed 2.14.x updaters pin composer.json via deployFixed(). It is not the SMTP installer.
LEGACY_COMPOSER = 'tools/compat/composer-2.14.fixture'
LEGACY_SHA256 = '7c7931af8b5e3d4cffcb937dd974922a6ca66e612110e312a0e7908db9d174e2'
FIXED = {
    'tests/hosting/Dockerfile', 'tests/hosting/start.sh',
    '.htaccess', LEGACY_COMPOSER, 'composer-smtp.json', 'storage/.htaccess', 'public/.htaccess', 'public/index.php',
    'public/uploads/.htaccess', 'public/uploads/.gitkeep', 'admin-src/order.txt',
    'deploy/notifications.example.json', 'deploy/apache.conf.example', 'deploy/nginx.conf.example',
    'examples/products.csv', 'examples/products.xlsx', 'examples/showcase.py',
    *(f'public/uploads/{i:032x}.webp' for i in range(1, 21)),
}
SITE_TOOLS = {
    'tools/admin-lock.php', 'tools/check-integrity.php', 'tools/check-package.php',
    'tools/migrate-storage.php', 'tools/offline-backup.py', 'tools/purge-requests.php',
    'tools/recover-update.php', 'tools/send-notifications.php', 'tools/sign-release.php',
    'tools/stage-update.py',
}
START = 'docs/install/START.md'
TYPES = {
    **{folder: {'.md'} for folder in ('docs', 'docs/user', 'docs/install', 'docs/developer',
                                      'docs/reports', 'docs/archive')},
    '.': {'.php', '.md'}, 'admin-src': {'.js'}, 'api': {'.php'}, 'domain': {'.php'},
    'tools': {'.py', '.php'}, 'tests': {'.py', '.php', '.js', '.sh'},
    'examples/extensions': {'.json'}, 'examples/themes': {'.json'}, 'public/assets': {'.js', '.css'},
}


def read_file(name):
    path = ROOT / name
    if name not in FIXED and name not in EXTRA:
        parent = str(Path(name).parent)
        if not re.fullmatch(r'[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.[A-Za-z0-9]+', name) or path.suffix not in TYPES.get(parent, set()):
            raise ValueError(f'Outside release inventory: {name}')
    if path.resolve() != path or not path.is_file():
        raise ValueError(f'Missing file or symbolic link: {name}')
    if name.endswith('.gitkeep') and path.stat().st_size:
        raise ValueError(f'Nonempty placeholder: {name}')
    return path.read_bytes()


def inventory(additions=()):
    if INDEX.is_symlink():
        raise ValueError('Refusing linked inventory')
    names = set(json.loads(INDEX.read_bytes())['files'])
    names.update(additions)
    if not FIXED.issubset(names) or names.intersection(EXTRA):
        raise ValueError('Invalid fixed inventory')
    match = re.search(rb"^const VERSION = '(\d+\.\d+\.\d+)';$", read_file('bootstrap.php'), re.M)
    if not match:
        raise ValueError('Expected numeric VERSION in bootstrap.php')
    return {'version': match[1].decode(),
            'files': {n: hashlib.sha256(read_file(n)).hexdigest() for n in sorted(names)}}


def check_inventory():
    expected = inventory()
    if expected != json.loads(INDEX.read_bytes()):
        raise ValueError('Stale INTEGRITY.json. Review the changes before refreshing it.')
    return expected


def distribution(manifest):
    """Select installation files from verified source entries only."""
    files = manifest['files']
    if files.get(LEGACY_COMPOSER) != LEGACY_SHA256:
        raise ValueError('Changing composer.json breaks in-place updates from 2.14.x')
    required = SITE_TOOLS | {'LICENSE.md', 'CHANGELOG.md', 'SECURITY.md', START,
                             'public/assets/admin.js', 'bootstrap.php', 'setup.php'}
    if not required.issubset(files):
        raise ValueError(f'Missing distribution files: {sorted(required - files.keys())}')
    for name in sorted(files):
        if name == START:
            target = 'README.md'
        elif name == LEGACY_COMPOSER:
            target = 'composer.json'
        elif (name in SITE_TOOLS or name in ('LICENSE.md', 'CHANGELOG.md', 'SECURITY.md',
              'composer-smtp.json', '.htaccess', 'storage/.htaccess') or
              ('/' not in name and name.endswith('.php')) or
              name.startswith(('api/', 'domain/', 'public/', 'deploy/', 'docs/install/', 'docs/user/'))):
            target = name
        else:
            continue
        data = read_file(name)
        if hashlib.sha256(data).hexdigest() != files[name]:
            raise ValueError(f'File changed during build: {name}')
        if name == START:
            data = data.replace(b'](../../LICENSE.md)', b'](LICENSE.md)').replace(b'](../', b'](docs/')
        yield target, data


def write_archive(output, manifest):
    prefix = 'service-cms-v' + manifest['version'] + '/'
    package = {'version': manifest['version'], 'files': {}}
    with zipfile.ZipFile(output, 'x') as archive:
        def add(name, data):
            info = zipfile.ZipInfo(prefix + name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        for name, data in distribution(manifest):
            if name in package['files']:
                raise ValueError(f'Duplicate path: {name}')
            add(name, data)
            package['files'][name] = hashlib.sha256(data).hexdigest()
        if json.loads(INDEX.read_bytes()) != manifest:
            raise ValueError('Manifest changed during build')
        add('INTEGRITY.json', (json.dumps(package, indent=2, sort_keys=True)+'\n').encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true', help='Refresh existing entries on a clean development checkout')
    mode.add_argument('--git', action='store_true', help='Compare Git index with approved release files')
    parser.add_argument('--add', nargs='+', default=[], help='Explicitly add reviewed source files with --write')
    args = parser.parse_args()
    if args.add and not args.write:
        parser.error('--add requires --write')
    if args.write:
        manifest = inventory(args.add)
        INDEX.write_bytes((json.dumps(manifest, indent=2)+'\n').encode())
    else:
        manifest = check_inventory()
    for name in EXTRA:
        read_file(name)
    if args.git:
        files = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
        expected = set(manifest['files']) | set(EXTRA) | {'INTEGRITY.json'}
        from github_ci import WORKFLOW, YAML
        if WORKFLOW in files:
            path = ROOT / WORKFLOW
            if path.resolve() != path or path.read_bytes() != YAML.encode():
                parser.error('Workflow differs from tools/github_ci.py')
            expected.add(WORKFLOW)
        # Screenshots are repository documentation, outside the installed website.
        for image in ('editor', 'panel', 'catalog'):
            name = f'.github/images/{image}.jpg'
            if name in files:
                path = ROOT / name
                if path.resolve() != path or not path.is_file():
                    parser.error('Invalid screenshot path')
                expected.add(name)
        metadata = {f'.github/releases/v{version}.{suffix}'
                    for version in {'2.14.0', '2.14.1', '2.14.2', manifest['version']}
                    for suffix in ('md', 'json')}
        metadata.add('.github/releases/v2.14.2-from-2.14.0.json')
        metadata.update(f'.github/releases/v2.14.3-from-{src}.json' for src in ('2.14.0', '2.14.1'))
        for name in metadata.intersection(files):
            path = ROOT / name
            if path.resolve() != path or not path.is_file():
                parser.error('Invalid release metadata path')
            expected.add(name)
        diff = set(filter(None, files)) ^ expected
        if diff:
            parser.error('Git inventory differs: ' + ', '.join(sorted(diff)))
        subprocess.run(['git', 'diff', '--exit-code', '--quiet'], cwd=ROOT, check=True)
    print(f"Inventory {manifest['version']}: {len(manifest['files'])} checked files")


if __name__ == '__main__':
    main()
