<?php
/** Generated category navigation is separate from the existing hand-built menu. */
function categoryMenu(array $d,string $cat):?array{return byId($d['categoryMenus']??[],$cat);}
function menuNode(string $pid,string $label=''):array{return ['page'=>$pid,'label'=>$label,'enabled'=>true,'children'=>[]];}
function buildCategoryMenu(array $d,string $cat):array{
 $c=byId($d['categories'],$cat);if(!$c)throw new RuntimeException('Категория не найдена.');
 $pages=[];foreach($d['pages'] as $r)if($r['draft']['category']===$cat)$pages[$r['draft']['slug']]=$r['id'];
 if(!isset($pages['obzor']))throw new RuntimeException('Сначала создайте страницу обзора категории.');
 $root=menuNode($pages['obzor']);$root['enabled']=false;$used=[$root['page']=>true];$groups=[];
 foreach(['uslugi'=>'Услуги','neispravnosti'=>'Неисправности','ceny'=>'Цены','marki'=>'Производители','kody-oshibok'=>'Коды ошибок'] as $slug=>$label)if(isset($pages[$slug])){$groups[$slug]=count($root['children']);$root['children'][]=menuNode($pages[$slug],$label);$used[$pages[$slug]]=true;}
 $mapping=['cards'=>'uslugi','faults'=>'neispravnosti','brands'=>'marki','errors'=>'kody-oshibok'];
 foreach($d['catalog'] as $entry){$pid=$entry['pageId']??'';if($entry['category']!==$cat||!in_array($pid,$pages,true)||isset($used[$pid]))continue;$node=menuNode($pid);$key=$mapping[$entry['type']]??'';if(isset($groups[$key]))$root['children'][$groups[$key]]['children'][]=$node;else $root['children'][]=$node;$used[$pid]=true;}
 foreach($pages as $pid)if(!isset($used[$pid]))$root['children'][]=menuNode($pid);
 return ['id'=>$cat,'root'=>$root];
}
function cleanCategoryMenu(array $tree,array $d,string $cat):array{
 if(!byId($d['categories'],$cat))throw new RuntimeException('Категория не найдена.');$seen=[];$count=0;
 $walk=function($n,$depth)use(&$walk,&$seen,&$count,$d,$cat){if(!is_array($n)||$depth>2||++$count>1500)throw new RuntimeException('Некорректная глубина или размер меню.');$pid=s($n['page']??'');$r=byId($d['pages'],$pid);if(!$r||$r['draft']['category']!==$cat||isset($seen[$pid]))throw new RuntimeException('Пункт меню должен ссылаться на уникальную страницу этой категории.');if($depth===0&&$r['draft']['slug']!=='obzor')throw new RuntimeException('Корень меню — обзор категории.');$seen[$pid]=true;$out=menuNode($pid,s($n['label']??'',160));$out['enabled']=($n['enabled']??false)===true;$children=$n['children']??[];if(!is_array($children)||!array_is_list($children))throw new RuntimeException('Некорректные подпункты.');foreach($children as $child)$out['children'][]=$walk($child,$depth+1);return $out;};
 return ['id'=>$cat,'root'=>$walk($tree['root']??null,0)];
}
function addCategoryMenu(array $d,string $cat):array{if(categoryMenu($d,$cat))throw new RuntimeException('Дерево уже создано.');$d['categoryMenus'][]=buildCategoryMenu($d,$cat);return $d;}
/** Add missing pages while preserving edited labels, ordering and visibility. New nodes disabled on sync. */
function syncCategoryMenu(array $d,string $cat):array{
 $i=idx($d['categoryMenus'],$cat);if($i<0)return addCategoryMenu($d,$cat);$old=$d['categoryMenus'][$i]['root'];$new=buildCategoryMenu($d,$cat)['root'];$seen=[];
 $collect=function($n)use(&$collect,&$seen){$seen[$n['page']]=true;foreach($n['children'] as $c)$collect($c);};$collect($old);
 foreach($new['children'] as $n){$at=-1;foreach($old['children'] as $k=>$o)if($o['page']===$n['page']){$at=$k;break;}
  if(!isset($seen[$n['page']])){$n['enabled']=false;$n['children']=array_values(array_filter($n['children'],fn($c)=>!isset($seen[$c['page']])));$old['children'][]=$n;$collect($n);}
  elseif($at>=0){foreach($n['children'] as $c)if(!isset($seen[$c['page']])){$c['enabled']=false;$old['children'][$at]['children'][]=$c;$collect($c);}}
  else{foreach($n['children'] as $c)if(!isset($seen[$c['page']])){$c['enabled']=false;$old['children'][]=$c;$collect($c);}}
 }
 $d['categoryMenus'][$i]=cleanCategoryMenu(['root'=>$old],$d,$cat);return $d;
}
function pruneCategoryMenus(array $d):array{
 $walk=function($n,$cat)use(&$walk,$d){$r=byId($d['pages'],$n['page']);if(!$r||$r['draft']['category']!==$cat)return null;$children=[];foreach($n['children'] as $c)if($v=$walk($c,$cat))$children[]=$v;$n['children']=$children;return $n;};
 $out=[];foreach($d['categoryMenus']??[] as $m)if(byId($d['categories'],$m['id'])&&($root=$walk($m['root'],$m['id']))&&(byId($d['pages'],$root['page'])['draft']['slug']??'')==='obzor')$out[]=['id'=>$m['id'],'root'=>$root];$d['categoryMenus']=$out;return $d;
}
function visibleMenuNode(array $node,array $d):?array{if(!($node['enabled']??false)||!($p=menuPage($d,$node['page'])))return null;$node['title']=$node['label']?:$p['title'];$node['url']=pagePath($p,$d);$node['children']=array_values(array_filter(array_map(fn($c)=>visibleMenuNode($c,$d),$node['children'])));return $node;}
// Exact page identity and visible descendants; no URL-prefix guessing.
function navActive(array $target,array $current):bool{
 return $target['id']===$current['id']||($target['category']!==''&&$target['slug']==='obzor'&&$target['category']===$current['category']);
}
function navAnchor(array $target,array $d,array $current,string $label='',string $class=''):string{
 $exact=$target['id']===$current['id'];$active=navActive($target,$current);$class=trim($class.($active?' is-active':''));
 return '<a'.($class?' class="'.e($class).'"':'').' href="'.e(pagePath($target,$d)).'"'.($exact?' aria-current="page"':'').'>'.e($label?:$target['title']).'</a>';
}
function nodeActive(array $n,array $d,array $current):bool{
 $p=menuPage($d,$n['page']);if($p&&navActive($p,$current))return true;
 foreach($n['children'] as $c)if(nodeActive($c,$d,$current))return true;return false;
}
function renderCategoryMenuNode(array $n,array $d,array $current,int $depth=0):void{
 $p=menuPage($d,$n['page']);if(!$p)return;
 if(!$n['children']){echo navAnchor($p,$d,$current,$n['title']);return;}
 echo '<details class="category-menu-node depth-'.$depth.(nodeActive($n,$d,$current)?' is-active':'').'"><summary>'.e($n['title']).'</summary><div class="category-menu-panel">'.navAnchor($p,$d,$current,($depth===0?'Обзор: ':'Все: ').$n['title'],'category-menu-overview');foreach($n['children'] as $c)renderCategoryMenuNode($c,$d,$current,$depth+1);echo '</div></details>';
}
