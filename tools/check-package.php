<?php
declare(strict_types=1);
if (PHP_SAPI!=='cli') {http_response_code(404); exit;}
require dirname(__DIR__).'/core.php';
if ($argc<2) {fwrite(STDERR,"php tools/check-package.php file.json [...]\n"); exit(2);}
$status=0;
foreach (array_slice($argv,1) as $path) {
    try {
        if (str_contains($path,'://') || is_link($path) || !is_file($path) || !is_readable($path) || filesize($path)>16384)
            throw new RuntimeException('Выберите локальный файл до 16 КиБ.');
        $data=json_decode(file_get_contents($path),true,16,JSON_THROW_ON_ERROR);
        if (!is_array($data)) throw new RuntimeException('Ожидается объект JSON.');
        $name=match ($data['format']??null) {
            'service-cms.theme/1'=>importTheme($data)['title'],
            'service-cms.block/1'=>extensionManifest($data)['name'],
            default=>throw new RuntimeException('Неизвестный формат или версия пакета.'),
        };
        echo "OK  ".$path."  ".$name.PHP_EOL;
    } catch (Throwable $e) {
        fwrite(STDERR,$path." — ".$e->getMessage().PHP_EOL);
        $status=1;
    }
}
exit($status);
