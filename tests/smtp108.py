"""SMTP configuration, strict TLS options, sanitized diagnostics and old-channel routing; no real delivery."""
import os, pathlib, shutil, tempfile, subprocess
src=pathlib.Path(__file__).resolve().parents[1]
code=r'''namespace PHPMailer\PHPMailer {
 #[\AllowDynamicProperties] class PHPMailer {
  const VERSION = '7.5.0';
  static $last;public function __construct($exceptions=true){self::$last=$this;}
  public function isSMTP(){} public function getSMTPInstance(){return $this->smtp??=new \stdClass;}
  public function setFrom($f,$n,$auto){$this->from=$f;}public function addAddress($a){$this->to=$a;}public function isHTML($b){}
  public function send(){if($this->Password==='synthetic-fail')throw new \RuntimeException('Could not authenticate synthetic-secret');return true;}
 }
}
namespace {
 require 'core.php';
 function check($x,$m){if(!$x)throw new \RuntimeException($m);}
 function reject($fn){try{$fn();}catch(\RuntimeException $e){return;}throw new \RuntimeException('Expected rejection');}
 $base=['emailEnabled'=>true,'telegramEnabled'=>false,'email'=>'recipient@example.test','events'=>['login','test'],'emailTransport'=>'smtp','smtpHost'=>'smtp.yandex.ru','smtpPort'=>465,'smtpSecurity'=>'smtps','smtpUser'=>'sender@example.test','smtpPassword'=>'synthetic-secret','smtpFrom'=>'sender@example.test'];
 $old=noticeSettingsClean($base,[]);$route=noticeConfig($old)['channels']['email'];check($route['password']==='synthetic-secret','SMTP route');
 $legacy=noticeConfig(['email_enabled'=>true,'email'=>'recipient@example.test']);check(is_string($legacy['channels']['email']),'Legacy mail');
 foreach(['127.0.0.1','localhost','smtp.internal','smtp.yandex.ru;evil.com','ssl://smtp.yandex.ru'] as $h)reject(fn()=>noticeSettingsClean(array_replace($base,['smtpHost'=>$h]),[]));
 reject(fn()=>noticeSettingsClean(array_replace($base,['smtpPort'=>25]),[]));reject(fn()=>noticeSettingsClean(array_replace($base,['smtpPort'=>465,'smtpSecurity'=>'starttls']),[]));
 reject(fn()=>noticeSettingsClean(array_replace($base,['smtpHost'=>'smtp-mail.outlook.com']),[]));
 reject(fn()=>noticeSettingsClean(array_replace($base,['smtpFrom'=>"x@example.test\r\nBcc: other@example.test"]),[]));
 reject(fn()=>noticeSettingsClean(array_replace($base,['smtpHost'=>'smtp.gmail.com','smtpPassword'=>'','emailEnabled'=>false]),$old));
 reject(fn()=>noticeSettingsClean(array_replace($base,['smtpUser'=>'other@example.test','smtpPassword'=>'']),$old));
 $new=noticeSettingsClean(array_replace($base,['smtpPassword'=>'','smtpUser'=>'','smtpFrom'=>'']),$old);check($new['smtp_password']===$old['smtp_password'],'Blank password retention');
 foreach(['127.0.0.1','10.1.2.3','169.254.169.254','192.168.1.2','100.64.1.2','0.0.0.0','224.0.0.1','::1'] as $ip)check(smtpPublicIp('smtp.yandex.ru',fn()=>[$ip])===null,'Non-global address '.$ip);
 check(smtpPublicIp('smtp.yandex.ru',fn()=>['8.8.8.8','127.0.0.1'])===null,'Mixed DNS rejected');
 check(smtpSendNotice($route,'Fixed event',fn()=>['8.8.8.8']),'Mock send');$m=\PHPMailer\PHPMailer\PHPMailer::$last;
 check($m->Host==='8.8.8.8'&&$m->SMTPOptions['ssl']['peer_name']==='smtp.yandex.ru'&&$m->SMTPOptions['ssl']['verify_peer']&&$m->SMTPOptions['ssl']['verify_peer_name']&&!$m->SMTPOptions['ssl']['allow_self_signed']&&$m->SMTPSecure==='ssl'&&!$m->SMTPAutoTLS&&$m->SMTPDebug===0&&$m->SMTPAuth,'TLS and auth options');
 $route2=array_replace($route,['port'=>587,'security'=>'starttls']);check(smtpSendNotice($route2,'Fixed event',fn()=>['8.8.8.8'])&&\PHPMailer\PHPMailer\PHPMailer::$last->SMTPSecure==='tls','STARTTLS options');
 check(!smtpSendNotice(array_replace($route,['password'=>'synthetic-fail']),'Fixed event',fn()=>['8.8.8.8'])&&$GLOBALS['noticeDeliveryCode']==='smtp-auth','Safe auth error');
 atomic(ROOT.'/storage/notifications.json',j($old));$settings=noticeSettings();check($settings['smtpPasswordSet']&&$settings['smtpUserSet']&&$settings['smtpFromSet'],'Masked fields');
 foreach(['synthetic-secret','sender@example.test','recipient@example.test'] as $secret)check(!str_contains(j($settings),$secret),'Secret in settings');
 pinnedNotice('notifications-change-requested',noticeConfig($old)['channels']);
 $changed=noticeSettingsClean(array_replace($base,['smtpHost'=>'smtp.gmail.com','smtpPassword'=>'new-synthetic','email'=>'new@example.test']),$old);atomic(ROOT.'/storage/notifications.json',j($changed));
 enqueueNotice('test');$calls=[];$r=dispatchNotices(function($c,$cfg,$row)use(&$calls){$calls[]=$cfg;return $row['event']==='notifications-change-requested';});
 check($r['sent']===1&&$r['failed']===1&&$calls[0]['host']==='smtp.yandex.ru'&&$calls[0]['password']==='synthetic-secret'&&$calls[1]['host']==='smtp.gmail.com','Pinned old transport and retries');
 $status=noticeStatus();check($status['pending']===1&&count($status['delivery'])===2,'Delivery log');foreach(['synthetic-secret','new-synthetic','sender@example.test','recipient@example.test','new@example.test'] as $secret)check(!str_contains(j($status),$secret),'Secret in log');
 check(!sendNotice('email','recipient@example.test',['id'=>'fixture','event'=>'test','at'=>time()])&&$GLOBALS['noticeDeliveryCode']==='mail-unavailable','Missing sendmail');
 // New manual test uses the current transport before an old undeliverable warning.
 pinnedNotice('notifications-change-requested',$legacy['channels']);pinnedNotice('test',noticeConfig($changed)['channels']);
 $first=[];dispatchNotices(function($c,$cfg,$row)use(&$first){$first[]=[$row['event'],$cfg];return true;},true);
 check(count($first)===1&&$first[0][0]==='test'&&$first[0][1]['host']==='smtp.gmail.com','Manual test priority');
 // Real failure without external calls: only a pinned mail route to missing sendmail.
 noticeQueue(function(&$q){$q['rows']=[];});pinnedNotice('test',$legacy['channels']);$failed=dispatchNotices();check($failed['failed']===1,'Real missing sendmail failure');
 $next=dispatchNotices();check($next['failed']===0&&$next['sent']===0&&noticeStatus()['pending']===1,'Retry cooldown preserves failed row');
 echo "SMTP configuration, TLS-only options, blocked private addresses, secret masking, pinned old routes and safe diagnostics: OK (simulated transport)\n";
}
'''
with tempfile.TemporaryDirectory() as tmp:
 root=pathlib.Path(tmp)/'cms';shutil.copytree(src,root,ignore=shutil.ignore_patterns('storage','vendor','__pycache__'));(root/'storage').mkdir(mode=0o700);shutil.copy2(src/'storage/.htaccess',root/'storage/.htaccess')
 subprocess.run(['php','setup.php'],cwd=root,input='test-only-password-123\n',text=True,check=True)
 subprocess.run(['php','-d','sendmail_path=/nonexistent/service-cms-test-sendmail','-r',code],cwd=root,check=True)
 # Reject outdated and unsupported preloaded libraries, even when Composer is unavailable.
 for version in ('7.3.0', '7.4.0', '8.0.0'):
  probe=r'''namespace PHPMailer\PHPMailer { class PHPMailer { const VERSION = 'TEST_VERSION'; } }
namespace { require 'core.php'; if (smtpLibraryReady()) exit(1); }'''
  subprocess.run(['php','-r',probe.replace('TEST_VERSION',version)],cwd=root,check=True)
 # If installed, independently check real PHPMailer can build a UTF-8 message without network access.
 if (src/'vendor/smtp/autoload.php').is_file():
  subprocess.run(['php','-r',r'''require 'core.php';if(!smtpLibraryReady())throw new RuntimeException('PHPMailer unavailable');$m=new PHPMailer\PHPMailer\PHPMailer(true);$m->isSMTP();$m->CharSet='UTF-8';$m->setFrom('sender@example.test');$m->addAddress('recipient@example.test');$m->Subject='Bazaltix CMS notification';$m->Body='Тест';if(!$m->preSend())throw new RuntimeException('preSend failed');echo 'Installed PHPMailer: offline MIME construction OK'.PHP_EOL;'''],cwd=src,check=True)
 else: print('PHPMailer package not installed; real library MIME check not run.')
