<?php
declare(strict_types=1);

const RELEASE_MAX_BYTES = 32 * 1024 * 1024;

function uploadedReleasePath(): string
{
    $file = $_FILES['release'] ?? null;
    deployCheck(is_array($file) && ($file['error'] ?? null) === UPLOAD_ERR_OK
        && is_string($file['tmp_name'] ?? null) && is_uploaded_file($file['tmp_name'])
        && $file['size'] <= RELEASE_MAX_BYTES,
        'Выберите ZIP до 32 МиБ и проверьте лимиты PHP.');
    return $file['tmp_name'];
}

// The confirmation grant is bound to the exact archive requested by the owner.
function updateUploadDigest(): string
{
    return githubRequestHash() ?? hash_file('sha256', uploadedReleasePath());
}

final class ReleaseArchive
{
    public readonly string $path;
    private $stream = null;

    public function __construct(public readonly array $channel)
    {
        deployCheck($channel['from'] === VERSION && version_compare($channel['version'], VERSION, '>'),
            'Выпуск не подходит для установленной версии.');
        $hash = githubRequestHash();
        if ($hash === null) {
            $this->path = uploadedReleasePath();
        } else {
            deployCheck(isset($channel['signature']) && hash_equals($channel['sha256'], $hash),
                'Выпуск изменился. Проверьте обновления заново.');
            $this->stream = githubArchive($channel);
            $this->path = stream_get_meta_data($this->stream)['uri'];
        }
        deployCheck(hash_equals($channel['sha256'], hash_file('sha256', $this->path)),
            'SHA-256 архива не совпадает с доверенным каналом.');
    }
}

function releaseZip(ReleaseArchive $archive, array $old, ?string $dest = null): array
{
    $channel = $archive->channel;
    $zip=new ZipArchive();
    deployCheck($zip->open($archive->path,ZipArchive::RDONLY)===true,'Не удалось открыть ZIP.');
    try{
        $prefix='service-cms-v'.$channel['version'].'/';
        $raw=$zip->getFromName($prefix.'INTEGRITY.json',131073);
        deployCheck(is_string($raw),'Не найден манифест поставки.');
        $m=deployManifest($raw);
        deployCheck($m['version']===$channel['version']&&!array_diff_key($old['files'],$m['files']),'Нужен переход через отдельную установку. Изменён состав обязательных файлов.');
        $total=0;
        foreach($m['files'] as $file=>$hash){
            $path=ROOT.'/'.$file;
            $stat=$zip->statName($prefix.$file);
            deployCheck($stat&&$stat['size']<=8388608&&($total+=$stat['size'])<=50331648,'Отсутствует или слишком велик файл '.$file);
            if(deployFixed($file))deployCheck(($old['files'][$file]??'')===$hash,'Для замены загрузчика, зависимостей или встроенных файлов используйте перенос в новый каталог.');
            if(!isset($old['files'][$file]))deployCheck(!file_exists($path)&&!is_link($path)&&realpath(dirname($path))===dirname($path)&&is_writable(dirname($path))&&
                (!str_starts_with($file,'public/')||preg_match('~^public/assets/[a-zA-Z0-9_-]+\.(js|css)$~D',$file)),'Конфликт нового файла '.$file);
            $body=$zip->getFromName($prefix.$file,8388609);
            deployCheck(is_string($body)&&hash('sha256',$body)===$hash,'Повреждён файл '.$file);
            if($file==='bootstrap.php')deployCheck(str_contains($body,"const VERSION = '".$m['version']."';"),'Версия программы не совпадает.');
            if(str_ends_with($file,'.php'))token_get_all($body,TOKEN_PARSE);
            if($dest)releaseSave($dest.'/'.$file,$body);
        }
        if($dest)releaseSave($dest.'/INTEGRITY.json',$raw);
        return $m;
    }finally{$zip->close();}
}
function releaseSave(string $file,string $data):void
{
    $dir=dirname($file);
    if(!is_dir($dir))deployCheck(mkdir($dir,0700,true),'Ошибка создания каталога.');
    deployCheck(file_put_contents($file,$data)===strlen($data),'Ошибка записи снимка.');
}

// Only disposable files written to this installation's staging directory are removed.
function discardReleaseStage(string $stage): void
{
    if (!is_dir($stage) || is_link($stage)) return;
    $entries = new RecursiveIteratorIterator(
        new RecursiveDirectoryIterator($stage, FilesystemIterator::SKIP_DOTS),
        RecursiveIteratorIterator::CHILD_FIRST
    );
    foreach ($entries as $entry) {
        if ($entry->isLink() || !$entry->isDir()) @unlink($entry->getPathname());
        else @rmdir($entry->getPathname());
    }
    @rmdir($stage);
}
