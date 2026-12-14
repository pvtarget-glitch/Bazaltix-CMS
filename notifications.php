<?php
declare(strict_types=1);
// Optional outbox. Network I/O only in CLI or explicitly confirmed manual dispatch.
require_once __DIR__.'/smtp.php';
const NOTICE_EVENTS = ['login','login-failed','factor-login-failed','password-change','password-recovery','factor-enable','factor-disable','factor-recovery','price-change','restore','request-new','test','session-revoke','session-revoke-all','security-policy','stepup-failed','settings','page-delete','page-unpublish','page-purge','requests-purge','notifications-change','notifications-change-requested','emergency-lock','emergency-unlock','integrity-failed','trusted-start','trusted-stop'];
function noticeRaw(): array {
    $path=ROOT.'/storage/notifications.json';
    if(is_link($path))throw new RuntimeException('Конфигурация уведомлений недоступна.');
    if(!is_file($path))return ['email_enabled'=>false,'email'=>'','telegram_enabled'=>false,'telegram_token'=>'','telegram_chat_id'=>'','events'=>NOTICE_EVENTS];
    if(is_link($path)||(fileperms($path)&0077)!==0||filesize($path)>8192)throw new RuntimeException('Конфигурация уведомлений должна быть закрытым файлом (0600).');
    $x=json_decode(file_get_contents($path),true,32,JSON_THROW_ON_ERROR);
    if(!is_array($x))throw new RuntimeException('Некорректная конфигурация уведомлений.');
    return $x;
}
function noticeConfig(?array $x=null): array {
    $x??=noticeRaw();
    $channels=[];
    if(($x['email_enabled']??false)===true){
        $address=$x['email']??'';
        if(!is_string($address)||strlen($address)>254||!filter_var($address,FILTER_VALIDATE_EMAIL)||preg_match('/[\r\n]/',$address))throw new RuntimeException('Некорректный адрес уведомлений.');
        
        $mode=$x['email_transport']??'mail';
        if(!in_array($mode,['mail','smtp'],true))throw new RuntimeException('Некорректный транспорт Email.');
        $channels['email']=$mode==='smtp'?smtpConfig($x)+['to'=>$address]:$address;
    }
    if(($x['telegram_enabled']??false)===true){
        $token=$x['telegram_token']??'';$chat=$x['telegram_chat_id']??'';
        if(!is_string($token)||!preg_match('/^[0-9]{5,16}:[A-Za-z0-9_-]{20,100}$/D',$token)||!is_string($chat)||!preg_match('/^-?[0-9]{1,20}$/D',$chat))throw new RuntimeException('Некорректные параметры Telegram.');
        $channels['telegram']=['token'=>$token,'chat'=>$chat];
    }
    $events=$x['events']??NOTICE_EVENTS;
    if(!is_array($events)||!array_is_list($events)||count(array_filter($events,fn($e)=>is_string($e)&&in_array($e,NOTICE_EVENTS,true)))!==count($events))throw new RuntimeException('Некорректный список событий.');
    return ['channels'=>$channels,'events'=>$events];
}
function noticeQueue(callable $fn,bool $write=true): mixed {
    umask(0077);$lock=fopen(ROOT.'/storage/notifications.lock','c+');
    if(!$lock||!flock($lock,LOCK_EX)){if($lock)fclose($lock);throw new RuntimeException('Очередь уведомлений недоступна.');}
    try{
        $file=ROOT.'/storage/notification-queue.json';
        if(is_link($file)|| (is_file($file)&&(filesize($file)>1048576||(fileperms($file)&0077)!==0)))throw new RuntimeException('Некорректная очередь.');
        $q=is_file($file)?json_decode(file_get_contents($file),true,32,JSON_THROW_ON_ERROR):['rows'=>[],'dropped'=>0,'lastFailure'=>0];
        if(!is_array($q)||!is_array($q['rows']??null))throw new RuntimeException('Некорректная очередь.');
        $before=count($q['rows']);$q['rows']=array_values(array_filter($q['rows'],fn($r)=>$r['at']>time()-7*86400));$q['dropped']+= $before-count($q['rows']);
        $result=$fn($q);if($write)atomic($file,j($q));return $result;
    }finally{flock($lock,LOCK_UN);fclose($lock);}
}
function enqueueNotice(string $event): void {
    if(!in_array($event,NOTICE_EVENTS,true))return;
    try{
        $cfg=noticeConfig();if(!$cfg['channels']||!in_array($event,$cfg['events'],true))return;
        noticeQueue(function(&$q)use($event,$cfg){
            // Coalesce failed-login bursts. A successful login is never suppressed.
            if(in_array($event,['login-failed','factor-login-failed','stepup-failed'],true)){
                if(time()-$q['lastFailure']<300)return;
                $q['lastFailure']=time();
            }
            if(count($q['rows'])>=200){$i=null;foreach($q['rows'] as $k=>$r)if(!isset($r['routes'])){$i=$k;break;}if($i===null){$q['dropped']++;return;}array_splice($q['rows'],$i,1);$q['dropped']++;}
            $q['rows'][]=['id'=>id(),'at'=>time(),'event'=>$event,'pending'=>array_keys($cfg['channels'])];
        });
    }catch(Throwable $e){error_log('Bazaltix CMS: notification enqueue failed');}
}
function noticeStatus(): array {
    try{$cfg=noticeConfig();$counts=is_file(ROOT.'/storage/notification-queue.json')?noticeQueue(fn(&$q)=>['retrying'=>count(array_filter($q['rows'],fn($r)=>!empty($r['failures']))),'pending'=>count($q['rows']),'dropped'=>$q['dropped'],'delivery'=>array_slice($q['delivery']??[],-20)],false):['pending'=>0,'dropped'=>0,'delivery'=>[]];return ['channels'=>array_keys($cfg['channels']),'events'=>$cfg['events'],'error'=>false,'smtpReady'=>smtpLibraryReady()]+$counts;}
    catch(Throwable $e){return ['channels'=>[],'events'=>[],'pending'=>0,'dropped'=>0,'error'=>true];}
}
function noticeText(array $row): string {
    // Fixed labels only: never include client data, URLs, credentials or arbitrary fields.
    $labels=['trusted-start'=>'Включено доверенное редактирование','trusted-stop'=>'Завершено доверенное редактирование','login'=>'Успешный вход администратора','login-failed'=>'Неудачная попытка входа','factor-login-failed'=>'Неверный второй фактор','password-change'=>'Изменён пароль администратора','password-recovery'=>'Сброшен пароль администратора','factor-enable'=>'Включена 2FA','factor-disable'=>'Отключена 2FA','factor-recovery'=>'Сброшена 2FA','price-change'=>'Изменены цены или блоки прайса','restore'=>'Восстановлено содержимое сайта','request-new'=>'Новая заявка. Откройте закрытый раздел «Заявки».','test'=>'Тестовое уведомление','session-revoke'=>'Завершена административная сессия','session-revoke-all'=>'Завершены все административные сессии','security-policy'=>'Сохранены настройки безопасности','stepup-failed'=>'Неудачное подтверждение важной операции','settings'=>'Сохранены настройки сайта','page-delete'=>'Страница удалена в корзину','page-unpublish'=>'Страница снята с публикации','page-purge'=>'Страница удалена окончательно','requests-purge'=>'Очищены заявки','notifications-change'=>'Настройки оповещений изменены','emergency-lock'=>'Административный доступ заблокирован','emergency-unlock'=>'Административный доступ разблокирован владельцем сервера','integrity-failed'=>'Контроль целостности обнаружил изменения файлов','notifications-change-requested'=>'Запрошено изменение настроек оповещений. Проверьте прежние и новые каналы.'];
    return "Bazaltix CMS: ".($labels[$row['event']]??'Event')."\nUTC: ".gmdate('c',$row['at'])."\nEvent ID: ".$row['id'];
}
function sendNotice(string $channel,mixed $config,array $row): bool {
    $message=noticeText($row);
    if($channel==='email'){
        if(is_array($config))return smtpSendNotice($config,$message);
        $path=trim((string)ini_get('sendmail_path'));$exe=explode(' ',$path,2)[0];
        if(!function_exists('mail')||(DIRECTORY_SEPARATOR==='/'&&str_starts_with($exe,'/')&&!is_executable($exe))){$GLOBALS['noticeDeliveryCode']='mail-unavailable';return false;}
        $ok=@mail($config,'Bazaltix CMS notification',$message,['MIME-Version'=>'1.0','Content-Type'=>'text/plain; charset=UTF-8','Content-Transfer-Encoding'=>'8bit']);$GLOBALS['noticeDeliveryCode']=$ok?'accepted':'mail-error';return $ok;
    }
    if($channel!=='telegram')return false;
    $url='https://api.telegram.org/bot'.$config['token'].'/sendMessage';
    $body=http_build_query(['chat_id'=>$config['chat'],'text'=>$message]);
    $ctx=stream_context_create(['http'=>['method'=>'POST','header'=>"Content-Type: application/x-www-form-urlencoded\r\nConnection: close\r\n",'content'=>$body,'timeout'=>5,'follow_location'=>0,'max_redirects'=>0,'ignore_errors'=>true],'ssl'=>['verify_peer'=>true,'verify_peer_name'=>true]]);
    $raw=@file_get_contents($url,false,$ctx,0,65536);if($raw===false)return false;
    $reply=json_decode($raw,true);return is_array($reply)&&($reply['ok']??false)===true;
}
// CLI or authenticated, confirmed manual dispatch; a separate lock prevents concurrency.
function dispatchNotices(?callable $sender=null,bool $manual=false): array {
    if(PHP_SAPI!=='cli'&&(!$manual||($GLOBALS['confirmedStepAction']??null)!=='notifications-dispatch'))throw new RuntimeException('Требуется подтверждение.');
    umask(0077);$lock=fopen(ROOT.'/storage/notifications-worker.lock','c+');
    if(!$lock||!flock($lock,LOCK_EX|LOCK_NB)){if($lock)fclose($lock);return ['sent'=>0,'failed'=>0,'busy'=>true];}
    $sender??='sendNotice';$sent=0;$failed=0;
    try{
         $cfg=noticeConfig();
        $rows=noticeQueue(function(&$q)use($cfg,$manual){foreach($q['rows'] as &$r){$routes=$r['routes']??$cfg['channels'];$r['pending']=array_values(array_intersect($r['pending'],array_keys($routes)));}unset($r);$q['rows']=array_values(array_filter($q['rows'],fn($r)=>$r['pending']));return $q['rows'];});
        $jobs=[];
        $now=time();
        foreach ($rows as $row) {
            foreach ($row['pending'] as $channel) {
                $due=$row['retryAt'][$channel]??$row['at'];
                if ($due>$now) continue;
                $test=$manual && $row['event']==='test' && ($row['routes']??null)===$cfg['channels'];
                $rank=$test ? 0 : (isset($row['failures'][$channel]) ? 4 :
                    (isset($row['routes']) ? 1 : ($row['event']==='request-new' ? 2 : 3)));
                // After a long wait an eligible retry competes with fresh jobs.
                if ($rank===4 && $due<=$now-600) $rank=1;
                $jobs[]=[[$rank,$test ? -$row['at'] : $due],$row,$channel];
            }
        }
        usort($jobs,fn($a,$b)=>$a[0]<=>$b[0]);
        $attempts=[];
        foreach ($jobs as [,$row,$channel]) {
            if (($attempts[$channel]??0)>=($manual?1:10)) continue;
            $attempts[$channel]=($attempts[$channel]??0)+1;
            $routes=$row['routes']??$cfg['channels'];if(!isset($routes[$channel]))continue;
            $GLOBALS['noticeDeliveryCode']='transport-error';
            try{$ok=$sender($channel,$routes[$channel],$row);}catch(Throwable $e){$ok=false;}
            $code=$ok?'accepted':($GLOBALS['noticeDeliveryCode']??'transport-error');
            if(!in_array($code,['accepted','transport-error','mail-unavailable','mail-error','smtp-library-missing','smtp-dns-or-address','smtp-auth','smtp-tls','smtp-connect','smtp-error'],true))$code='transport-error';
            unset($GLOBALS['noticeDeliveryCode']);
            if(!$ok)$failed++;else $sent++;
            noticeQueue(function(&$q)use($row,$channel,$ok,$code){
                $q['delivery'][]=['at'=>time(),'channel'=>$channel,'event'=>$row['event'],'code'=>$code];
                $q['delivery']=array_slice($q['delivery'],-40);
                foreach ($q['rows'] as &$r) {
                    if ($r['id']!==$row['id']) continue;
                    if (!$ok) {
                        $n=($r['failures'][$channel]??0)+1;
                        $r['failures'][$channel]=$n;
                        $r['retryAt'][$channel]=time()+min(3600,60*(2**min(6,$n-1)));
                        break;
                    }
                    foreach (['retryAt','failures'] as $key) {
                        unset($r[$key][$channel]);
                        if (empty($r[$key])) unset($r[$key]);
                    }
                    $r['pending']=array_values(array_diff($r['pending'],[$channel]));
                    if (isset($r['routes'])) unset($r['routes'][$channel]);
                    break;
                }
                unset($r);
                $q['rows']=array_values(array_filter($q['rows'],fn($r)=>$r['pending']));
            });
        }
        return ['sent'=>$sent,'failed'=>$failed,'busy'=>false];
    }finally{flock($lock,LOCK_UN);fclose($lock);}
}

// GUI never returns the saved token or destination identifiers. Blank fields preserve them.
function noticeRevision(array $x,array $d):string{return hash_hmac('sha256',j($x),authFingerprint($d));}
function noticeSettings():array{
 $x=noticeRaw();noticeConfig($x);return ['emailEnabled'=>($x['email_enabled']??false)===true,'telegramEnabled'=>($x['telegram_enabled']??false)===true,'emailSet'=>!empty($x['email']),'emailTransport'=>$x['email_transport']??'mail','smtpHost'=>$x['smtp_host']??'','smtpPort'=>$x['smtp_port']??465,'smtpSecurity'=>$x['smtp_security']??'smtps','smtpUserSet'=>!empty($x['smtp_user']),'smtpPasswordSet'=>!empty($x['smtp_password']),'smtpFromSet'=>!empty($x['smtp_from']),'smtpReady'=>smtpLibraryReady(),'smtpProviders'=>smtpProviders(),'tokenSet'=>!empty($x['telegram_token']),'chatSet'=>!empty($x['telegram_chat_id']),'events'=>$x['events']??NOTICE_EVENTS,'available'=>NOTICE_EVENTS,'revision'=>noticeRevision($x,readActiveSite())];
}
function noticeSettingsClean(array $a,array $old):array{
 foreach(['emailEnabled','telegramEnabled'] as $k)if(!is_bool($a[$k]??null))throw new RuntimeException('Проверьте переключатели каналов.');
 $x=['email_enabled'=>$a['emailEnabled'],'telegram_enabled'=>$a['telegramEnabled']];
 foreach(['email'=>'email','token'=>'telegram_token','chat'=>'telegram_chat_id'] as $in=>$out){$v=$a[$in]??'';if(!is_string($v)||strlen($v)>254)throw new RuntimeException('Некорректные параметры оповещений.');$x[$out]=$v!==''?$v:($old[$out]??'');}
 if($x['email']!==''&&(!is_string($x['email'])||!filter_var($x['email'],FILTER_VALIDATE_EMAIL)||preg_match('/[\r\n]/',$x['email'])))throw new RuntimeException('Некорректный адрес.');
 if($x['telegram_token']!==''&&(!is_string($x['telegram_token'])||!preg_match('/^[0-9]{5,16}:[A-Za-z0-9_-]{20,100}$/D',$x['telegram_token'])))throw new RuntimeException('Некорректный токен.');
 if($x['telegram_chat_id']!==''&&(!is_string($x['telegram_chat_id'])||!preg_match('/^-?[0-9]{1,20}$/D',$x['telegram_chat_id'])))throw new RuntimeException('Некорректный Chat ID.');
 $x['email_transport']=$a['emailTransport']??($old['email_transport']??'mail');if(!in_array($x['email_transport'],['mail','smtp'],true))throw new RuntimeException('Некорректный транспорт Email.');
 foreach(['smtpHost'=>'smtp_host','smtpUser'=>'smtp_user','smtpPassword'=>'smtp_password','smtpFrom'=>'smtp_from'] as $in=>$out){$v=$a[$in]??'';if(!is_string($v)||strlen($v)>256||preg_match('/[\x00-\x1f\x7f]/',$v))throw new RuntimeException('Некорректные параметры SMTP.');$x[$out]=$v!==''?$v:($old[$out]??'');}
 $x['smtp_host']=strtolower($x['smtp_host']);$x['smtp_port']=$a['smtpPort']??($old['smtp_port']??465);$x['smtp_security']=$a['smtpSecurity']??($old['smtp_security']??'smtps');
 if(!in_array($x['smtp_port'],[465,587],true)||!in_array($x['smtp_security'],['smtps','starttls'],true)||($x['smtp_port']===465)!==($x['smtp_security']==='smtps'))throw new RuntimeException('SMTP: используйте 465 TLS или 587 STARTTLS.');
 if($x['smtp_host']!==''&&!smtpHostValid($x['smtp_host']))throw new RuntimeException('SMTP: некорректное доменное имя.');
 if(!empty($old['smtp_password'])&&(($old['smtp_host']??'')!==$x['smtp_host']||($old['smtp_user']??'')!==$x['smtp_user'])&&($a['smtpPassword']??'')==='')throw new RuntimeException('При смене SMTP-сервера или логина введите новый пароль приложения.');
 if($x['email_transport']==='smtp'&&$x['email_enabled'])smtpConfig($x);
 $x['events']=$a['events']??null;if(!is_array($x['events']))throw new RuntimeException('Выберите события.');noticeConfig($x);$x['events']=array_values(array_unique($x['events']));return $x;
}
function pinnedNotice(string $event,array $routes):void{
 if(!$routes)return;
 noticeQueue(function(&$q)use($event,$routes){if(count($q['rows'])>=200){$i=null;foreach($q['rows'] as $k=>$r)if(!isset($r['routes'])){$i=$k;break;}if($i===null)throw new RuntimeException('Очередь старых каналов заполнена. Сначала обработайте её.');array_splice($q['rows'],$i,1);$q['dropped']++;}
 $q['rows'][]=['id'=>id(),'at'=>time(),'event'=>$event,'pending'=>array_keys($routes),'routes'=>$routes];});
}
function manageNotices(string $action,array $a):array{
 $lock=storageLock();$worker=null;
 try{$d=readActiveSite();if(!validAdminSession($d))throw new RuntimeException('Сессия устарела.');assertStepAtWrite($action);
 if($action==='notifications-dispatch'){/* network delivery after releasing content lock */}
 else{umask(0077);$worker=fopen(ROOT.'/storage/notifications-worker.lock','c+');if(!$worker||!flock($worker,LOCK_EX|LOCK_NB))throw new RuntimeException('Обработчик занят. Повторите позже.');
 $old=noticeRaw();$routes=noticeConfig($old)['channels'];
 if($action==='notifications-test'){if(!$routes)throw new RuntimeException('Включите хотя бы один канал.');pinnedNotice('test',$routes);}
 elseif($action==='notifications-save'){
 if(!is_string($a['revision']??null)||!hash_equals(noticeRevision($old,$d),$a['revision']))throw new RuntimeException('Настройки изменились. Обновите раздел.');
 $new=noticeSettingsClean($a,$old);
 if($new==$old)return ['ok'=>true,'changed'=>false];
 // This event is queued BEFORE changing config, even when old event filters omit it.
 pinnedNotice('notifications-change-requested',$routes);atomic(ROOT.'/storage/notifications.json',j($new));
 }else throw new RuntimeException('Неизвестная операция.');}
 }finally{if(is_resource($worker)){flock($worker,LOCK_UN);fclose($worker);}storageUnlock($lock);}
 if($action==='notifications-dispatch')return dispatchNotices(null,true);
 if($action==='notifications-save')auditEvent('notifications-change');
 return ['ok'=>true,'changed'=>true];
}
