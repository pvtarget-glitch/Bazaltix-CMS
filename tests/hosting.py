"""Disposable Linux Docker hosting checks. Only the installation ZIP enters the build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile

import requests
from png_fixture import png_rgb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from release_files import check_inventory, write_archive

PROFILES = {'apache82': ('apache', '8.2'), 'nginx83': ('nginx', '8.3'), 'nginx84': ('nginx', '8.4')}
MAILPIT = 'axllent/mailpit:v1.35.1'


def docker(*args, timeout=60, **kwargs):
    return subprocess.check_output(['docker', *args], text=True, timeout=timeout, **kwargs).strip()


def cleanup(*args):
    subprocess.run(['docker', *args], stdout=subprocess.DEVNULL, timeout=60, check=False)


def endpoint(container, port):
    binding = docker('port', container, str(port)+'/tcp')
    assert re.fullmatch(r'127\.0\.0\.1:[0-9]+', binding), binding
    return ('https://' if port == 443 else 'http://') + binding


def prepare(work):
    manifest = check_inventory()
    archive = work/'candidate.zip'
    write_archive(archive, manifest)
    print('ZIP', manifest['version'], hashlib.sha256(archive.read_bytes()).hexdigest(), flush=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(work)
    build = work/'build'
    build.mkdir()
    for name in ('Dockerfile', 'start.sh'):
        shutil.copyfile(ROOT/'tests/hosting'/name, build/name)
    (work/('service-cms-v'+manifest['version'])).rename(build/'site')
    return manifest['version']


def client(cert):
    session = requests.Session()
    session.trust_env = False
    session.verify = str(cert)
    return session


def ready(url, cert):
    deadline = time.monotonic() + 35
    with client(cert) as session:
        while time.monotonic() < deadline:
            try:
                response = session.get(url, timeout=3, allow_redirects=False)
                if response.status_code == 200:
                    return
            except (requests.ConnectionError, requests.Timeout) as exc:
                # The port forward may accept connections before the TLS listener starts.
                if 'CERTIFICATE_VERIFY_FAILED' in str(exc):
                    raise
            time.sleep(.5)
    raise RuntimeError('Service not ready: '+url)


def exercise(site, mail, cert, container, version, php, password):
    def cli(*args):
        return docker('exec', '--user', 'www-data', container, 'php', *args)

    ready(mail+'/api/v1/messages', cert)
    ready(site+'/admin', cert)
    print(cli('tools/check-integrity.php'))
    token = cli('setup.php', '--web').split()[-1]
    assert re.fullmatch('[a-f0-9]{32}', token)
    admin = client(cert)
    url = site+'/admin'
    api = url+'?compact=1&api='

    def authenticate(session, action, **fields):
        form = session.get(url, timeout=10)
        csrf = re.search('name="csrf-token" content="([a-f0-9]+)"', form.text)[1]
        r = session.post(url, data=dict(action=action, csrf=csrf, password=password, **fields), timeout=20)
        assert r.ok and 'id="app"' in r.text, (action,r.status_code)
        assert 'Strict-Transport-Security' in r.headers
        session.headers['X-CSRF-Token'] = re.search('name="csrf-token" content="([a-f0-9]+)"', r.text)[1]
        assert any(c.secure and c.name=='SERVICECMSADMIN' for c in session.cookies)

    with client(cert) as installer:
        authenticate(installer, 'install', token=token, content='demo')
    # Only the login event can generate mail in this isolated installation.
    cli('-r', """require 'core.php'; atomic(ROOT.'/storage/notifications.json',j([
        'email_enabled'=>true, 'email'=>'owner@example.test','email_transport'=>'mail','events'=>['login']
    ]));""")
    authenticate(admin, 'login')

    def get(action):
        r = admin.get(api+action, timeout=20)
        r.raise_for_status()
        return r.json()

    def post(action, **kwargs):
        r = admin.post(api+action, timeout=20, **kwargs)
        if r.status_code == 428:
            proof = admin.post(api+'step-confirm', timeout=20, json={
                'action':action, 'binding':r.json()['binding'], 'password':password})
            proof.raise_for_status()
            r = admin.post(api+action, headers={'X-Step-Up':proof.json()['grant']}, timeout=20, **kwargs)
        r.raise_for_status()
        return r

    checks = {c['title']:c for c in get('diagnostics')['checks']}
    assert checks['PHP 8.2+']['detail'].startswith(php+'.')
    for title in ['PDO SQLite','SQLite активна','GD / WebP','ZipArchive','Fileinfo','Запись в storage',
                  'Запись в uploads','HTTPS','Корень сайта public','Защита файлов учётной записи']:
        assert checks[title]['ok'], title
    state = get('state')
    assert state['version']==version and len(state['pages'])==37
    page = state['pages'][0]
    page['draft']['title'] = 'Hosting QA draft'
    post('page-save', json={'id':page['id'], 'revision':page['revision'], 'data':page['draft']})
    saved = next(x for x in get('state')['pages'] if x['id']==page['id'])
    assert saved['draft']['title']=='Hosting QA draft' and saved['published']==page['published']
    upload = post('upload', files={'image':('sample.png',png_rgb(80,60),'image/png')}).json()['media']
    with client(cert) as guest:
        photo = guest.get(site+upload['path'], timeout=10)
        assert photo.ok and photo.headers['Content-Type'].startswith('image/')
        assert guest.get(api+'state', timeout=10).status_code==401
    with zipfile.ZipFile(io.BytesIO(post('backup',json={}).content)) as backup:
        assert backup.testzip() is None
        assert backup.read(upload['path'].lstrip('/'))==photo.content
        assert json.loads(backup.read('site.json'))['version']==version
    print('HTTPS installation, login, SQLite, draft isolation, GD upload and ZIP OK', flush=True)

    def visit(i):
        with client(cert) as guest:
            start = time.perf_counter()
            r = guest.get(site+('/stiralnye-mashiny' if i%2 else '/'), timeout=15, allow_redirects=False)
            assert r.status_code==200 and '<html' in r.text and not r.cookies, r.status_code
            assert 'Hosting QA draft' not in r.text
            return 1000*(time.perf_counter()-start)
    with ThreadPoolExecutor(4) as pool:
        timings = sorted(pool.map(visit, range(40)))
    print(f'40 requests, 4 clients, median {statistics.median(timings):.1f} ms, p95 {timings[37]:.1f} ms', flush=True)

    with client(cert) as inbox:
        for _ in range(45):
            messages = inbox.get(mail+'/api/v1/messages',timeout=5).json()['messages']
            status = get('notification-status')
            if messages and status['pending']==0:
                break
            time.sleep(2)
        else:
            raise RuntimeError('cron mail timeout: '+str(status['pending'])+' pending')
        assert len(messages)==1 and messages[0]['Subject']=='Bazaltix CMS notification'
        assert messages[0]['To'][0]['Address']=='owner@example.test'
        assert any(x['event']=='login' and x['code']=='accepted' for x in status['delivery'])
        body = inbox.get(mail+'/api/v1/message/'+messages[0]['ID'],timeout=5).json()['Text']
        assert 'Event ID:' in body and password not in body and token not in body
    admin.close()
    print('Login -> queue -> cron -> PHP mail() -> Mailpit, one message OK', flush=True)


def run(profile, interactive):
    server, php = PROFILES[profile]
    project = 'bazaltix-'+secrets.token_hex(6)
    container, mail = project+'-site', project+'-mail'
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        work = Path(tmp)
        version = prepare(work)
        cert = work/'site.crt'
        key = work/'site.key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1,DNS:localhost',
                        '-keyout',key,'-out',cert], check=True, stderr=subprocess.PIPE)
        tag = 'apache' if server=='apache' else 'fpm'
        subprocess.run(['docker','build','--build-arg',f'PHP_IMAGE=php:{php}-{tag}-bookworm',
                        '--build-arg','SERVER='+server,'-t',project,work/'build'], check=True, timeout=700)
        stack.callback(cleanup,'image','rm',project)
        docker('network','create',project)
        stack.callback(cleanup,'network','rm',project)
        docker('create','--name',mail,'--network',project,'--network-alias','mailpit',
               '-p','127.0.0.1::8025','--memory=128m',MAILPIT,timeout=180)
        stack.callback(cleanup,'rm','-f',mail)
        docker('create','--name',container,'--network',project,'--memory=512m','--cpus=2',
               '-p','127.0.0.1::443',project)
        stack.callback(cleanup,'rm','-f',container)
        for file in (cert,key):
            docker('cp',str(file),container+':/tmp/'+file.name)
        docker('start',mail,container)
        password = secrets.token_hex(18)
        try:
            site, mailbox = endpoint(container,443), endpoint(mail,8025)
            exercise(site,mailbox,cert,container,version,php,password)
            if interactive:
                print(f'{site}/admin  owner / {password}\nMailpit: {mailbox}\nCertificate: {cert}')
                input('Press Enter to remove this disposable site. ')
        except Exception:
            subprocess.run(['docker','logs','--tail','25',container])
            subprocess.run(['docker','exec',container,'tail','-5','/tmp/notify.log'])
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=PROFILES)
    parser.add_argument('--interactive', action='store_true')
    args = parser.parse_args()
    if not __debug__ or (args.interactive and not sys.stdout.isatty()):
        parser.error('Enable assertions and use an interactive terminal for --interactive')
    run(args.profile,args.interactive)
