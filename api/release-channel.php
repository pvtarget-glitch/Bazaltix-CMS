<?php
declare(strict_types=1);
function updateChannel(): ?array
{
    // Only the deployment operator can choose the source. Never follow a location from a request or a ZIP.
    $endpoint=getenv('SERVICE_CMS_RELEASE_CHANNEL');
    if(githubEnabled()){
        deployCheck(!$endpoint && trim((string)getenv('BAZALTIX_RELEASE_KEY'))!=='','Укажите доверенный ключ GitHub и отключите альтернативный HTTPS-канал.');
        $raw=githubRead(BAZALTIX_RELEASES.'latest/download/release-channel.json',32768);
    }elseif($endpoint){
        deployCheck(preg_match('~^https://[a-z0-9.-]+/[a-zA-Z0-9_./-]+$~iD',$endpoint)===1,'Нужен HTTPS-адрес файла канала.');
        $ctx=stream_context_create(['http'=>['timeout'=>4,'follow_location'=>0,'max_redirects'=>0]]);
        $raw=@file_get_contents($endpoint,false,$ctx,0,32769);
        deployCheck(isset($http_response_header[0])&&preg_match('~^HTTP/\S+ 200\b~',$http_response_header[0])===1,'Канал обновлений не ответил. Повторите проверку позже.');
    }else{
        $path=ROOT.'/storage/release-channel.json';
        if(!is_file($path))return null;
        deployCheck(!is_link($path),'Проверьте файл канала.');
        $raw=file_get_contents($path,false,null,0,32769);
    }
    $v=readVerifiedChannel($raw);
    if(githubEnabled() && version_compare($v['version'],VERSION,'>') && $v['from']!==VERSION){
        $other=readVerifiedChannel(githubRead(BAZALTIX_RELEASES.'latest/download/release-channel-from-'.VERSION.'.json',32768));
        deployCheck($other['from']===VERSION && $other['version']===$v['version'] && $other['sha256']===$v['sha256'],'Нет подтверждённого перехода с этой версии.');
        return $other;
    }
    return $v;
}
function readVerifiedChannel(string $raw):array
{
    deployCheck(is_string($raw)&&strlen($raw)<=32768,'Не удалось прочитать канал.');
    $v=json_decode($raw,true,8,JSON_THROW_ON_ERROR);
    deployCheck(($v['product']??null)==='service-cms' && is_string($v['changes']??null) &&
        preg_match('/^[0-9a-f]{64}$/D',$v['sha256']??'')===1,'Некорректная запись релиза.');
    foreach(['version','from','php'] as $k)deployCheck(is_string($v[$k]??null)&&preg_match('/^\d+\.\d+\.\d+$/D',$v[$k])===1,'Нет корректной версии в канале.');
    $trusted=getenv('BAZALTIX_RELEASE_KEY');
    if($trusted!==false || array_key_exists('signature',$v)){
        deployCheck($trusted!==false && trim($trusted)!=='','Для подписанного канала задайте BAZALTIX_RELEASE_KEY.');
        verifyReleaseSignature($v,$trusted);
    }
    return $v;
}
