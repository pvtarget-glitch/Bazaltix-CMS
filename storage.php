<?php
declare(strict_types=1);

// Layout 1: the administrative state, archive rows and public projection share
// a single SQLite transaction. JSON remains a local legacy/test backend.
const STORAGE_LAYOUT = 1;

function storageLock()
{
    umask(0077);
    $lock = fopen(ROOT.'/storage/write.lock', 'c+');
    if (!$lock || !flock($lock, LOCK_EX)) {
        if ($lock) fclose($lock);
        throw new RuntimeException('Не удалось заблокировать хранилище.');
    }
    return $lock;
}

function storageUnlock($lock): void
{
    flock($lock, LOCK_UN);
    fclose($lock);
}

/** No draft, history, trash, password hash, TOTP secret or recovery codes. */
function publicProjection(array $d): array
{
    $out = array_intersect_key($d, array_flip([
        'analyticsEnabled','version','rev','settings','categories','menu','categoryMenus','prices','catalog','redirects','extensions'
    ]));
    $out['pages'] = [];
    foreach (publicPages($d) as $p) {
        $out['pages'][] = ['id'=>$p['id'], 'published'=>$p];
    }
    $out['globalBlocks'] = [];
    foreach ($d['globalBlocks'] as $g) {
        if ($g['published']) $out['globalBlocks'][] = ['id'=>$g['id'], 'published'=>$g['published']];
    }
    if(isset($d['siteConfig'])){
        $out['siteConfig']=$d['siteConfig'];
        if(!moduleOn($d,'catalog'))$out['catalog']=[];
        if(!moduleOn($d,'prices'))$out['prices']=[];
        if(!moduleOn($d,'requests'))$out['settings']['formsEnabled']='no';
        if(!moduleOn($d,'analytics'))unset($out['analyticsEnabled']);
    }
    if(!empty($d['products']['enabled'])&&moduleOn($d,'products'))projectProducts($out,$d);
    $out['publicAuthFingerprint'] = empty($d['auth']) ? '' : ownerFingerprint($d);
    return $out;
}

function decodeStorage(string $payload): array
{
    $d = json_decode($payload, true, 512, JSON_THROW_ON_ERROR);
    if (!is_array($d)) throw new RuntimeException('Некорректное состояние сайта.');
    return $d;
}

function storageSchema(PDO $db): void
{
    $db->exec('CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS public_state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS page_history (owner TEXT PRIMARY KEY NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS global_history (owner TEXT PRIMARY KEY NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS trash (position INTEGER PRIMARY KEY, payload TEXT NOT NULL);');
}

/** Called only in a write transaction. Keep legacy API/backup shape on reconstruction. */
function storeSqliteState(PDO $db, array $d, ?array $scope=null): void
{
    $public = publicProjection($d);
    storeRevisionHistory($db, $d, $scope);
    storeTrashRows($db, $d['trash'], $scope);
    $d['trash'] = [];
    foreach (['state'=>$d,'public_state'=>$public] as $table=>$payload) {
        $q = $db->prepare('INSERT INTO '.$table.'(id,payload) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload');
        $q->execute([j($payload)]);
    }
    indexProjection($db,$public);
}

// History lives in separate tables. Strip it only from the copy stored in state.
function storeRevisionHistory(PDO $db, array &$d, ?array $scope): void
{
    foreach (['pages'=>'page_history','globalBlocks'=>'global_history'] as $key=>$table) {
        $selected = $scope === null ? null : array_fill_keys($scope[$key] ?? [], true);
        $stale = $selected ?? array_fill_keys(
            $db->query('SELECT owner FROM '.$table)->fetchAll(PDO::FETCH_COLUMN), true
        );
        $q = $db->prepare('INSERT INTO '.$table.'(owner,payload) VALUES(?,?) ON CONFLICT(owner) DO UPDATE SET payload=excluded.payload WHERE payload<>excluded.payload');
        foreach ($d[$key] as &$row) {
            if ($selected !== null && !isset($selected[$row['id']])) {
                $row['history'] = [];
                continue;
            }
            if (!empty($row['history'])) {
                $q->execute([$row['id'],j($row['history'])]);
                unset($stale[$row['id']]);
            }
            $row['history'] = [];
        }
        unset($row);
        $delete = $db->prepare('DELETE FROM '.$table.' WHERE owner=?');
        foreach (array_keys($stale) as $owner) $delete->execute([$owner]);
    }
}

function storeTrashRows(PDO $db, array $trash, ?array $scope): void
{
    if ($scope === null) {
        $q = $db->prepare('INSERT INTO trash(position,payload) VALUES(?,?) ON CONFLICT(position) DO UPDATE SET payload=excluded.payload WHERE payload<>excluded.payload');
        foreach (array_values($trash) as $i=>$row) $q->execute([$i,j($row)]);
        $q = $db->prepare('DELETE FROM trash WHERE position>=?');
        $q->execute([count($trash)]);
    } elseif (($scope['trashAction']??'')==='add') {
        $q=$db->prepare('INSERT INTO trash(position,payload) VALUES((SELECT coalesce(max(position),-1)+1 FROM trash),?)');
        $q->execute([j(end($trash))]);
    } elseif (($scope['trashAction']??'')==='remove') {
        $q=$db->prepare('DELETE FROM trash WHERE position=?');$q->execute([$scope['trashPosition']]);
        if($q->rowCount()!==1)throw new RuntimeException('Корзина изменилась.');
    }
}

/** Atomic, idempotent migration, protected by the same lock as normal writes. */
function ensureStorageLayout(PDO $db): void
{
    $layout = (int)$db->query('PRAGMA user_version')->fetchColumn();
    if ($layout === STORAGE_LAYOUT) return;
    require_once ROOT.'/core.php';
    if ($layout !== 0) throw new RuntimeException('Неизвестная версия хранилища.');
    $lock = storageLock();
    try {
        $layout = (int)$db->query('PRAGMA user_version')->fetchColumn();
        if ($layout === STORAGE_LAYOUT) return;
        if ($layout !== 0) throw new RuntimeException('Неизвестная версия хранилища.');
        $db->beginTransaction();
        try {
            storageSchema($db);
            $raw = $db->query('SELECT payload FROM state WHERE id=1')->fetchColumn();
            // Reject an inconsistent layout rather than overwriting archive rows.
            foreach (['public_state','page_history','global_history','trash'] as $table) {
                if ((int)$db->query('SELECT count(*) FROM '.$table)->fetchColumn() !== 0) {
                    throw new RuntimeException('Неполная миграция хранилища.');
                }
            }
            if ($raw !== false) {
                $old = decodeStorage($raw);
                unset($raw);
                if (!isset($old['pages'],$old['settings'],$old['categories']) || !array_key_exists('auth',$old)) {
                    throw new RuntimeException('Некорректная структура старой базы.');
                }
                storeSqliteState($db, upgradeState($old));
            }
            $db->exec('PRAGMA user_version='.STORAGE_LAYOUT);
            $db->commit();
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            throw $e;
        }
    } finally { storageUnlock($lock); }
}

function db(): ?PDO
{
    static $db = false;
    if ($db !== false) return $db;
    if (getenv('SERVICE_CMS_STORAGE') === 'json') {
        if (PHP_SAPI !== 'cli' && !localDevelopment()) throw new RuntimeException('JSON разрешён только для локального тестирования.');
        return $db = null;
    }
    if (!in_array('sqlite', PDO::getAvailableDrivers(), true)) throw new RuntimeException('Установите PHP SQLite.');
    umask(0077);
    $conn = new PDO('sqlite:'.ROOT.'/storage/site.sqlite', null, null, [PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
    $conn->exec('PRAGMA busy_timeout=5000; PRAGMA journal_mode=WAL;');
    @chmod(ROOT.'/storage/site.sqlite',0600);
    ensureStorageLayout($conn);
    return $db = $conn;
}

/** Entry/login needs credentials and settings, not the revision archive. */
function readActiveSite(): array
{
    $db = db();
    if (!$db) return readSite();
    $raw = $db->query('SELECT payload FROM state WHERE id=1')->fetchColumn();
    return upgradeState($raw !== false ? decodeStorage($raw) : blankSite());
}

function readSite(): array
{
    $db = db();
    if (!$db) {
        $file = ROOT.'/storage/local-dev.json';
        return upgradeState(is_file($file) ? decodeStorage(file_get_contents($file)) : blankSite());
    }
    // Consistent snapshot, including archives, even during another request's commit.
    $db->beginTransaction();
    try {
        $raw = $db->query('SELECT payload FROM state WHERE id=1')->fetchColumn();
        if ($raw === false) { $db->commit(); return upgradeState(blankSite()); }
        $d = upgradeState(decodeStorage($raw));
        unset($raw);
        foreach (['pages'=>'page_history','globalBlocks'=>'global_history'] as $key=>$table) {
            $indices = array_flip(array_column($d[$key],'id'));
            $q = $db->query('SELECT owner,payload FROM '.$table);
            while ($row = $q->fetch(PDO::FETCH_ASSOC)) {
                if (!isset($indices[$row['owner']])) throw new RuntimeException('История без владельца.');
                $d[$key][$indices[$row['owner']]]['history'] = decodeStorage($row['payload']);
            }
        }
        $q = $db->query('SELECT payload FROM trash ORDER BY position');
        while (($raw = $q->fetchColumn()) !== false) $d['trash'][] = decodeStorage($raw);
        $db->commit();
        return $d;
    } catch (Throwable $e) {
        if ($db->inTransaction()) $db->rollBack();
        throw $e;
    }
}

function readPublicSite(): array
{
    $db = db();
    if (!$db) return publicProjection(readSite());
    // Single SQL statement: distinguish a fresh installation from a missing projection.
    $row = $db->query('SELECT p.payload, s.id AS installed FROM (SELECT 1 AS id) AS x LEFT JOIN public_state p ON p.id=x.id LEFT JOIN state s ON s.id=x.id')->fetch(PDO::FETCH_ASSOC);
    if ($row['payload'] === null) {
        if ($row['installed'] !== null) throw new RuntimeException('Публичное состояние отсутствует.');
        return publicProjection(upgradeState(blankSite()));
    }
    if ($row['installed'] === null) throw new RuntimeException('Основное состояние отсутствует.');
    $public=decodeStorage($row['payload']);$public['version']=VERSION;return $public;
}

function mutate(callable $fn, ?array $scope=null, bool $replace=false): array
{
    $db = db();
    $lock = storageLock();
    try {
        $initial=$db && $replace ? readActiveSite() : ($db && $scope !== null ? readScopedSite($scope) : readSite());
        if($db && ($scope['trashAction']??'')==='remove'){
            foreach($initial['trash'] as &$row){if($row['id']===$scope['trashId'])$scope['trashPosition']=$row['_position'];unset($row['_position']);}unset($row);
        }
        $data = $fn($initial);unset($initial);
        $data['rev'] = ($data['rev']??0)+1;
        if (!$db) { atomic(ROOT.'/storage/local-dev.json',j($data)); return $data; }
        $db->beginTransaction();
        try {
            storeSqliteState($db,$data,$scope);
            $db->commit();
        } catch (Throwable $e) {
            if ($db->inTransaction()) $db->rollBack();
            throw $e;
        }
        return $data;
    } finally { storageUnlock($lock); }
}

/** Archive access is bounded to one owner. Called under the writer lock for writes. */
function readScopedSite(array $scope): array
{
    $d=readActiveSite(); $db=db();
    if (!$db) return $d;
    foreach (['pages'=>'page_history','globalBlocks'=>'global_history'] as $key=>$table) {
        $q=$db->prepare('SELECT payload FROM '.$table.' WHERE owner=?');
        foreach ($scope[$key]??[] as $owner) {
            $i=idx($d[$key],$owner); if($i<0) continue;
            $q->execute([$owner]); $raw=$q->fetchColumn(); $q->closeCursor();
            $d[$key][$i]['history']=$raw===false?[]:decodeStorage($raw);
        }
    }
    if(isset($scope['trashAction'])){
        $d['trash']=[];$q=$db->query('SELECT position,payload FROM trash ORDER BY position');
        while($row=$q->fetch(PDO::FETCH_ASSOC)){
            $r=decodeStorage($row['payload']);
            if(($scope['trashAction']??'')==='remove'&&$r['id']===$scope['trashId']){$r['_position']=(int)$row['position'];$d['trash'][]=$r;}
            else{$summary=trashSummary($r);$summary['published']=isset($r['published'])?array_intersect_key($r['published'],array_flip(['category'])):null;$d['trash'][]=$summary;}
        }
    }
    return $d;
}
function readOwnerHistory(string $kind,string $owner): array
{
    if(!in_array($kind,['pages','globalBlocks'],true)) throw new RuntimeException('Неизвестный вид истории.');
    $db=db();
    if($db) $db->beginTransaction();
    try {
        $d=$db?readScopedSite([$kind=>[$owner]]):readSite();
        if(!validAdminSession($d)) throw new RuntimeException('Сессия устарела.');
        $r=byId($d[$kind],$owner); if(!$r) throw new RuntimeException('Запись не найдена.');
        if($db) $db->commit();
        return $r['history']??[];
    } catch(Throwable $e){if($db&&$db->inTransaction())$db->rollBack();throw $e;}
}
function trashSummary(array $r): array
{
    return ['id'=>$r['id'],'draft'=>array_intersect_key($r['draft'],array_flip(['title','slug','category'])),'deletedAt'=>$r['deletedAt']??''];
}
/** No archive bodies in normal editor responses. Trash list has metadata only. */
function adminSummary(?array $snapshot = null): array
{
    $db=db();
    if ($snapshot === null) {
        $db?->beginTransaction();
    } elseif ($db && !$db->inTransaction()) {
        throw new LogicException('Missing editor snapshot transaction.');
    }
    try {
        $d=$snapshot ?? readActiveSite();
        if(!validAdminSession($d))throw new RuntimeException('Сессия устарела.');
        foreach (['pages', 'globalBlocks'] as $key) {
            foreach ($d[$key] as $index => $row) {
                if (($row['history'] ?? null) !== []) {
                    $d[$key][$index]['history'] = [];
                }
            }
        }
        if($db){$d['trash']=[];$q=$db->query('SELECT payload FROM trash ORDER BY position');while(($raw=$q->fetchColumn())!==false)$d['trash'][]=trashSummary(decodeStorage($raw));}
        else $d['trash']=array_map('trashSummary',$d['trash']);
        if($db)$db->commit();
        return $d;
    }catch(Throwable $e){if($db&&$db->inTransaction())$db->rollBack();throw $e;}
}
/** Count references in one archive row at a time; ordinary state does not scan history. */
function archiveMediaUsage(): array
{
    $db=db();if(!$db)return mediaUsage(readSite());
    $db->beginTransaction();
    try {
        $d=readActiveSite();if(!validAdminSession($d))throw new RuntimeException('Сессия устарела.');
        $counts=mediaUsage($d);unset($d);
        foreach(['page_history','global_history','trash'] as $table){$q=$db->query('SELECT payload FROM '.$table);while(($raw=$q->fetchColumn())!==false){foreach(mediaUsage(['trash'=>decodeStorage($raw)]) as $path=>$count)$counts[$path]=($counts[$path]??0)+$count;}}
        $db->commit();return $counts;
    }catch(Throwable $e){if($db->inTransaction())$db->rollBack();throw $e;}
}

function assertLegacyBackupBudget(): void
{
    $db=db();
    if($db){
        $bytes=0;
        foreach(['state','page_history','global_history','trash'] as $table)$bytes+=(int)$db->query('SELECT coalesce(sum(length(CAST(payload AS BLOB))),0) FROM '.$table)->fetchColumn();
    }else{$bytes=(int)@filesize(ROOT.'/storage/local-dev.json');}
    if($bytes>BACKUP_JSON_LIMIT)throw new RuntimeException('Архив слишком велик для site.json (16 МиБ). Используйте закрытую офлайн-копию: tools/offline-backup.py.');
    assertBackupMemory($bytes);
}
function assertBackupMemory(int $bytes): void
{
    $limit=ini_parse_quantity((string)ini_get('memory_limit'));
    if($limit>=0&&$bytes*14+24*1024*1024>$limit-memory_get_usage(true))throw new RuntimeException('Недостаточно памяти PHP для безопасной обработки ZIP. Используйте закрытую офлайн-копию или увеличьте memory_limit.');
}
