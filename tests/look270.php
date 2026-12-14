<?php
require dirname(__DIR__).'/core.php';
require_once ROOT.'/restore.php';
require_once ROOT.'/api/settings.php';
function ensureLook(bool $ok):void {if(!$ok)throw new RuntimeException('Unexpected design values');}
$d=upgradeState(blankSite());
$design=['headerOrder'=>'phone,menu,brand','footerOrder'=>'legal,identity','footerTone'=>'paper',
    'headerPhone'=>'hide','headerLayout'=>'compact','headerTone'=>'ink','headerNav'=>'line',
    'cornerStyle'=>'sharp','surfaceDepth'=>'flat','mobileMenu'=>'open','mobileSpacing'=>'airy',
    'mobileBrand'=>'compact','mobileFooter'=>'center'];
$bad=['phone'=>'+70000000000','name'=>'Private','provider'=>'Example','footerNote'=>'Text','logo'=>'logo'];
ensureLook(themeSubset($design+$bad)==$design);
ensureLook(themeSubset(['headerOrder'=>'phone,phone,brand','footerLayout'=>'other','headerNav'=>['tabs'],'mobileMenu'=>'oops'])===[]);
ensureLook(!isset(designSubset($design)['headerPhone']));
$d['designThemes']=[['id'=>'0011223344556677','title'=>'Стиль','design'=>$design]];
$d['settings']=normalizedSettingsUpdate($d['settings'],$design);
$d=validateBackup($d);
ensureLook($d['designThemes'][0]['design']==$design);
foreach($design as $k=>$v)ensureLook($d['settings'][$k]===$v);
ensureLook(str_contains(studioClasses($d['settings']),'headerTone-ink'));
echo "Theme isolation, slot validation, mobile and header settings backup OK\n";
