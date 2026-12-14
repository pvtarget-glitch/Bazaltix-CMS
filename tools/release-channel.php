<?php
declare(strict_types=1);
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
require dirname(__DIR__).'/api/deploy.php';
try{
    if($argc!==3||!is_file($argv[1])||!preg_match('/^\d+\.\d+\.\d+$/D',$argv[2]))throw new RuntimeException('php tools/release-channel.php release.zip 2.12.0');
    $zip=new ZipArchive();
    deployCheck($zip->open($argv[1],ZipArchive::RDONLY)===true,'Не удалось открыть ZIP.');
    $dir=explode('/',$zip->getNameIndex(0))[0].'/';
    $m=deployManifest((string)$zip->getFromName($dir.'INTEGRITY.json',131073));
    deployCheck($dir==='service-cms-v'.$m['version'].'/','Проверьте имя каталога.');
    $notes=(string)$zip->getFromName($dir.'CHANGELOG.md',8192);
    $notes=preg_split('/\n## /',$notes,2)[0];
    echo json_encode(['product'=>'service-cms','version'=>$m['version'],'from'=>$argv[2],
        'sha256'=>hash_file('sha256',$argv[1]),'php'=>'8.2.0','layout'=>1,'blockApi'=>1,'themeApi'=>1,
        'changes'=>trim($notes)],JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR).PHP_EOL;
}catch(Throwable $e){fwrite(STDERR,$e->getMessage().PHP_EOL);exit(1);}
