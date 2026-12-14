"""Inject write interruptions in a disposable copy. No hooks in production code."""
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import tempfile

SRC = Path(__file__).resolve().parents[1]
ENV = os.environ.copy()
ENV.pop('SERVICE_CMS_STORAGE', None)


def php(code, **kwargs):
    return subprocess.check_output(['php', '-r', 'require "core.php";' + code],
                                   cwd=root, env=ENV, timeout=20, **kwargs)


def snapshot():
    return php("""
        if (db()->query('PRAGMA integrity_check')->fetchColumn() !== 'ok') exit(2);
        echo j([readSite(), readPublicSite()]);
    """)


def interrupt_writer():
    # A connection-local trigger pauses the normal mutate() path after both
    # state rows and revision history have been written, before commit.
    code = """
        require 'core.php';
        db()->sqliteCreateFunction('pause_writer', static function () {
            echo "ready\\n";
            fflush(STDOUT);
            sleep(30);
            return 0;
        }, 0);
        db()->exec('CREATE TEMP TRIGGER pause_write AFTER UPDATE ON public_state
                    BEGIN SELECT pause_writer(); END');
        mutate(static function ($d) {
            $d['settings']['phone'] = 'interrupted';
            $d['pages'][0]['history'][] = ['at'=>'2026-01-01','page'=>$d['pages'][0]['draft']];
            return $d;
        });
    """
    with subprocess.Popen(['php', '-r', code], cwd=root, env=ENV, stdout=subprocess.PIPE) as writer:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(writer.stdout, selectors.EVENT_READ)
                assert selector.select(10) and writer.stdout.readline() == b'ready\n'
            assert snapshot() == before, 'reader observed an uncommitted change'
        finally:
            writer.kill()
            writer.wait(timeout=5)
        assert writer.returncode == -signal.SIGKILL


def limit_size():
    import resource
    signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024))


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp) / 'cms'
    shutil.copytree(SRC, root, ignore=shutil.ignore_patterns('.git', 'storage', 'vendor', '__pycache__'))
    (root / 'storage').mkdir(mode=0o700)
    target = root / 'storage' / 'fixture.json'
    target.write_bytes(b'{}')
    if os.name == 'posix':
        result = php("""
            try { atomic('storage/fixture.json', str_repeat('x', 8192)); }
            catch (RuntimeException $error) { echo 'rejected'; }
        """, preexec_fn=limit_size)
        assert result == b'rejected' and target.read_bytes() == b'{}'
        assert not list(target.parent.glob('tmp*'))
        print('Short write rejected and original file preserved')
    php("""atomic('storage/fixture.json', '[]');""")
    assert target.read_bytes() == b'[]'
    if os.name == 'posix':
        assert target.stat().st_mode & 0o777 == 0o600
        php("""mutate(static fn($old) => upgradeState(blankSite()));""")
        before = snapshot()
        interrupt_writer()
        assert snapshot() == before, 'interrupted write changed persisted state'
        php("""mutate(static function ($d) { $d['settings']['phone']='retry'; return $d; });""")
        assert php("""echo readSite()['settings']['phone'].'/'.readPublicSite()['settings']['phone'];""") == b'retry/retry'
        print('SQLite rollback after SIGKILL, concurrent reader and retry OK')
