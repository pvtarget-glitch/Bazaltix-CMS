<?php
if(PHP_SAPI!=='cli'){http_response_code(404);exit;}
require dirname(__DIR__).'/core.php';
try{if(count($argv)!==2||!in_array($argv[1],['lock','unlock','status'],true))throw new RuntimeException('Использование: php tools/admin-lock.php lock|unlock|status');if($argv[1]!=='status')changeEmergencyLock($argv[1]==='lock');echo adminLocked()?"Админка заблокирована.\n":"Админка доступна. Старые сессии недействительны после блокировки/разблокировки.\n";}catch(Throwable $e){fwrite(STDERR,$e->getMessage().PHP_EOL);exit(1);}
