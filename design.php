<?php
/** Strict, reusable presentation settings, never executable templates. */
function designOptions():array{return studioChoices()+['theme'=>['blue','orange','green'],'radius'=>['rounded','square'],'font'=>['system','serif'],'siteWidth'=>['standard','wide','narrow'],'bodySize'=>['standard','small','large'],'density'=>['standard','compact','airy'],'buttonShape'=>['inherit','square','pill']];}
function designSubset(mixed $v):array{if(!is_array($v))return [];$out=[];foreach(designOptions() as $k=>$allowed)if(in_array($v[$k]??null,$allowed,true))$out[$k]=$v[$k];if(is_string($v['accent']??null)&&preg_match('/^#[a-f0-9]{6}$/iD',$v['accent']))$out['accent']=$v['accent'];return $out;}
function effectiveDesign(array $d,string $category):array{return array_replace($d['settings'],designSubset(byId($d['categories'],$category)['design']??[]));}
function slotOrder(mixed $raw,array $default):string{if(!is_string($raw))return implode(',',$default);$parts=explode(',',$raw);return count($parts)===count($default)&&count(array_unique($parts))===count($default)&&!array_diff($parts,$default)?$raw:implode(',',$default);}
function cleanThemes(mixed $rows):array{if(!is_array($rows)||!array_is_list($rows)||count($rows)>50)throw new RuntimeException('Не более 50 тем.');$out=[];$seen=[];foreach($rows as $r){if(!is_array($r)||!preg_match('/^[a-f0-9]{16}$/D',s($r['id']??''))||isset($seen[$r['id']])||!($title=s($r['title']??'',120)))throw new RuntimeException('Некорректная тема.');$seen[$r['id']]=true;$out[]=['id'=>$r['id'],'title'=>$title,'design'=>themeSubset($r['design']??[])];}return $out;}
/** Include drafts, published pages, history, trash, templates, global blocks and settings. Count references, not distinct pages. */
function mediaUsage(array $d):array{$counts=[];$walk=function($v)use(&$walk,&$counts){if(is_array($v)){foreach($v as $x)$walk($x);}elseif(is_string($v)&&str_starts_with($v,'/uploads/')&&strlen($v)<=50&&imagePath($v)===$v){$counts[$v]=($counts[$v]??0)+1;}};foreach(['pages','trash','templates','globalBlocks','catalog','products','productUndo','settings'] as $k)$walk($d[$k]??[]);return $counts;}

/** Only stored themes include the site-wide slot order and visibility. */
function themeSubset(mixed $input): array
{
    if (!is_array($input)) return [];
    $result = designSubset($input);
    foreach ([
        'headerLayout'=>['default','compact','center'],
        'footerLayout'=>['default','compact','center'],
        'headerPhone'=>['show','hide'],
        'headerSubtitle'=>['show','hide'],
        'footerHours'=>['show','hide'],
    ] as $key=>$values) {
        if (in_array($input[$key] ?? null, $values, true)) $result[$key]=$input[$key];
    }
    foreach (['headerOrder'=>['brand','menu','phone'], 'footerOrder'=>['identity','legal']] as $key=>$slots) {
        if (isset($input[$key]) && slotOrder($input[$key],$slots)===$input[$key]) $result[$key]=$input[$key];
    }
    return $result;
}
