<?php
declare(strict_types=1);
// SMTP transport: PHPMailer is optional, installed by the site owner outside public/.
function smtpProviders():array{return [
 ['name'=>'Яндекс Почта','host'=>'smtp.yandex.ru','port'=>465,'security'=>'smtps','help'=>'Пароль приложения для Почты; разрешите доступ почтовых клиентов.','url'=>'https://yandex.ru/support/yandex-360/customers/mail/ru/mail-clients/others'],
 ['name'=>'Mail.ru / VK Почта','host'=>'smtp.mail.ru','port'=>465,'security'=>'smtps','help'=>'Специальный пароль для внешнего приложения.','url'=>'https://help.mail.ru/mail/login/mailer/'],
 ['name'=>'Рамблер/почта','host'=>'smtp.rambler.ru','port'=>465,'security'=>'smtps','help'=>'Проверьте разрешение доступа почтовых клиентов и требования к паролю.','url'=>'https://help.rambler.ru/mail/mobile/2037/'],
 ['name'=>'Gmail / Google Workspace','host'=>'smtp.gmail.com','port'=>465,'security'=>'smtps','help'=>'Пароль приложения при включённой 2FA, если разрешён политикой аккаунта. Альтернатива: 587 STARTTLS.','url'=>'https://support.google.com/accounts/answer/185833'],
 ['name'=>'Yahoo Mail','host'=>'smtp.mail.yahoo.com','port'=>465,'security'=>'smtps','help'=>'Пароль приложения; также доступен 587 STARTTLS.','url'=>'https://help.yahoo.com/kb/imap-settings-sln4075.html'],
 ['name'=>'iCloud Mail','host'=>'smtp.mail.me.com','port'=>587,'security'=>'starttls','help'=>'Полный адрес iCloud и пароль приложения.','url'=>'https://support.apple.com/ru-ru/102525'],
 ['name'=>'Outlook.com / Hotmail','host'=>'smtp-mail.outlook.com','port'=>587,'security'=>'starttls','help'=>'Требуется OAuth2. В этой версии не поддерживается авторизация SMTP для Outlook.com.','url'=>'https://support.microsoft.com/ru-ru/outlook/pop-imap-and-smtp-settings-for-outlook-com','unsupported'=>true]
];}
function smtpHostValid(mixed $v):bool{
 return is_string($v)&&strlen($v)<=253&&preg_match('/^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$/Di',$v)===1&&!preg_match('/\.(?:localhost|local|internal|test|invalid|onion|example)$/i',$v);
}
function smtpConfig(array $x):array{
 $host=$x['smtp_host']??'';$port=$x['smtp_port']??465;$security=$x['smtp_security']??'smtps';$user=$x['smtp_user']??'';$password=$x['smtp_password']??'';$from=$x['smtp_from']??'';
 if(!smtpHostValid($host)||!in_array($port,[465,587],true)||!in_array($security,['smtps','starttls'],true)||($port===465)!==($security==='smtps'))throw new RuntimeException('SMTP: укажите доменное имя сервера и 465 TLS или 587 STARTTLS.');
 if(in_array(strtolower($host),['smtp-mail.outlook.com','smtp.office365.com','smtp.live.com'],true))throw new RuntimeException('SMTP Microsoft требует OAuth2, который пока не поддерживается.');
 if(!is_string($user)||$user===''||strlen($user)>254||preg_match('/[\x00-\x1f\x7f]/',$user)||!is_string($password)||$password===''||strlen($password)>256||preg_match('/[\x00-\x1f\x7f]/',$password))throw new RuntimeException('SMTP: укажите логин и пароль приложения.');
 if(!is_string($from)||strlen($from)>254||!filter_var($from,FILTER_VALIDATE_EMAIL)||preg_match('/[\r\n]/',$from))throw new RuntimeException('SMTP: укажите разрешённый адрес отправителя.');
 return ['host'=>strtolower($host),'port'=>$port,'security'=>$security,'user'=>$user,'password'=>$password,'from'=>$from];
}
function smtpLibraryReady(): bool
{
    if (!extension_loaded('openssl')) return false;
    $class = \PHPMailer\PHPMailer\PHPMailer::class;
    try {
        if (!class_exists($class, false)) {
            $loader = ROOT . '/vendor/smtp/autoload.php';
            if (!is_file($loader)) return false;
            require_once $loader;
        }
        return class_exists($class) && defined($class . '::VERSION')
            && version_compare($class::VERSION, '7.5.0', '>=')
            && version_compare($class::VERSION, '8.0.0', '<');
    } catch (Throwable $e) {
        return false;
    }
}
// Resolve once, reject non-global IPv4, and connect only to that checked address.
// TLS verifies the original DNS name, not the numeric address. No plaintext fallback.
function smtpPublicIp(string $host,?callable $resolve=null):?string{
 if(!smtpHostValid($host))return null;$resolve??=fn($h)=>@gethostbynamel($h);$ips=$resolve($host);
 if(!is_array($ips)||!$ips)return null;
 foreach($ips as $ip){if(!is_string($ip)||!filter_var($ip,FILTER_VALIDATE_IP,FILTER_FLAG_IPV4|FILTER_FLAG_GLOBAL_RANGE)||(int)explode('.',$ip)[0]>=224||preg_match('/^100\.(?:6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\./',$ip))return null;}
 return $ips[0];
}
function smtpSendNotice(array $route,string $message,?callable $resolve=null):bool{
 $GLOBALS['noticeDeliveryCode']='smtp-error';
 if(!smtpLibraryReady()){$GLOBALS['noticeDeliveryCode']='smtp-library-missing';return false;}
 try{
  $cfg=smtpConfig(['smtp_host'=>$route['host']??null,'smtp_port'=>$route['port']??null,'smtp_security'=>$route['security']??null,'smtp_user'=>$route['user']??null,'smtp_password'=>$route['password']??null,'smtp_from'=>$route['from']??null]);
  if(!filter_var($route['to']??'',FILTER_VALIDATE_EMAIL))return false;
  $ip=smtpPublicIp($cfg['host'],$resolve);if($ip===null){$GLOBALS['noticeDeliveryCode']='smtp-dns-or-address';return false;}
  $m=new \PHPMailer\PHPMailer\PHPMailer(true);$m->isSMTP();$m->Host=$ip;$m->Port=$cfg['port'];$m->SMTPAuth=true;$m->Username=$cfg['user'];$m->Password=$cfg['password'];$m->SMTPSecure=$cfg['security']==='smtps'?'ssl':'tls';$m->SMTPAutoTLS=false;$m->Timeout=6;$m->getSMTPInstance()->Timelimit=6;$m->SMTPDebug=0;$m->SMTPOptions=['ssl'=>['verify_peer'=>true,'verify_peer_name'=>true,'allow_self_signed'=>false,'peer_name'=>$cfg['host'],'SNI_enabled'=>true]];
  $m->CharSet='UTF-8';$m->Encoding='base64';$m->setFrom($cfg['from'],'Bazaltix CMS',false);$m->addAddress($route['to']);$m->isHTML(false);$m->Subject='Bazaltix CMS notification';$m->Body=$message;
  if($m->send()){$GLOBALS['noticeDeliveryCode']='accepted';return true;}
 }catch(Throwable $e){
  // Classify locally; never return/log raw SMTP replies, which may contain secrets.
  $msg=strtolower($e->getMessage());$GLOBALS['noticeDeliveryCode']=str_contains($msg,'authenticate')?'smtp-auth':(str_contains($msg,'certificate')||str_contains($msg,'tls')?'smtp-tls':(str_contains($msg,'connect')?'smtp-connect':'smtp-error'));
 }
 return false;
}
