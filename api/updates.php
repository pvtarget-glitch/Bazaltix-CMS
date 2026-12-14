<?php
declare(strict_types=1);
require_once ROOT.'/api/deploy.php';
require_once ROOT.'/tools/sign-release.php';
require_once ROOT.'/api/github-releases.php';
require_once ROOT.'/api/release-channel.php';
require_once ROOT.'/api/release-archive.php';
const RELEASE_STORE=ROOT.'/storage/updates';

function updateLog(): array
{
    $path=RELEASE_STORE.'/log.json';
    return is_file($path)?json_decode(file_get_contents($path),true,12,JSON_THROW_ON_ERROR):[];
}
function updateChecks(?array $channel): array
{
    $db=db();
    $site=readActiveSite();
    $enabled=count(array_filter($site['extensions']??[],fn($r)=>$r['enabled']));
    $current=deployManifest(file_get_contents(ROOT.'/INTEGRITY.json'));
    $writable=is_writable(ROOT);
    $bytes=githubEnabled()?50331648:16777216;
    foreach($current['files'] as $name=>$hash){
        $path=ROOT.'/'.$name;
        $bytes+=2*(int)@filesize($path);
        if(!deployFixed($name)&&!is_writable(dirname($path)))$writable=false;
    }
    foreach(glob(ROOT.'/public/uploads/*')?:[] as $p)$bytes+=filesize($p);
    foreach(glob(ROOT.'/storage/site.sqlite*')?:[] as $p)$bytes+=2*filesize($p);
    if($db)$bytes+=2*(int)$db->query('PRAGMA page_count')->fetchColumn()*(int)$db->query('PRAGMA page_size')->fetchColumn();
    $free=@disk_free_space(ROOT.'/storage');
    $php=$channel['php']??'8.2.0';
    $conflicts=$channel?incompatibleBlocks($site,$channel['version']):[];
    $checks=[
        ['Версии пакетов'.($conflicts?' · несовместимы '.implode(', ',$conflicts):' · совместимы'),!$conflicts],
        ['PHP '.PHP_VERSION.' · требуется '.$php,version_compare(PHP_VERSION,$php,'>=')],
        ['SQLite · без смены структуры базы',$db!==null&&(int)$db->query('PRAGMA user_version')->fetchColumn()===STORAGE_LAYOUT&&(!$channel||($channel['layout']??null)===STORAGE_LAYOUT)],
        ['ZIP, GD/WebP и Fileinfo',class_exists('ZipArchive')&&function_exists('imagewebp')&&class_exists('finfo')],
        ['Проверка синтаксиса PHP · Tokenizer',function_exists('token_get_all')],
        ['Запись в каталоги программы и закрытое хранилище',$writable&&is_writable(ROOT.'/storage')&&!is_link(RELEASE_STORE)],
        ['Место для снимка · оценка от '.ceil($bytes/1048576).' МиБ',$free!==false&&$free>$bytes],
        ['Расширения · включено '.$enabled.' · формат блоков и тем v1',!$channel||(($channel['blockApi']??null)===1&&($channel['themeApi']??null)===1)],
        ['Сброс кеша PHP',!filter_var(ini_get('opcache.enable'),FILTER_VALIDATE_BOOLEAN)||function_exists('opcache_invalidate')],
    ];
    try{deployVerify(ROOT,$current);$ok=$current['version']===VERSION;}catch(Throwable $e){$ok=false;}
    $checks[]=['Целостность файлов версии '.VERSION,$ok];
    return $checks;
}
function updateStatus(): array
{
    $err='';
    try{$channel=updateChannel();}catch(Throwable $e){$channel=null;$err='Не удалось проверить источник релизов. Проверьте конфигурацию канала.';}
    $checks=updateChecks($channel);
    if($err){
        $checks[]=['Канал или подпись Ed25519 не прошли проверку',false];
        $err=githubEnabled()?'Не удалось проверить GitHub Releases. Проверьте доступ к GitHub, наличие выпуска для этой версии и ключ Ed25519.':'Проверьте адрес канала, подпись, открытый ключ BAZALTIX_RELEASE_KEY и поддержку PHP Sodium.';
    }
    $log=updateLog();
    $available=$channel&&version_compare($channel['version'],VERSION,'>');
    if($available)$checks[]=['Переход с версии '.$channel['from'],$channel['from']===VERSION];
    $last=$log[0]??[];
    $blocked=($last['action']??'')==='install'?incompatibleBlocks(readActiveSite(),$last['from']):[];
    return ['github'=>githubEnabled() ? BAZALTIX_REPO : null,'rollbackConflicts'=>$blocked,'current'=>VERSION,'release'=>$channel,'error'=>$err,'available'=>(bool)$available,
        'checks'=>$checks,'ready'=>!in_array(false,array_column($checks,1),true),
        'rollback'=>(($last['to']??'')===VERSION&&$last['action']==='install'&&is_file(RELEASE_STORE.'/'.$last['id'].'/code/INTEGRITY.json'))?$last:null,
        'history'=>$log,'upload'=>ini_get('upload_max_filesize'),'post'=>ini_get('post_max_size')];
}
function releaseBackup(string $dir,array $current):void
{
    foreach([...array_keys($current['files']),'INTEGRITY.json'] as $file)
        releaseSave($dir.'/code/'.$file,file_get_contents(ROOT.'/'.$file));
    deployVerify($dir.'/code',$current);
    $db=db();
    $db->exec('VACUUM INTO '.$db->quote($dir.'/site.sqlite'));
    $copy=new PDO('sqlite:'.$dir.'/site.sqlite');
    deployCheck($copy->query('PRAGMA quick_check')->fetchColumn()==='ok','Не удалось подтвердить снимок базы.');
    foreach(glob(ROOT.'/storage/*.json')?:[] as $file){
        if(!is_link($file)&&!in_array(basename($file),['admin-sessions.json','release-channel.json'],true))
            releaseSave($dir.'/storage/'.basename($file),file_get_contents($file));
    }
    foreach(glob(ROOT.'/public/uploads/*')?:[] as $file){
        $name=basename($file);
        if(!imagePath('/uploads/'.$name))continue;
        deployCheck(!is_link($file)&&is_file($file),'Проверьте каталог uploads.');
        releaseSave($dir.'/uploads/'.$name,file_get_contents($file));
        deployCheck(hash_file('sha256',$file)===hash_file('sha256',$dir.'/uploads/'.$name),'Ошибка проверки фотографии.');
    }
}
function performUpdate(bool $rollback, array $input): array
{
    global $releaseGate;
    $action=$rollback?'update-rollback':'update-install';
    $channel=$rollback?null:updateChannel();
    deployCheck($rollback||$channel!==null,'Канал релизов не настроен.');
    $archive=$rollback?null:new ReleaseArchive($channel);
    deployCheck(flock($releaseGate,LOCK_EX|LOCK_NB),'Сайт занят. Повторите после завершения других запросов.');
    $lock=storageLock();
    try{
        umask(0077);
        deployCheck(actorName()==='owner'&&validAdminSession(readActiveSite()),'Требуется вход владельца.');
        assertStepAtWrite($action);
        deployCheck(!is_file(ROOT.'/storage/update.pending')&&!in_array(false,array_column(updateChecks($channel),1),true),'Проверка хостинга или файлов не пройдена.');
        $log=updateLog();
        $old=deployManifest(file_get_contents(ROOT.'/INTEGRITY.json'));
        $id=bin2hex(random_bytes(12));
        $dir=RELEASE_STORE.'/'.$id;
        if($rollback){
            $last=$log[0]??[];
            deployCheck(($last['action']??'')==='install'&&$last['to']===VERSION&&$last['id']===($input['id']??''),'Снимок устарел.');
            $src=deploySnapshotDir($last['id']).'/code';
            $raw=file_get_contents($src.'/INTEGRITY.json');
            deployCheck(hash('sha256',$raw)===$last['hash'],'Повреждён снимок.');
            $next=deployManifest($raw);
            deployVerify($src,$next);
            $conflicts=incompatibleBlocks(readActiveSite(),$next['version']);
            deployCheck(!$conflicts,'Сначала экспортируйте и удалите несовместимые пакеты: '.implode(', ',$conflicts));
        }else{
            $src=$dir.'/staged';
            $next=releaseZip($archive,$old,$src);
        }
        releaseBackup($dir,$old);
        $hash=hash_file('sha256',$dir.'/code/INTEGRITY.json');
        $pending=ROOT.'/storage/update.pending';
        $created=array_diff_key($next['files'],$old['files']);
        deployWrite($pending,j(compact('id','hash','log','created')));
        try{
            deployCopyCode($src,$next);
            foreach(array_diff_key($old['files'],$next['files']) as $file=>$unused)
                deployCheck(!deployFixed($file)&&unlink(ROOT.'/'.$file),'Не удалось вернуть предыдущий состав файлов.');
            $event=['action'=>$rollback?'rollback':'install','from'=>VERSION,'to'=>$next['version'],'at'=>time(),'id'=>$id,'hash'=>$hash];
            array_unshift($log,$event);
            deployWrite(RELEASE_STORE.'/log.json',j(array_slice($log,0,30)));
            deployCheck(unlink($pending),'Не удалось завершить установку.');
        } catch(Throwable $e) {
            recoverPending();
            throw $e;
        }
        return $event;
    } finally {
        try {
            if (!$rollback && isset($src)) discardReleaseStage($src);
        } finally {
            storageUnlock($lock);
        }
    }
}
function serveUpdate(string $action): never
{
    if(actorName()!=='owner')reply(['error'=>'Доступ только владельцу.'],403);
    if($action==='update-status')reply(updateStatus());
    if($action==='update-inspect'){
        $status=updateStatus();
        deployCheck($status['ready']&&$status['available'],'Проверьте канал и совместимость.');
        $archive=new ReleaseArchive($status['release']);
        $m=releaseZip($archive,deployManifest(file_get_contents(ROOT.'/INTEGRITY.json')));
        reply(['files'=>count($m['files']),'version'=>$m['version']]);
    }
    deployCheck(in_array($action,['update-install','update-rollback'],true),'Неизвестная операция.');
    $event=performUpdate($action==='update-rollback',$action==='update-rollback'?jsonInput():[]);
    auditEvent($action);
    reply($event);
}
