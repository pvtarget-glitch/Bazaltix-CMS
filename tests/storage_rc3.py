"""RC3 storage regression. SQLite integration is mandatory in --release mode."""
import copy, json, os, pathlib, shutil, sqlite3, subprocess, tempfile

src=pathlib.Path(__file__).resolve().parents[1]
env=os.environ.copy()
with tempfile.TemporaryDirectory() as tmp:
    root=pathlib.Path(tmp)/'cms'
    shutil.copytree(src,root,ignore=shutil.ignore_patterns('*.sqlite*','local-dev.json','*.lock','__pycache__'))
    def php(code, *, input=None, check=True):
        return subprocess.run(['php','-d','memory_limit=512M','-r','require "core.php";'+code],cwd=root,env=env,input=input,text=True,capture_output=True,check=check,timeout=60)
    seed=r'''
    $d=upgradeState(blankSite());$d['auth']=password_hash('test-only-password-123',PASSWORD_DEFAULT);$d['authEpoch']='test-epoch';$d['twoFactor']=['secret'=>'TEST_ONLY','lastStep'=>42,'recovery'=>['synthetic']];$d['rev']=123;
    $p=$d['pages'][0]['draft'];$p['blocks'][0]['title']='DRAFT_ONLY';$d['pages'][0]['draft']=$p;$d['pages'][0]['history']=[['at'=>'2026-01-01','page'=>$p]];
    $p=page('HIDDEN_ONLY','hidden-test','',[block('text','Hidden')]);$d['pages'][]=['id'=>$p['id'],'draft'=>$p,'published'=>null,'history'=>[]];
    $p=page('TRASH_ONLY','trash-test','',[block('text','Trash')]);$d['trash'][]=['id'=>$p['id'],'draft'=>$p,'published'=>$p,'history'=>[['at'=>'2026-01-01','page'=>$p]],'deletedAt'=>'2026-01-01'];
    $b=block('text','GLOBAL_PUBLIC');$g=block('text','GLOBAL_DRAFT_ONLY');$d['globalBlocks'][]=['id'=>id(),'title'=>'Shared','draft'=>$g,'published'=>$b,'history'=>[['at'=>'2026-01-01','title'=>'Old','block'=>$g]]];
    echo j($d);'''
    expected=json.loads(php(seed).stdout)
    projection=json.loads(php('$d=json_decode(stream_get_contents(STDIN),true,512,JSON_THROW_ON_ERROR);echo j(publicProjection($d));',input=json.dumps(expected)).stdout)
    assert all(k not in projection for k in ('auth','twoFactor','authEpoch','installToken','trash','templates','media','designThemes'))
    assert all(set(r)=={'id','published'} for r in projection['pages']+projection['globalBlocks'])
    assert len(projection['pages'])==37 and 'GLOBAL_PUBLIC' in json.dumps(projection)
    assert all(v not in json.dumps(projection) for v in ('DRAFT_ONLY','HIDDEN_ONLY','TRASH_ONLY','TEST_ONLY',expected['auth']))
    assert projection['publicAuthFingerprint'] and projection['rev']==123
    assert php(r'''require ROOT.'/render.php';$d=upgradeState(json_decode(stream_get_contents(STDIN),true,512,JSON_THROW_ON_ERROR));$p=publicProjection($d);foreach(publicPages($d) as $page){ob_start();renderPage($page,$d);$a=ob_get_clean();ob_start();renderPage($page,$p);$b=ob_get_clean();if($a!==$b)exit(2);}echo 'OK';''',input=json.dumps(expected)).stdout=='OK'
    print('Public projection: no draft/archive/account secrets; same HTML for all 37 pages: OK')
    legacy=copy.deepcopy(expected);legacy['version']='1.0.0-rc2'
    if env.get('SERVICE_CMS_STORAGE')=='json':
        (root/'storage/local-dev.json').write_text(json.dumps(legacy))
        assert json.loads(php('echo j(readSite());').stdout)==expected
        assert json.loads(php('echo j(readPublicSite());').stdout)==projection
        print('JSON compatibility and projection: OK; physical SQLite migration skipped in JSON mode')
    else:
        dbpath=root/'storage/site.sqlite'
        with sqlite3.connect(dbpath) as db:
            db.execute('CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
            db.execute('INSERT INTO state VALUES(1,?)',(json.dumps(legacy),))
        assert json.loads(php('echo j(readSite());').stdout)==expected
        assert json.loads(php('echo j(readSite());').stdout)==expected # idempotent
        assert json.loads(php('echo j(readPublicSite());').stdout)==projection
        active=json.loads(php('echo j(readActiveSite());').stdout);assert active['auth']==expected['auth'] and not active['trash'] and not active['pages'][0]['history']
        def snapshot():
            with sqlite3.connect(dbpath) as db:
                return {t:db.execute('SELECT * FROM '+t+' ORDER BY 1').fetchall() for t in ('state','public_state','page_history','global_history','trash')}
        with sqlite3.connect(dbpath) as db:
            assert db.execute('PRAGMA user_version').fetchone()==(1,)
            assert db.execute('PRAGMA integrity_check').fetchall()==[('ok',)]
            assert db.execute('PRAGMA journal_mode').fetchone()==('wal',)
            stored=json.loads(db.execute('SELECT payload FROM state').fetchone()[0]);assert not stored['trash'] and not any(r['history'] for r in stored['pages']+stored['globalBlocks'])
            assert all(db.execute('SELECT count(*) FROM '+t).fetchone()==(1,) for t in ('page_history','global_history','trash'))
        print('Real RC2 SQLite migration, complete equality, archive layout and idempotence: OK')
        before=snapshot()
        with sqlite3.connect(dbpath) as db:
            db.execute("CREATE TRIGGER test_fail BEFORE UPDATE ON public_state BEGIN SELECT RAISE(ABORT,'test rollback'); END")
        result=php("mutate(function($d){$d['pages'][0]['history']=[];$d['trash']=[];$d['authEpoch']='changed';return $d;});",check=False)
        assert result.returncode!=0 and snapshot()==before
        with sqlite3.connect(dbpath) as db: db.execute('DROP TRIGGER test_fail')
        assert json.loads(php('echo j(readSite());').stdout)==expected
        print('Real SQLite transaction rollback on failed public projection write: OK')
        updated=json.loads(php("echo j(mutate(function($d){$d['pages'][0]['published']=$d['pages'][0]['draft'];$d['authEpoch']='changed';$d['trash']=[];return $d;}));").stdout)
        public=json.loads(php('echo j(readPublicSite());').stdout)
        assert public['rev']==124 and public['publicAuthFingerprint']!=projection['publicAuthFingerprint'] and 'DRAFT_ONLY' in json.dumps(public)
        assert not updated['trash'] and not snapshot()['trash']
        # Public read must not touch the archived history: make only that row invalid.
        with sqlite3.connect(dbpath) as db: db.execute("UPDATE page_history SET payload='invalid'")
        assert json.loads(php('echo j(readPublicSite());').stdout)==public
        assert php('readSite();',check=False).returncode!=0
        with sqlite3.connect(dbpath) as db: db.execute('DELETE FROM public_state')
        assert php('readPublicSite();',check=False).returncode!=0
        print('Public commit/revocation, independent archive reads, missing projection fails closed: OK')
        # A malformed legacy payload must not advance the layout or replace data.
        for path in (dbpath,root/'storage/site.sqlite-wal',root/'storage/site.sqlite-shm'):
            path.unlink(missing_ok=True)
        with sqlite3.connect(dbpath) as db:
            db.execute('CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL)')
            db.execute('INSERT INTO state VALUES(1,?)',('invalid legacy JSON',))
        assert php('readSite();',check=False).returncode!=0
        with sqlite3.connect(dbpath) as db:
            assert db.execute('PRAGMA user_version').fetchone()==(0,)
            assert db.execute('SELECT payload FROM state').fetchone()==('invalid legacy JSON',)
            assert not db.execute("SELECT name FROM sqlite_master WHERE name='public_state'").fetchall()
        print('Malformed legacy migration rolls back schema and original payload: OK')
