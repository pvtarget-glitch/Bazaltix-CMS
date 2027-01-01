<?php
/** Deployment and session safeguards. Forwarded headers are deliberately not trusted. */
function isHttps():bool{return isset($_SERVER['HTTPS'])&&in_array(strtolower((string)$_SERVER['HTTPS']),['on','1'],true);}
function localDevelopment():bool{return PHP_SAPI==='cli-server'&&in_array($_SERVER['REMOTE_ADDR']??'',['127.0.0.1','::1'],true);}
// Deployment-only connections. Page content cannot extend CSP or supply scripts.
function bzFormsCatalog():array {
    static $catalog = null;
    if ($catalog !== null) return $catalog;
    $catalog = ['origin'=>'', 'forms'=>[]];
    if (!defined('ROOT')) return $catalog;
    $file = ROOT.'/storage/bazaltix-forms.json';
    if (!is_file($file) || is_link($file)) return $catalog;
    $raw = @file_get_contents($file,false,null,0,1048577);
    if (!$raw || strlen($raw)>1048576) return $catalog;
    $data = json_decode($raw,true,8);
    $origin = $data['origin'] ?? null;
    if (($data['format']??null)!=='bazaltix.forms/1' || !is_array($data['forms']??null) ||
        !is_string($origin) || !preg_match('~^(?:https://[a-zA-Z0-9.-]+|http://(?:localhost|127[.]0[.]0[.]1))(?::[0-9]{1,5})?$~D',$origin) ||
        !filter_var($origin,FILTER_VALIDATE_URL)) return $catalog;
    foreach ($data['forms'] as $row) {
        $id = $row['id']??null;
        $title = $row['title']??null;
        if (is_string($id) && preg_match('/^[a-f0-9]{32}$/D',$id) && is_string($title) && trim($title)!=='')
            $catalog['forms'][$id] = $title;
    }
    if ($catalog['forms']) $catalog['origin']=$origin;
    return $catalog;
}
function bzPublicLinks():array{
 $site=(string)getenv('BZ_ANALYTICS_SITE');
 $url=rtrim((string)getenv('BZ_ANALYTICS_URL'),'/');
 $form=rtrim((string)getenv('BZ_FORMS_URL'),'/');
 $host='(?:https://[a-zA-Z0-9.-]+|http://(?:localhost|127[.]0[.]0[.]1))(?::[0-9]{1,5})?';
 if(!preg_match("~^$host$~D",$url)||!preg_match('~^[0-9a-f]{24}$~D',$site))$url='';
 if(!preg_match("~^($host)/f/[a-f0-9]{32}$~D",$form,$match))$form='';
 return [$url,$url!==''?$url.'/api/collect/'.$site:'',$form,$match[1]??''];
}
function securityHeaders():void{
 $stats=$frames='';
 if(!isset($_GET['admin'])&&!preg_match('~^/(?:admin|api)(?:/|$)~',parse_url($_SERVER['REQUEST_URI']??'/',PHP_URL_PATH)?:'/')){
  [$stats,,,$frames]=bzPublicLinks();
  if($stats!=='')$stats=' '.$stats;
  $frames=trim($frames.' '.bzFormsCatalog()['origin']);
  if($frames!=='')$frames=' '.$frames;
 }
 header('X-Content-Type-Options: nosniff');header('Referrer-Policy: no-referrer');header('X-Frame-Options: DENY');
 header('Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()');
 header("Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self'; connect-src 'self'$stats; frame-src 'self' about:$frames; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'");
 if(isHttps())header('Strict-Transport-Security: max-age=31536000');
}
function deploymentGuard():void{
 if(PHP_SAPI==='cli')return;
 if(realpath($_SERVER['DOCUMENT_ROOT']??'')!==realpath(ROOT.'/public')||is_link(ROOT.'/storage')||is_link(ROOT.'/public/uploads')){http_response_code(503);exit('Bazaltix CMS: настройте document root на public и проверьте каталоги.');}
 if(!isHttps()&&!localDevelopment()){http_response_code(403);exit('Bazaltix CMS: требуется HTTPS.');}
}
function sessionConfig():void{
 ini_set('session.use_strict_mode','1');ini_set('session.use_only_cookies','1');ini_set('session.use_trans_sid','0');
 session_name('SERVICECMSADMIN');session_set_cookie_params(['lifetime'=>0,'path'=>'/','secure'=>isHttps(),'httponly'=>true,'samesite'=>'Strict']);
}
require_once __DIR__."/users.php";
function ownerFingerprint(array $d):string{return hash('sha256',(string)($d['auth']??'').(string)($d['authEpoch']??''));}
function validAdminSession(array $d):bool{
 return !empty($d['auth'])&&validSessionFingerprint(authFingerprint($d));
}
function validSessionFingerprint(string $fingerprint):bool{
 return $fingerprint!==''&&($_SESSION['ok']??false)===true&&is_string($_SESSION['authFingerprint']??null)&&hash_equals($fingerprint,$_SESSION['authFingerprint'])&&is_int($_SESSION['started']??null)&&registrySessionValid($fingerprint);
}
function safeImageDimensions(array $size):bool{return ($size[0]??0)>0&&($size[1]??0)>0&&$size[0]<=8192&&$size[1]<=8192&&$size[0]*$size[1]<=16_000_000;}
/** Internal links are checked against published routes only; no outbound requests. */
function contentDiagnostics(array $d):array{
 $routes=array_fill_keys(array_values(oldRoutes($d)),true);$routes['/legal']=true;$issues=[];$add=function($title,$path,$detail)use(&$issues){if(count($issues)<150)$issues[]=['title'=>$title,'path'=>$path,'detail'=>$detail];};
 foreach(publicPages($d) as $p){$path=pagePath($p,$d);$visible=0;foreach($p['blocks'] as $b){$b=resolveSharedBlock($b,$d);if(!$b||!$b['visible'])continue;$visible++;$rows=array_merge([$b],$b['items']);foreach($rows as $r){$link=$r['link']??'';if($link&&!isset($routes[$link])&&!redirectTarget($d,$link))$add($p['title'],$path,'Ссылка не ведёт на опубликованную страницу: '.$link);$img=$r['image']??'';if($img&&(!imagePath($img)||!is_file(ROOT.'/public'.$img)))$add($p['title'],$path,'Изображение отсутствует: '.$img);}}if(!$visible)$add($p['title'],$path,'Нет видимых блоков.');}
 foreach($d['catalog'] as $r){$link=$r['link']??'';if(empty($r['pageId'])&&$link&&!isset($routes[$link])&&!redirectTarget($d,$link))$add($r['title'],'','Ссылка справочника не опубликована: '.$link);$img=$r['image']??'';if($img&&(!imagePath($img)||!is_file(ROOT.'/public'.$img)))$add($r['title'],'','Изображение справочника отсутствует: '.$img);}
 return $issues;
}

/** Conservative preflight for GD's native buffers. Not an exact measurement of RSS. */
function imageMemoryEstimate(array $size,int $fileBytes):int {
    $ratio=min(1,2400/max($size[0],$size[1]));
    $dest=max(1,(int)round($size[0]*$ratio))*max(1,(int)round($size[1]*$ratio));
    return (int)(8*$size[0]*$size[1]+12*$dest+2*$fileBytes+16*1024*1024);
}
function assertImageMemory(array $size,int $fileBytes):void {
    $raw=ini_get('memory_limit');
    $limit=$raw===false?-1:ini_parse_quantity($raw);
    if($limit>=0&&imageMemoryEstimate($size,$fileBytes)>max(0,$limit-memory_get_usage(true))) {
        throw new RuntimeException('Недостаточно памяти PHP для обработки изображения. Уменьшите разрешение или обратитесь к администратору хостинга.');
    }
}
