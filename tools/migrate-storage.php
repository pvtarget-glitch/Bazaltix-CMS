<?php
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
require dirname(__DIR__).'/core.php';
if (!in_array('--offline',$argv,true) || getenv('SERVICE_CMS_STORAGE')==='json') {
    fwrite(STDERR,"Остановите сервер, сделайте закрытую копию всей storage и uploads, затем запустите с --offline (SQLite).\n");
    exit(2);
}
if (!is_file(ROOT.'/storage/site.sqlite') || is_file(ROOT.'/storage/local-dev.json')) {
    fwrite(STDERR,"Нужна существующая база SQLite без конкурирующего JSON.\n"); exit(2);
}
try {
    $preflight = new PDO('sqlite:'.ROOT.'/storage/site.sqlite', null, null, [PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION]);
    $preflight->exec('PRAGMA query_only=ON; PRAGMA busy_timeout=5000;');
    if ($preflight->query('PRAGMA quick_check')->fetchAll(PDO::FETCH_COLUMN)!==['ok']) throw new RuntimeException('SQLite quick_check failed');
    $preflight = null;
    $db=db(); // migration is committed atomically, if needed
    if ($db->query('PRAGMA quick_check')->fetchAll(PDO::FETCH_COLUMN)!==['ok']) throw new RuntimeException('SQLite quick_check failed');
    $d=readSite();
    if (empty($d['auth'])) throw new RuntimeException('CMS не установлена.');
    $p=readPublicSite();
    if (publicProjection($d)!==$p) throw new RuntimeException('Публичная проекция не соответствует состоянию.');
    echo 'Storage layout: '.STORAGE_LAYOUT.'; pages: '.count($d['pages']).'; trash: '.count($d['trash']).'; public: '.count($p['pages'])."; verification OK\n";
} catch (Throwable $e) { fwrite(STDERR,'Миграция/проверка не завершена: '.$e->getMessage()."\n"); exit(1); }
