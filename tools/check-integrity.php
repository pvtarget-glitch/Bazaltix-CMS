<?php
/** Release-file check; run from trusted release copy when the host is suspect. */
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
require dirname(__DIR__).'/core.php';
try {
 if(count($argv)>2||(isset($argv[1])&&$argv[1]!=='--notify'))throw new RuntimeException('Использование: php tools/check-integrity.php [--notify]');
 $manifest=ROOT.'/INTEGRITY.json';if(is_link($manifest)||!is_file($manifest)||filesize($manifest)>131072)throw new RuntimeException('Нет корректного манифеста релиза.');
 $m=json_decode(file_get_contents($manifest),true,32,JSON_THROW_ON_ERROR);if(($m['version']??null)!==VERSION||!is_array($m['files']??null)||count($m['files'])<10||count($m['files'])>500)throw new RuntimeException('Неверный манифест релиза.');
 $bad=[];
 foreach($m['files'] as $name=>$expected){if(!is_string($name)||!preg_match('~^[A-Za-z0-9._/-]+$~D',$name)||str_starts_with($name,'/')||in_array('..',explode('/',$name),true)||!is_string($expected)||!preg_match('/^[a-f0-9]{64}$/D',$expected))throw new RuntimeException('Неверный путь в манифесте.');$p=ROOT.'/'.$name;$real=realpath($p);if($real!==$p||!is_file($p)||is_link($p)||!hash_equals($expected,hash_file('sha256',$p)?:''))$bad[]=$name;}
 // Unexpected executable/static files in public, apart from known generated media.
 $it=new RecursiveIteratorIterator(new RecursiveDirectoryIterator(ROOT.'/public',FilesystemIterator::SKIP_DOTS),RecursiveIteratorIterator::SELF_FIRST);
 foreach($it as $entry){$name=substr($entry->getPathname(),strlen(ROOT)+1);if($entry->isLink()){$bad[]=$name;continue;}if($entry->isDir()){if(str_starts_with($name,'public/uploads/'))$bad[]=$name;continue;}if(isset($m['files'][$name]))continue;if(preg_match('~^public/uploads/[a-f0-9]{32}\.(jpg|png|webp)$~D',$name))continue;$bad[]=$name;}
 $bad=array_values(array_unique($bad));if($bad){foreach(array_slice($bad,0,100) as $name)echo "Изменён/отсутствует/неожидан: ".json_encode($name,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_INVALID_UTF8_SUBSTITUTE).PHP_EOL;echo 'Нарушений: '.count($bad).PHP_EOL;if(($argv[1]??'')==='--notify')auditEvent('integrity-failed');exit(1);}echo 'Целостность файлов релиза: OK ('.count($m['files']).')'.PHP_EOL;
}catch(Throwable $e){fwrite(STDERR,'Проверка целостности не завершена. Проверьте манифест, права и доверенный архив.'.PHP_EOL);if(($argv[1]??'')==='--notify')auditEvent('integrity-failed');exit(2);}
