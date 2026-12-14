<?php
declare(strict_types=1);
require dirname(__DIR__).'/core.php';
require_once ROOT.'/restore.php';
require_once ROOT.'/render.php';
function packageCheck(bool $ok,string $label):void{
    if(!$ok)throw new RuntimeException($label);
}
function mustRejectPackage(callable $fn):void{
    try{$fn();}catch(RuntimeException $e){return;}
    throw new RuntimeException('Unexpected package acceptance');
}
$d=blankSite();
foreach(glob(ROOT.'/examples/extensions/*.json') as $file){
    $m=json_decode(file_get_contents($file),true,16,JSON_THROW_ON_ERROR);
    $op=['operation'=>'install','manifest'=>$m];
    changeExtension($d,'',$op);
    mustRejectPackage(fn()=>changeExtension($d,'',$op));
    foreach([['id'=>'text'],['format'=>'service-cms.block/9'],['layout'=>'missing'],['name'=>'<b>test</b>'],['extra'=>false],['sort'=>1],['items'=>array_fill(0,13,['title'=>'too many'])]] as $bad){
        mustRejectPackage(fn()=>extensionManifest(array_replace($m,$bad)));
    }
    $b=cleanBlock(['type'=>$m['id'],'title'=>$m['title'],'items'=>$m['items']]);
    $d['pages'][0]['draft']['blocks'][]=$b;
    ob_start();renderBlock($b,$d,2);$html=ob_get_clean();
    packageCheck(str_contains($html,'ext-'.$m['layout']) && str_contains($html,$m['items'][0]['title']),'Rendering');
}
$theme=json_decode(file_get_contents(ROOT.'/examples/themes/atelier.json'),true);
$stored=importTheme($theme);
packageCheck($stored['design']==$theme['design'],'Design roundtrip');
$d['designThemes']=[$stored];
$theme['design']['phone']='123';
mustRejectPackage(fn()=>importTheme($theme));
$backup=validateBackup(json_decode(j($d),true));
packageCheck($backup['extensions']===$d['extensions'] && $backup['designThemes']===$d['designThemes'],'Backup packages');
packageCheck(array_column($d['pages'][0]['draft']['blocks'],'type')===array_column($backup['pages'][0]['draft']['blocks'],'type'),'Backup types');
$old=$d['extensions'][0];
$change=['operation'=>'toggle','current'=>$old];
changeExtension($d,$old['id'],$change);
mustRejectPackage(fn()=>changeExtension($d,$old['id'],$change));
$row=$d['extensions'][0];
$next=array_replace($row['manifest'],['version'=>'1.2.0','linkLabel'=>'Открыть']);
$upgrade=['operation'=>'upgrade','current'=>$row,'manifest'=>$next];
$pages=$d['pages'];
changeExtension($d,$row['id'],$upgrade);
packageCheck(!$d['extensions'][0]['enabled'] && $d['pages']===$pages,'Upgrade preserves disabled state and content');
mustRejectPackage(fn()=>changeExtension($d,$row['id'],$upgrade));
mustRejectPackage(fn()=>changeExtension($d,$row['id'],array_replace($upgrade,['current'=>$d['extensions'][0],'manifest'=>$row['manifest']])));
foreach([['minCms'=>'9.0.0'],['maxCms'=>'2.13.1'],['minCms'=>'v3'],['linkLabel'=>'<x>']] as $bad)
    mustRejectPackage(fn()=>extensionManifest(array_replace($next,$bad)));
packageCheck(count(incompatibleBlocks($d,'2.13.1'))>=3 && !incompatibleBlocks($d,VERSION),'Rollback and upgrade compatibility');
$_SESSION['user']='desk';
$d['staff']['desk']=['role'=>'editor','auth'=>'test','rights'=>array_keys(USER_RIGHTS)];
mustRejectPackage(fn()=>changeExtension($d,'',$op));
packageCheck(!userAllows($d,'extension-change')&&!userAllows($d,'theme-import'),'Owner access');
echo "Seven block packages, compatibility, upgrades, invalid data, theme allowlist, backup, stale toggle and staff permissions OK\n";
