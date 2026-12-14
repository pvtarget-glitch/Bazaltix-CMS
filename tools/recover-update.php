<?php
declare(strict_types=1);
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
define('ROOT',dirname(__DIR__));
require ROOT.'/api/deploy.php';
try {
    $gate=fopen(ROOT.'/public/index.php','rb');
    deployCheck($gate&&flock($gate,LOCK_EX|LOCK_NB),'Дождитесь окончания запросов.');
    if(!is_file(ROOT.'/storage/update.pending')){echo "Нет незавершённых обновлений.\n";exit;}
    recoverPending();
    echo "Предыдущие файлы восстановлены. Перезапустите PHP, если включён OPcache.\n";
} catch(Throwable $e){fwrite(STDERR,$e->getMessage().PHP_EOL); exit(1);}
