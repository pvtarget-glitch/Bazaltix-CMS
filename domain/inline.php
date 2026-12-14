<?php
declare(strict_types=1);

// Non-overlapping runs indexed by Unicode code point. No user markup is stored.
function inlineFields(array $input,array $clean):array
{
    $out=[];
    foreach(['title','text'] as $field){
        $key=$field.'Marks';
        $runs=$input[$key]??null;
        if(!is_array($runs)||!$runs) continue;
        if(count($runs)>128)throw new RuntimeException('Слишком много фрагментов оформления в одном поле. Упростите выделение.');
        $size=preg_match_all('/./us',$clean[$field]??'');
        // The text normalizer trims ASCII whitespace. Shift offsets with it.
        $raw=is_string($input[$field]??null)?$input[$field]:'';
        $shift=strlen($raw)-strlen(ltrim($raw));
        $last=0;
        foreach($runs as $run){
            if(!is_array($run)||count($run)!==3) continue;
            [$start,$end,$mask]=array_values($run);
            if(!is_int($start)||!is_int($end)||!is_int($mask)||$start<0||$end<=$start||$mask<1||$mask>7)continue;
            $start=max(0,$start-$shift);
            $end=min($size,$end-$shift);
            if($start<$last||$end<=$start)continue;
            $out[$key][]=[$start,$end,$mask];
            $last=$end;
        }
    }
    return $out;
}
function inlineText(array $data,string $field):string
{
    $text=$data[$field]??'';
    if(empty($data[$field.'Marks']))return e($text);
    $chars=preg_split('//u',$text,-1,PREG_SPLIT_NO_EMPTY);
    $out='';$last=0;
    foreach(inlineFields($data,$data)[$field.'Marks']??[] as [$start,$end,$mask]){
        $out.=e(implode('',array_slice($chars,$last,$start-$last)));
        $part=e(implode('',array_slice($chars,$start,$end-$start)));
        foreach([1=>'strong',2=>'em',4=>'u'] as $bit=>$tag){
            if($mask & $bit)$part='<'.$tag.'>'.$part.'</'.$tag.'>';
        }
        $out.=$part;
        $last=$end;
    }
    return $out.e(implode('',array_slice($chars,$last)));
}
function inlineButton(array $x,array $block):void
{
    $href=localLink($block['buttonHref']??'');
    $label=$block['buttonLabel']??'';
    if($href===''){callBtn($x,$label);return;}
    echo '<a class="cta" href="'.e($href).'">'.e($label?:'Подробнее').'</a>';
}
