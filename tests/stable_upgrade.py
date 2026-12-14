"""Install the candidate over the last compact Stable site and exercise rollback."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import tempfile
import time
import zipfile

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('previous', type=Path)
parser.add_argument('assets', type=Path)
parser.add_argument('--live', action='store_true')
args = parser.parse_args()
assets = args.assets.resolve()
source = {f'bazaltix-cms-v{v}.zip': v for v in ('2.14.0', '2.14.1', '2.14.2')}[args.previous.name]
channel = assets/('release-channel.json' if source == '2.14.2' else f'release-channel-from-{source}.json')
feed = json.loads(channel.read_bytes())
root_dir = Path(__file__).resolve().parents[1]
target = json.loads((root_dir/'INTEGRITY.json').read_bytes())['version']
prior = json.loads((root_dir/f'.github/releases/v{source}.json').read_bytes())
assert prior['version'] == source and hashlib.sha256(args.previous.read_bytes()).hexdigest() == prior['sha256']
package = assets/f'bazaltix-cms-v{target}.zip'
assert (feed['from'],feed['version']) == (source,target)
assert feed['sha256'] == hashlib.sha256(package.read_bytes()).hexdigest()
env = dict(os.environ, BAZALTIX_RELEASE_KEY=(assets/'bazaltix-release.pub').read_text().strip(),
           BAZALTIX_GITHUB_UPDATES='1' if args.live else '0')
env.pop('SERVICE_CMS_RELEASE_CHANNEL',None)
env.pop('SERVICE_CMS_STORAGE',None)
with tempfile.TemporaryDirectory() as tmp:
    with zipfile.ZipFile(args.previous) as old:
        old.extractall(tmp)
    root = Path(tmp)/f'service-cms-v{source}'
    previous_manifest = (root/'INTEGRITY.json').read_bytes()
    smtp = root/'composer-smtp.json'
    previous_smtp = smtp.read_bytes() if smtp.exists() else None
    password = secrets.token_hex(20)
    def cli(*cmd, data=None):
        subprocess.run(['php',*cmd],cwd=root,env=env,input=data,text=True,check=True)
    cli('tools/check-integrity.php')
    cli('tools/sign-release.php','verify',assets/'bazaltix-release.pub',channel,package)
    cli('setup.php',data=password+'\n')
    # Capture site.json with the installed version before replacing any code.
    backup = subprocess.check_output(['php','-r','require "core.php"; require "api/responses.php"; echo j(safeData(readSite(), false));'],
                                     cwd=root,env=env,text=True)
    assert json.loads(backup)['version'] == source
    if not args.live:
        (root/'storage/release-channel.json').write_bytes(channel.read_bytes())
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        addr = '127.0.0.1:'+str(sock.getsockname()[1])
    server = subprocess.Popen(['php','-d','memory_limit=256M','-S',addr,'-t','public','router.php'],
                              cwd=root,env=env,stderr=subprocess.DEVNULL)
    try:
        with sync_playwright() as pl:
            browser = pl.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
            page = browser.new_page(viewport={'width':1400,'height':1000})
            page.set_default_timeout(90000)
            page.on('dialog',lambda dialog:dialog.accept())
            page.goto('http://'+addr+'/admin')
            page.fill('main.login input[name=password]',password)
            page.click('main.login button.primary')
            def center():
                page.click('aside nav [data-view=updates]')
                page.wait_for_selector('.update-version')
            def confirm(action):
                page.click('[data-action='+action+']')
                page.fill('dialog input[name=password]',password)
                page.click('dialog button.primary')
                page.wait_for_selector('#release-center a[href="/admin"]')
                cli('tools/check-integrity.php')
            def version():
                return json.loads((root/'INTEGRITY.json').read_bytes())['version']
            assert version()==source
            center()
            if args.live:
                assert 'GitHub' in page.inner_text('.update-version')
            else:
                page.set_input_files('#release-file',package)
            page.click('[data-action=update-inspect]')
            page.wait_for_selector('[data-action=update-install]:enabled')
            confirm('update-install')
            assert version()==target
            cli('-r', 'require "core.php"; require "restore.php";'
                '$old=json_decode(stream_get_contents(STDIN),true,512,JSON_THROW_ON_ERROR);'
                '$next=validateBackup($old);'
                'if($next["version"]!==VERSION || array_column($old["pages"],"id")!==array_column($next["pages"],"id")) exit(1);',
                data=backup)
            with zipfile.ZipFile(package) as z:
                assert (root/'INTEGRITY.json').read_bytes()==z.read(f'service-cms-v{target}/INTEGRITY.json')
            event=json.loads((root/'storage/updates/log.json').read_bytes())[0]
            snapshot=root/'storage/updates'/event['id']
            assert (snapshot/'site.sqlite').is_file()
            with sqlite3.connect(snapshot/'site.sqlite') as db:
                assert db.execute('pragma quick_check').fetchone()==('ok',)
            assert list((snapshot/'uploads').glob('*.webp'))
            print(f'{source} -> {target} verified, source:', 'GitHub Releases' if args.live else 'local signed ZIP',flush=True)
            page.reload()
            center()
            confirm('update-rollback')
            assert version()==source and not (root/'storage/update.pending').exists()
            assert (root/'INTEGRITY.json').read_bytes() == previous_manifest
            assert (smtp.read_bytes() if smtp.exists() else None) == previous_smtp
            assert page.request.get('http://'+addr+'/').ok
            print(f'Rollback to {source} OK')
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
