"""Measure an isolated SQLite site with pages and a full showcase. Requires requests."""
import argparse, concurrent.futures, json, os, re, secrets, shutil, socket, statistics, subprocess, tempfile, time
from pathlib import Path
import requests
from benchmark import SEED

PRODUCTS = r'''
$g=id();$items=[];
for($i=0;$i<min($n,500);$i++){
    $items[]=['id'=>id(),'group'=>$g,'slug'=>"model-$i",'title'=>"Model $i",'sku'=>"ITEM-$i",
      'images'=>[],'stock'=>'order','price'=>(string)(1000+$i),'text'=>'Test model',
      'specs'=>'Color: blue','published'=>true,'popular'=>false];
}
$d['products']=productClean(['enabled'=>true,'groups'=>[['id'=>$g,'title'=>'Models','slug'=>'models']],'items'=>$items],$d);
'''
PROBE = """<?php register_shutdown_function(function(){
    file_put_contents(getenv('BENCH_LOG'),memory_get_peak_usage(true)."\\n",FILE_APPEND|LOCK_EX);
});"""


def browser_test(session, base):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'))
        ctx = browser.new_context()
        ctx.add_cookies([dict(name=c.name,value=c.value,url=base) for c in session.cookies])
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        print('Chromium', browser.version)
        for width in (320,360,390,768,1366):
            page.set_viewport_size(dict(width=width,height=800))
            for path, selector in [('/admin','.layout aside'),('/products','main')]:
                start = time.perf_counter()
                page.goto(base+path)
                page.wait_for_selector(selector,state='attached',timeout=15000)
                elapsed = round(1000*(time.perf_counter()-start))
                overflow = page.evaluate('document.documentElement.scrollWidth-innerWidth')
                print(width,path,elapsed,'ms, overflow',overflow,flush=True)
                assert overflow <= 1 and not errors, errors
        browser.close()


def run(src, tmp, args):
    root = tmp/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','.git','__pycache__','vendor','node_modules'))
    (root/'storage').mkdir(mode=0o700)
    shutil.copy2(src/'storage/.htaccess',root/'storage/.htaccess')
    peak = tmp/'peak'
    probe = tmp/'probe.php'
    probe.write_text(PROBE)
    env = dict(os.environ, BENCH_LOG=str(peak))
    for k in ('SERVICE_CMS_STORAGE','PHP_CLI_SERVER_WORKERS'):
        env.pop(k,None)
    password = secrets.token_hex(18)
    def cli(*cmd, data=None):
        return subprocess.check_output(['php','-d','memory_limit=512M',*cmd],cwd=root,env=env,input=data,text=True)
    cli('setup.php',data=password+'\n')
    print(cli('-r',"require 'core.php';echo VERSION.' PHP '.PHP_VERSION;if(!db())exit(2);"),args.memory_limit)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        addr = '127.0.0.1:'+str(sock.getsockname()[1])
    base = 'http://'+addr
    def client():
        s = requests.Session()
        s.trust_env = False
        return s
    guest = client()
    with (tmp/'server.log').open('w') as log:
        proc = subprocess.Popen(['php','-d','memory_limit='+args.memory_limit,'-d','auto_prepend_file='+str(probe),
                                 '-S',addr,'-t','public','router.php'],cwd=root,env=env,stdout=log,stderr=log)
        try:
            for _ in range(100):
                try:
                    with socket.create_connection(('127.0.0.1',int(addr.split(':')[1])),timeout=.1):
                        break
                except OSError:
                    time.sleep(.04)
            for n in (100,500,1000):
                seed = SEED.replace('return $d;});',PRODUCTS+'return $d;});')
                route = json.loads(cli('-r',seed,'--',str(n),'0','0'))['route']
                admin = client()
                token = re.search('name="csrf" value="([a-f0-9]+)"',admin.get(base+'/admin',timeout=20).text)[1]
                login = admin.post(base+'/admin',data=dict(csrf=token,action='login',password=password),timeout=30)
                assert "csrf-token" in login.text, login.status_code
                def measure(name, path, check, session=guest, workers=1):
                    def get(i):
                        s = client() if workers>1 else session
                        start = time.perf_counter()
                        r = s.get(base+path(i),timeout=30,allow_redirects=False)
                        ms = (time.perf_counter()-start)*1000
                        assert r.status_code==200 and check(r), (name,r.status_code,r.headers.get('X-Service-Cache'),r.text[:90])
                        return ms, len(r.content)
                    peak.write_text('')
                    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
                        times, sizes = zip(*pool.map(get,range(args.requests)))
                    values = list(map(int,peak.read_text().split()))
                    assert len(values)==len(times)
                    print(json.dumps(dict(pages=n,products=min(n,500),case=name,requests=len(times),
                          bytes=max(sizes),median_ms=round(statistics.median(times),2),peak_MiB=max(values)/1048576)),flush=True)
                measure('cold',lambda i:route.replace('bench-'+str(n-1),'bench-'+str(n-1-i)),lambda r:r.headers.get('X-Service-Cache')=='MISS')
                hit = lambda r:r.headers.get('X-Service-Cache')=='HIT' and not r.cookies
                measure('hot',lambda i:route,hit)
                measure('hot4',lambda i:route,hit,workers=4)
                measure('catalog',lambda i:'/products?sort=asc',lambda r:'Model ' in r.text)
                measure('item',lambda i:'/products/model-42?test=1',lambda r:'Model 42' in r.text)
                measure('admin',lambda i:'/admin',lambda r:'csrf-token' in r.text,admin)
                measure('state',lambda i:'/admin?compact=1&api=state',lambda r:len(r.json()['pages'])==n,admin)
                admin.headers['X-Bazaltix-State'] = 'shared-v1'
                try:
                    def shared_state(response):
                        rows = response.json()['pages']
                        return len(rows) == n and rows[-1]['published'] == '@draft'
                    measure('state_shared',lambda i:'/admin?compact=1&api=state',shared_state,admin)
                finally:
                    del admin.headers['X-Bazaltix-State']
                measure('products',lambda i:'/admin?api=products-list',lambda r:len(r.json()['items'])==min(n,500),admin)
            if args.browser:
                browser_test(admin,base)
        except Exception:
            print((tmp/'server.log').read_text()[-1400:])
            raise
        finally:
            proc.terminate()
            proc.wait(timeout=10)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--requests',type=int,choices=range(3,41),default=10,metavar='3..40')
    parser.add_argument('--memory-limit',choices=['64M','128M','256M'],default='128M')
    parser.add_argument('--browser',action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        run(args.root.resolve(),Path(tmp),args)
