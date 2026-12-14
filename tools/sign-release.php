<?php
declare(strict_types=1);
// Flat, typed channel v1. The key is always supplied independently by the operator.
function releaseMessage(array $channel): string
{
    unset($channel['signature']);
    $keys=['blockApi','changes','from','layout','php','product','sha256','themeApi','version'];
    ksort($channel,SORT_STRING);
    if(array_keys($channel)!==$keys) throw new RuntimeException('Неверные поля канала.');
    foreach($channel as $k=>$value){
        if(in_array($k,['layout','blockApi','themeApi'],true)?!is_int($value):!is_string($value))
            throw new RuntimeException('Неверный тип поля канала.');
    }
    return "Bazaltix CMS release v1\n".json_encode($channel,JSON_THROW_ON_ERROR|JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES);
}
function releaseKeyBytes(string $encoded,int $length):string
{
    $bytes=base64_decode(trim($encoded),true);
    if($bytes===false || strlen($bytes)!==$length)throw new RuntimeException('Некорректный ключ или подпись.');
    return $bytes;
}
function verifyReleaseSignature(array $channel,string $trusted):void
{
    if(!function_exists('sodium_crypto_sign_verify_detached'))throw new RuntimeException('Для Ed25519 нужен PHP Sodium.');
    $sig=$channel['signature']??null;
    if(!is_string($sig)||!sodium_crypto_sign_verify_detached(releaseKeyBytes($sig,64),releaseMessage($channel),releaseKeyBytes($trusted,32)))
        throw new RuntimeException('Подпись релиза не подтверждена.');
}
function releaseCli(string $cmd,array $args):void
{
    if(!function_exists('sodium_crypto_sign_keypair'))throw new RuntimeException('Установите PHP Sodium.');
    if($cmd==='keygen'&&count($args)===1){
        umask(0077);
        $pair=sodium_crypto_sign_keypair();
        $f=@fopen($args[0],'xb');
        if(!$f)throw new RuntimeException('Выберите новый файл для секретного ключа.');
        $key=base64_encode(sodium_crypto_sign_secretkey($pair))."\n";
        if(fwrite($f,$key)!==strlen($key)||!fclose($f))throw new RuntimeException('Не удалось записать ключ.');
        echo base64_encode(sodium_crypto_sign_publickey($pair)).PHP_EOL;
        return;
    }
    if(!in_array($cmd,['sign','verify'],true)||count($args)!==3)
        throw new RuntimeException("keygen SECRET > PUBLIC\nsign SECRET CHANNEL ZIP > SIGNED\nverify PUBLIC SIGNED ZIP");
    [$keyFile,$feed,$zip]=$args;
    foreach($args as $path)if(str_contains($path,'://')||!is_file($path)||!is_readable($path))throw new RuntimeException('Проверьте локальные файлы.');
    $channel=json_decode(file_get_contents($feed,false,null,0,32769),true,8,JSON_THROW_ON_ERROR);
    if(!is_array($channel)||($channel['product']??null)!=='service-cms'||!hash_equals(hash_file('sha256',$zip),$channel['sha256']??''))
        throw new RuntimeException('Архив не соответствует каналу.');
    $key=file_get_contents($keyFile,false,null,0,256);
    if($cmd==='sign'){
        $secret=releaseKeyBytes($key,64);
        $channel['signature']=base64_encode(sodium_crypto_sign_detached(releaseMessage($channel),$secret));
        verifyReleaseSignature($channel,base64_encode(sodium_crypto_sign_publickey_from_secretkey($secret)));
        echo json_encode($channel,JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR).PHP_EOL;
    }else{
        verifyReleaseSignature($channel,$key);
        echo 'Ed25519 + SHA-256 OK'.PHP_EOL;
    }
}
if(PHP_SAPI==='cli' && realpath($_SERVER['SCRIPT_FILENAME']??'')===__FILE__){
    try{releaseCli($argv[1]??'',array_slice($argv,2));}
    catch(Throwable $e){fwrite(STDERR,$e->getMessage().PHP_EOL);exit(1);}
}
