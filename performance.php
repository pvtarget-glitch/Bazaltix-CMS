<?php
declare(strict_types=1);

// The route index and its generation always commit with the public projection.
function indexProjection(PDO $db, array $public): void
{
    $db->exec('CREATE TABLE IF NOT EXISTS cms_generation (
        id INTEGER PRIMARY KEY CHECK(id=1), digest TEXT NOT NULL, forms INTEGER NOT NULL, valid INTEGER NOT NULL);
        CREATE TRIGGER IF NOT EXISTS cms_changed AFTER UPDATE ON public_state BEGIN UPDATE cms_generation SET valid=0; END;
        CREATE TRIGGER IF NOT EXISTS cms_replaced AFTER INSERT ON public_state BEGIN UPDATE cms_generation SET valid=0; END;
        CREATE TRIGGER IF NOT EXISTS cms_removed AFTER DELETE ON public_state BEGIN UPDATE cms_generation SET valid=0; END;
        CREATE TABLE IF NOT EXISTS cms_paths (
        path TEXT PRIMARY KEY, position INTEGER NOT NULL, dynamic INTEGER NOT NULL) WITHOUT ROWID;');
    unset($public['rev'], $public['publicAuthFingerprint']);
    $digest=hash('sha256',VERSION."\0".j($public));
    if ($db->query('SELECT digest FROM cms_generation WHERE id=1')->fetchColumn()===$digest) {
        $db->exec('UPDATE cms_generation SET valid=1 WHERE id=1');
        return;
    }
    $db->exec('DELETE FROM cms_paths');
    $forms=formsReady($public['settings']);
    $q=$db->prepare('INSERT OR IGNORE INTO cms_paths VALUES(?,?,?)');
    foreach ($public['pages'] as $position=>$row) {
        $p=$row['published'];
        $dynamic=false;
        if ($forms) foreach ($p['blocks'] as $block) {
            $resolved=resolveSharedBlock($block,$public);
            if (($resolved['type']??'')==='form') { $dynamic=true; break; }
        }
        $q->execute([pagePath($p,$public),$position,(int)$dynamic]);
    }
    $db->prepare('INSERT OR REPLACE INTO cms_generation VALUES(1,?,?,1)')->execute([$digest,(int)$forms]);
}

function ensureRouteIndex(PDO $db): void
{
    if ($db->query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cms_generation'")->fetchColumn()
        && $db->query('SELECT valid FROM cms_generation WHERE id=1')->fetchColumn()) return;
    require_once ROOT.'/core.php';
    $lock=storageLock();
    try {
        $db->beginTransaction();
        $raw=$db->query('SELECT payload FROM public_state WHERE id=1')->fetchColumn();
        if ($raw!==false) indexProjection($db,decodeStorage($raw));
        $db->commit();
    } finally {
        if ($db->inTransaction()) $db->rollBack();
        storageUnlock($lock);
    }
}

// Disposable cache, separate from the site database. Failures never block rendering.
function htmlStore(): PDO
{
    static $db;
    if ($db instanceof PDO) return $db;
    umask(0077);
    $file=ROOT.'/storage/performance.sqlite';
    if (is_link($file)) throw new RuntimeException('Недоступен кеш.');
    $cache=new PDO('sqlite:'.$file,null,null,[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
    $cache->exec('PRAGMA busy_timeout=35; PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
        PRAGMA max_page_count=8192; PRAGMA wal_autocheckpoint=256;');
    if (!$cache->query('PRAGMA user_version')->fetchColumn()) {
        $cache->exec('CREATE TABLE IF NOT EXISTS stats (
          id INTEGER PRIMARY KEY, enabled INTEGER, epoch INTEGER, hits INTEGER, misses INTEGER,
          hit_us INTEGER, miss_us INTEGER);
          INSERT OR IGNORE INTO stats VALUES(1,1,1,0,0,0,0);
          CREATE TABLE IF NOT EXISTS html (
          path TEXT PRIMARY KEY,digest TEXT,created INTEGER,body TEXT,bytes INTEGER);
          PRAGMA user_version=1');
    }
    return $db=$cache;
}

function cacheReport(?string $operation=null): array
{
    if (!db()) return ['available'=>false];
    try {
        $cache=htmlStore();
        if ($operation!==null) {
            if (!in_array($operation,['enable','disable','clear'],true)) throw new InvalidArgumentException();
            $cache->beginTransaction();
            $cache->exec('DELETE FROM html');
            $cache->exec('UPDATE stats SET epoch=epoch+1,hits=0,misses=0,hit_us=0,miss_us=0'.
                match ($operation) {'enable'=>',enabled=1','disable'=>',enabled=0',default=>''});
            $cache->commit();
        }
        ensureRouteIndex(db());
        $digest=db()->query('SELECT digest FROM cms_generation WHERE id=1')->fetchColumn();
        $q=$cache->prepare('SELECT count(*) AS entries,coalesce(sum(bytes),0) AS bytes FROM html WHERE digest=? AND created>?');
        $q->execute([bzCacheVersion().'-'.$digest,time()-900]);
        return ['available'=>true,'routes'=>(int)db()->query('SELECT count(*) FROM cms_paths')->fetchColumn()]
            +$cache->query('SELECT enabled,hits,misses,hit_us,miss_us FROM stats WHERE id=1')->fetch(PDO::FETCH_ASSOC)
            +$q->fetch(PDO::FETCH_ASSOC);
    } catch (Throwable $e) {
        if (isset($cache)&&$cache->inTransaction()) $cache->rollBack();
        if ($operation!==null) throw new RuntimeException('Не удалось изменить кеш.');
        return ['available'=>false];
    }
}

function bzCacheVersion():string
{
    $catalog=bzFormsCatalog();
    return VERSION.($catalog['origin'] ? '-'.hash('sha256',serialize($catalog)) : '');
}
function cacheProbe(string $path,int $start): ?array
{
    if ($_SERVER['REQUEST_METHOD']!=='GET'||$_GET||$_COOKIE||!empty($_SERVER['HTTP_COOKIE'])||
        !empty($_SERVER['HTTP_AUTHORIZATION'])||!empty($_SERVER['QUERY_STRING'])) return null;
    $db=db();
    if (!$db) return null;
    try {
        ensureRouteIndex($db);
        $db->beginTransaction();
        $q=$db->prepare('SELECT g.digest,g.forms,r.position,r.dynamic FROM cms_paths r
            JOIN cms_generation g ON g.id=1 AND g.valid=1 JOIN public_state p ON p.id=1 JOIN state s ON s.id=1 WHERE r.path=?');
        $q->execute([$path]);
        $route=$q->fetch(PDO::FETCH_ASSOC);
        $q->closeCursor();
        if (!$route) return null;
        $route['path']=$path;
        $route['digest']=bzCacheVersion().'-'.$route['digest'];
        if ($route['dynamic']) return $route;
        $cache=htmlStore();
        $q=$cache->prepare('SELECT s.epoch,h.body FROM stats s LEFT JOIN html h
            ON h.path=? AND h.digest=? AND h.created>? WHERE s.id=1 AND s.enabled=1');
        $q->execute([$path,$route['digest'],time()-900]);
        $hit=$q->fetch(PDO::FETCH_ASSOC);
        $q->closeCursor();
        if (!$hit) return $route;
        $route['epoch']=$hit['epoch'];
        if ($hit['body']===null) return $route;
        try {
            $cache->prepare('UPDATE stats SET hits=hits+1,hit_us=hit_us+? WHERE epoch=?')
                ->execute([intdiv(hrtime(true)-$start,1000),$hit['epoch']]);
        } catch(Throwable $ignored) {}
        $db->commit();
        header('Vary: Cookie');
        if ($route['forms']) header('Cache-Control: no-store');
        header('X-Service-Cache: HIT');
        echo $hit['body'];
        exit;
    } catch(Throwable $e) { return null; }
}

function cachePut(array $route,string $html,int $start): void
{
    $size=strlen($html);
    if ($size>524288||!$size||str_contains($html,'<form')||str_contains($html,'class="admin-toolbar"')) return;
    try {
        $cache=htmlStore();
        $cache->beginTransaction();
        $q=$cache->prepare('UPDATE stats SET misses=misses+1,miss_us=miss_us+? WHERE enabled=1 AND epoch=?');
        $q->execute([intdiv(hrtime(true)-$start,1000),$route['epoch']]);
        if (!$q->rowCount()) { $cache->rollBack(); return; }
        $cache->prepare('DELETE FROM html WHERE digest<>? OR created<=?')->execute([$route['digest'],time()-900]);
        $cache->exec('DELETE FROM html WHERE rowid IN (SELECT rowid FROM html ORDER BY rowid DESC LIMIT -1 OFFSET 511)');
        while ((int)$cache->query('SELECT sum(bytes) FROM html')->fetchColumn()+$size>24*1024*1024)
            $cache->exec('DELETE FROM html WHERE rowid IN (SELECT rowid FROM html ORDER BY rowid LIMIT 8)');
        $cache->prepare('INSERT OR REPLACE INTO html VALUES(?,?,?,?,?)')
            ->execute([$route['path'],$route['digest'],time(),$html,$size]);
        $cache->commit();
        header('X-Service-Cache: MISS');
    } catch(Throwable $e) {
        if (isset($cache)&&$cache->inTransaction()) $cache->rollBack();
    }
}

// When markup gains new image candidates, keep statistics and reject old in-flight writes.
function invalidateImagePages(): void
{
    if (!db() || !is_file(ROOT.'/storage/performance.sqlite')) return;
    try {
        $cache=htmlStore();
        $cache->beginTransaction();
        $cache->exec('UPDATE stats SET epoch=epoch+1');
        $cache->exec('DELETE FROM html');
        $cache->commit();
    } catch (Throwable $e) {
        if (isset($cache) && $cache->inTransaction()) $cache->rollBack();
        // HTML will also expire normally, and the original source remains valid.
        error_log('Bazaltix CMS: delayed HTML cache refresh');
    }
}
