<?php
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
require dirname(__DIR__).'/core.php';
try{
    $cfg=noticeConfig();
    if(($argv[1]??'')==='--test')enqueueNotice('test');
    elseif(count($argv)>1)throw new RuntimeException('Использование: php tools/send-notifications.php [--test]');
    $result=dispatchNotices();echo j($result).PHP_EOL;exit($result['failed']?1:0);
}catch(Throwable $e){fwrite(STDERR,"Уведомления: ошибка конфигурации или очереди. Проверьте docs/install/NOTIFICATIONS.md.\n");exit(1);}
