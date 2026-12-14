<?php
declare(strict_types=1);
if(PHP_SAPI!=='cli')exit(1);
require __DIR__.'/core.php';
function readRecoveryPassword(string $prompt):string{
 echo $prompt;$tty=function_exists('stream_isatty')&&stream_isatty(STDIN);$hidden=false;
 if($tty&&function_exists('exec')){exec('stty -echo 2>/dev/null',$out,$status);$hidden=$status===0;}
 try{$line=fgets(STDIN);if($line===false)throw new RuntimeException('Ввод прерван.');return rtrim($line,"\r\n");}
 finally{if($hidden){exec('stty echo 2>/dev/null');echo "\n";}}
}
try{
 if(!readActiveSite()['auth'])throw new RuntimeException('Сначала установите CMS.');
 $pass=readRecoveryPassword('Новый пароль (12–72 байта): ');validateAdminPassword($pass);
 // Interactive recovery requires confirmation; automation may pass two identical lines too.
 $confirm=readRecoveryPassword('Повторите пароль: ');if(!hash_equals($pass,$confirm))throw new RuntimeException('Пароли не совпадают.');
 $reset=in_array('--reset-2fa',$argv,true);if($reset&&readRecoveryPassword('Для отключения 2FA введите RESET: ')!=='RESET')throw new RuntimeException('Операция отменена.');
 mutate(function($d)use($pass,$reset){if(!$d['auth'])throw new RuntimeException('Сначала установите CMS.');$d['auth']=password_hash($pass,PASSWORD_DEFAULT);if($reset){$d['twoFactor']=null;$d['authEpoch']=bin2hex(random_bytes(16));}return $d;},[]);
 auditEvent($reset?'factor-recovery':'password-recovery');echo "Пароль обновлён. Все прежние сессии владельца недействительны.\n";
}catch(Throwable $e){fwrite(STDERR,$e->getMessage()."\n");exit(1);}
