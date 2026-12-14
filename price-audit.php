<?php
declare(strict_types=1);
// Bounded private operational record; no request payloads, client data or credentials.
function priceAuditSnapshot(array $d):array{
 $out=[];$globals=[];foreach($d['globalBlocks']??[] as $r)$globals[$r['id']]=$r;
 foreach($d['prices']??[] as $r)$out['price/'.$r['id']]=['hash'=>hash('sha256',j($r)),'summary'=>s($r['title']??'',150).' — '.s($r['price']??'',200)];
 $add=function($key,$b,$ref='')use(&$out){if(!is_array($b)||($b['type']??'')!=='price')return;$data=[$b['items']??[],$b['priceIds']??[],$b['visible']??true,$ref];$text=[];foreach(array_slice($b['items']??[],0,3) as $item)$text[]=s($item['title']??'',80).' — '.s($item['text']??'',120);$n=count($b['items']??[]);$links=count($b['priceIds']??[]);$out[$key]=['hash'=>hash('sha256',j($data)),'summary'=>s(implode('; ',$text),400).' (строк '.$n.', ссылок '.$links.', '.(!empty($b['visible'])?'видим':'скрыт').')'];};
 foreach($d['pages']??[] as $r)foreach(['draft','published'] as $kind)foreach($r[$kind]['blocks']??[] as $b){$ref=$b['globalId']??'';if($ref!==''){$g=$globals[$ref]??null;$resolved=$g['published']??null;if(!$resolved)continue;$resolved['visible']=($resolved['visible']??true)&&($b['visible']??true);$add('page/'.$r['id'].'/'.$kind.'/'.$b['id'],$resolved,$ref);}else $add('page/'.$r['id'].'/'.$kind.'/'.$b['id'],$b);}
 foreach($d['globalBlocks']??[] as $r)foreach(['draft','published'] as $kind)$add('global/'.$r['id'].'/'.$kind,$r[$kind]??null);
 return $out;
}
function priceAuditDiff(array $old,array $new):array{
 $changes=[];$count=0;foreach(array_unique(array_merge(array_keys($old),array_keys($new))) as $key){$a=$old[$key]??null;$b=$new[$key]??null;if(($a['hash']??null)===($b['hash']??null))continue;$count++;if(count($changes)<20)$changes[]=['object'=>$key,'before'=>$a['summary']??null,'after'=>$b['summary']??null];}return ['count'=>$count,'changes'=>$changes];
}
function priceJournalRead():array{
 $f=ROOT.'/storage/price-audit.json';if(!is_file($f))return [];if(is_link($f)||filesize($f)>3_000_000||(fileperms($f)&0077)!==0)throw new RuntimeException('Журнал цен недоступен.');$v=json_decode(file_get_contents($f),true,32,JSON_THROW_ON_ERROR);if(!is_array($v))throw new RuntimeException('Журнал цен недоступен.');return array_slice($v,0,100);
}
function priceJournalWrite(array $diff,string $action):void{
 if(empty($diff['count']))return;umask(0077);$lock=null;try{$lock=fopen(ROOT.'/storage/price-audit.lock','c+');if(!$lock||!flock($lock,LOCK_EX))throw new RuntimeException('price audit lock');$rows=priceJournalRead();array_unshift($rows,['at'=>gmdate('c'),'action'=>$action,'session'=>substr($_SESSION['handle']??'',0,12)]+$diff);$rows=array_slice($rows,0,100);while(strlen(j($rows))>2_500_000&&count($rows)>1)array_pop($rows);atomic(ROOT.'/storage/price-audit.json',j($rows));}catch(Throwable $e){error_log('Bazaltix CMS: price journal write failed');}finally{if(is_resource($lock)){flock($lock,LOCK_UN);fclose($lock);}}auditEvent('price-change');
}
