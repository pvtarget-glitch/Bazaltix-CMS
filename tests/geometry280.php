<?php
require dirname(__DIR__).'/core.php';
require_once ROOT.'/restore.php';
function ensureGeometry(bool $ok):void{
    if(!$ok)throw new RuntimeException('Section geometry regression');
}
$d=upgradeState(blankSite());
$values=['sectionWidth'=>'83','phoneWidth'=>'92','minHeight'=>'492','phoneHeight'=>'0','padTop'=>42,'padBottom'=>0];
$block=cleanBlock($values+['type'=>'text','text'=>'Текст страницы']);
foreach($values as $key=>$v)ensureGeometry($block[$key]===$v);
ensureGeometry(str_contains(builderStyle($block),'--sectionWidth:83%'));
ensureGeometry(str_contains(builderStyle($block),'--phoneHeight:0px'));
foreach (['sectionWidth'=>[50,100],'phoneWidth'=>[80,100],'minHeight'=>[0,1200],'phoneHeight'=>[0,1200]] as $key=>[$a,$b]){
    foreach([$a,$b] as $n)ensureGeometry(cleanBuilder([$key=>(string)$n])===[$key=>(string)$n]);
    foreach ([(string)($a-1),(string)($b+1),'32px','80.5','80%','50;','091','100px',true,null,[]] as $x)ensureGeometry(!isset(cleanBuilder([$key=>$x])[$key]));
}
foreach(['form','divider','space'] as $type)ensureGeometry(cleanBuilder(['type'=>$type]+$values)===[]);
$d['pages'][0]['draft']['blocks']=[$block];
$copy=validateBackup($d)['pages'][0]['draft']['blocks'][0];
foreach($values as $key=>$v)ensureGeometry($copy[$key]===$v);
echo "Desktop and mobile dimensions, bounds, units, special blocks, backup OK\n";
