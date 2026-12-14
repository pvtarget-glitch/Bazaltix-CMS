<?php
// Shared content has a separate draft and published version. Page placements own their ID and visibility.
function cleanSharedContent(array $b):array{
 if(!empty($b['globalId']))throw new RuntimeException('Вложенные общие блоки не поддерживаются.');
 $b=cleanBlock($b);unset($b['globalId']);return $b;
}
function saveSharedBlock(array $d,string $rid,array $v,bool $publish):array{
 $i=idx($d['globalBlocks'],$rid);if($rid!==''&&$i<0)throw new RuntimeException('Общий блок не найден.');
 $title=s($v['title']??'',200);if(!$title||!is_array($v['block']??null))throw new RuntimeException('Укажите название и содержимое общего блока.');
 $b=cleanSharedContent($v['block']);if($i<0){if(count($d['globalBlocks'])>=200)throw new RuntimeException('Лимит общих блоков.');$d['globalBlocks'][]=['id'=>id(),'title'=>$title,'draft'=>$b,'published'=>$publish?$b:null,'history'=>[]];}else{$old=$d['globalBlocks'][$i];if($old['title']!==$title||$old['draft']!==$b||($publish&&$old['published']!==$b)){$history=$old['history']??[];array_unshift($history,['at'=>gmdate('c'),'title'=>$old['title'],'block'=>$old['draft']]);$d['globalBlocks'][$i]['history']=array_slice($history,0,15);}$d['globalBlocks'][$i]['title']=$title;$d['globalBlocks'][$i]['draft']=$b;if($publish)$d['globalBlocks'][$i]['published']=$b;}
 return $d;
}
function resolveSharedBlock(array $b,array $d):?array{
 if(empty($b['globalId']))return $b;
 $g=byId($d['globalBlocks']??[],$b['globalId']);$pub=$g['published']??null;if(!$pub)return null;
 $pub['id']=$b['id'];$pub['visible']=($pub['visible']??true)&&($b['visible']??true);return $pub;
}
function categorySelection(array $d,string $rid,array $v):array{
 if(!byId($d['categories'],$rid))throw new RuntimeException('Категория не найдена.');
 $ids=$v['ids']??null;if(!is_array($ids)||!array_is_list($ids)||!$ids||count($ids)>1500)throw new RuntimeException('Выберите страницы категории.');
 $indices=[];foreach(array_unique($ids,SORT_REGULAR) as $pid){if(!is_string($pid))throw new RuntimeException('Неверная страница.');$i=idx($d['pages'],$pid);if($i<0||$d['pages'][$i]['draft']['category']!==$rid)throw new RuntimeException('Страница не относится к категории.');$indices[]=$i;}return $indices;
}
function publishCategoryDrafts(array $d,string $rid,array $v):array{
 foreach(categorySelection($d,$rid,$v) as $i){$r=$d['pages'][$i];$p=cleanPage($r['draft'],$d,$r['id']);checkPath($p,$d,$r['id']);if(isHome($r))throw new RuntimeException('Главная не может быть перенесена.');$d['pages'][$i]['published']=$p;}
 return $d; // category state and menu are deliberately unchanged
}
function categorySeoDrafts(array $d,string $rid,array $v):array{
 $titleSuffix=s($v['suffix']??'',120);$desc=s($v['description']??'',500);if(!$titleSuffix&&!$desc)throw new RuntimeException('Введите SEO-суффикс или описание.');
 $overwrite=($v['overwrite']??false)===true;
 foreach(categorySelection($d,$rid,$v) as $i){$r=&$d['pages'][$i];$p=$r['draft'];if($titleSuffix&&($overwrite||!$p['seo']))$p['seo']=s($p['title'].' — '.$titleSuffix,240);if($desc&&($overwrite||!$p['description']))$p['description']=s(str_replace('{title}',$p['title'],$desc),500);if($p!==$r['draft']){array_unshift($r['history'],['at'=>gmdate('c'),'page'=>$r['draft']]);$r['history']=array_slice($r['history'],0,15);$r['draft']=$p;}unset($r);}
 return $d;
}
function publicAdminSession(array $d):bool{
 $name='SERVICECMSADMIN';$sid=$_COOKIE[$name]??null;if(!is_string($sid)||!preg_match('/^[a-zA-Z0-9,-]{16,256}$/D',$sid))return false;
 // Never cache a response that might contain the administrator toolbar.
 header('Cache-Control: private, no-store');header('Vary: Cookie');
 sessionConfig();session_id($sid);
 if(!session_start(['read_and_close'=>true,'use_cookies'=>0,'use_only_cookies'=>1,'cache_limiter'=>'']))return false;
 if(actorName()!=='owner'){
   $active=readActiveSite();
   return validAdminSession($active)&&userAllows($active,'page-save');
 }
 return validSessionFingerprint($d['publicAuthFingerprint']??(empty($d['auth'])?'':authFingerprint($d)));
}
function installIllustrationLibrary(array $d): array
{
    $titles = ['Холодильник', 'Посудомоечная машина', 'Диагностика — лупа', 'Гарантия — щит',
        'Инструменты — ключ', 'Телефон — связь', 'Телевизор', 'Духовой шкаф', 'Варочная панель',
        'Кондиционер', 'Микроволновая печь'];
    foreach ($titles as $i => $title) {
        $path = '/uploads/'.sprintf('%032x', 10 + $i).'.webp';
        if (in_array($path, array_column($d['media'], 'path'), true)) continue;
        $info = @getimagesize(ROOT.'/public'.$path);
        if (!$info || ($info['mime'] ?? '') !== 'image/webp') {
            throw new RuntimeException('Иллюстрация отсутствует.');
        }
        $d['media'][] = ['id' => id(), 'path' => $path, 'title' => $title,
            'width' => $info[0], 'height' => $info[1], 'folder' => 'Иллюстрации сервиса'];
    }
    return $d;
}
