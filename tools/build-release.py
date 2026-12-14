"""Build and sign GitHub release assets locally. Never publish or package a working site's data."""
import argparse
import hashlib
from release_files import ROOT, check_inventory, write_archive
from pathlib import Path
import re
import subprocess
import tempfile

root = ROOT
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('destination', type=Path, help='New output directory outside the site')
parser.add_argument('--previous', required=True, nargs='+', help='Tested source versions, newest first')
parser.add_argument('--secret', required=True, type=Path)
parser.add_argument('--public', required=True, type=Path)
args = parser.parse_args()
manifest = check_inventory()
version = manifest['version']
def number(value):
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',value):
        parser.error('Expected a numeric version')
    return tuple(map(int,value.split('.')))

for src in args.previous:
    if number(src) >= number(version):
        parser.error('Source versions must precede the target')
if len(set(args.previous)) != len(args.previous):
    parser.error('Repeated source version')
if any(p.resolve().is_relative_to(root) for p in (args.destination,args.secret,args.public)):
    parser.error('Keep output and signing keys outside the source tree')
for cmd in [['php','tools/check-integrity.php'],['python3','tools/build-admin.py','--check']]:
    subprocess.run(cmd,cwd=root,check=True)
out=args.destination.resolve()
out.mkdir(mode=0o700,parents=True,exist_ok=False)
archive=out / f'bazaltix-cms-v{version}.zip'
write_archive(archive, manifest)
sign=['php',str(root/'tools/sign-release.php')]
with tempfile.TemporaryDirectory() as work:
    channel=Path(work)/'input.json'
    primary = True
    for src in args.previous:
        channel.write_bytes(subprocess.check_output(['php',root/'tools/release-channel.php',archive,src]))
        # Older updaters require the entire historical source inventory.
        if number(src) < (2,13,7):
            signed = out/f'migration-from-{src}.json'
        else:
            signed = out/('release-channel.json' if primary else f'release-channel-from-{src}.json')
            primary = False
        signed.write_bytes(subprocess.check_output([*sign,'sign',args.secret,channel,archive]))
        subprocess.run([*sign,'verify',args.public,signed,archive],check=True)
files=sorted(out.iterdir())
(out/'SHA256SUMS.txt').write_text(''.join(f'{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in files))
print('Assets ready for review in',out)
