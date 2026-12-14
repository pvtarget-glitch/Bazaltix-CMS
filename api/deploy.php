<?php
declare(strict_types=1);
// This file and public/index.php stay fixed throughout a compatible update.
function deployCheck(bool $ok,string $why): void
{
    if(!$ok) throw new RuntimeException($why);
}
function deployManifest(string $raw): array
{
    deployCheck(strlen($raw)<=131072,'Слишком большой манифест.');
    $m=json_decode($raw,true,16,JSON_THROW_ON_ERROR);
    deployCheck(is_array($m['files']??null)&&count($m['files'])<=500&&isset($m['files']['bootstrap.php'],$m['files']['entry.php'],$m['files']['public/index.php'])&&
        is_string($m['version']??null)&&preg_match('/^\d+\.\d+\.\d+$/D',$m['version'])===1,'Неверный манифест релиза.');
    foreach($m['files'] as $name=>$hash) {
        deployCheck(is_string($name)&&preg_match('~^(?:[a-zA-Z0-9_-]+/)*(?:[a-zA-Z0-9_-][a-zA-Z0-9._-]*|\.htaccess|\.gitkeep)$~D',$name)===1&&
            ($name==='storage/.htaccess'||!preg_match('~^(?:storage/|vendor/|INTEGRITY\.json$)~i',$name))&&is_string($hash)&&preg_match('/^[0-9a-f]{64}$/D',$hash)===1,'Недопустимый путь или хеш в манифесте.');
    }
    return $m;
}
function deployFixed(string $file): bool
{
    return str_starts_with($file,'public/uploads/') || in_array($file,['storage/.htaccess','public/index.php','api/deploy.php','tools/recover-update.php','router.php','.htaccess','public/.htaccess','composer.json'],true);
}
function deployWrite(string $path,string $contents,int $mode=0600): void
{
    $tmp=tempnam(ROOT.'/storage','deploy-');
    deployCheck($tmp!==false,'Не удалось подготовить запись.');
    try{
        deployCheck(file_put_contents($tmp,$contents)===strlen($contents)&&chmod($tmp,$mode)&&rename($tmp,$path),'Не удалось заменить файл. Проверьте права и свободное место.');
        if(str_ends_with($path,'.php')&&function_exists('opcache_invalidate')) @opcache_invalidate($path,true);
    }finally{if(is_file($tmp))@unlink($tmp);}
}
function deployVerify(string $dir,array $m): void
{
    foreach($m['files'] as $name=>$hash){
        $p=$dir.'/'.$name;
        deployCheck(is_file($p)&&realpath($p)===$p&&hash_file('sha256',$p)===$hash,'Файл изменён или отсутствует — '.$name);
    }
}
function deploySnapshotDir(string $id): string
{
    deployCheck(preg_match('/^[0-9a-f]{24}$/D',$id)===1,'Неизвестный снимок.');
    $dir=ROOT.'/storage/updates/'.$id;
    deployCheck(realpath($dir)===$dir,'Каталог снимка недоступен.');
    return $dir;
}
function deployCopyCode(string $source,array $manifest): void
{
    deployVerify($source,$manifest);
    foreach($manifest['files'] as $file=>$hash){
        if(deployFixed($file))continue;
        $dst=ROOT.'/'.$file;
        deployCheck(realpath(dirname($dst))===dirname($dst)&&!is_link($dst),'Недоступен каталог '.$file);
        if(is_file($dst)&&hash_file('sha256',$dst)===$hash)continue;
        $data=file_get_contents($source.'/'.$file);
        deployCheck(is_string($data)&&hash('sha256',$data)===$hash,'Не удалось прочитать файл релиза.');
        deployWrite($dst,$data,is_file($dst)?fileperms($dst)&0777:0644);
    }
    deployWrite(ROOT.'/INTEGRITY.json',file_get_contents($source.'/INTEGRITY.json'),0644);
    clearstatcache();
    deployVerify(ROOT,$manifest);
}
function recoverPending(): void
{
    $pending=ROOT.'/storage/update.pending';
    if(!is_file($pending))return;
    $info=json_decode(file_get_contents($pending),true,16,JSON_THROW_ON_ERROR);
    $dir=deploySnapshotDir($info['id']).'/code';
    $raw=file_get_contents($dir.'/INTEGRITY.json');
    deployCheck(hash('sha256',$raw)===$info['hash'],'Повреждён манифест снимка.');
    deployCopyCode($dir,deployManifest($raw));
    foreach($info['created'] as $file=>$hash){
        $p=ROOT.'/'.$file;
        if(!is_file($p))continue;
        deployCheck(realpath($p)===$p&&!str_contains($file,'..')&&hash_file('sha256',$p)===$hash&&unlink($p),'Проверьте новый файл '.$file);
    }
    deployWrite(ROOT.'/storage/updates/log.json',json_encode($info['log'],JSON_THROW_ON_ERROR));
    deployCheck(unlink($pending),'Не удалось завершить восстановление.');
}
