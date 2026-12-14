<?php
require dirname(__DIR__).'/core.php';
require_once ROOT.'/readiness.php';
$d=blankSite();
$p=$d['pages'][0]['draft'];
$p['blocks']=[
    cleanBlock(['type'=>'image','image'=>'/uploads/'.str_repeat('f',32).'.webp']),
    cleanBlock(['type'=>'cards','items'=>[['title'=>'Ваш заголовок','link'=>'/not-found']]]),
    cleanBlock(['type'=>'image','visible'=>false]),
    cleanBlock(['type'=>'gallery','items'=>[]]),
    cleanBlock(['type'=>'call','buttonHref'=>'/legal']),
    cleanBlock(['type'=>'hero','buttonHref'=>'/gone']),
];
$before=j($d);
$notes=pageAdvice($p,$d,assistantRoutes($d));
$targets=array_map(fn($n)=>[$n['block'],$n['item'],$n['field']],$notes);
if ($targets!==[[0,-1,'image'],[1,0,'title'],[1,0,'link'],[3,-1,'items'],[5,-1,'title'],[5,-1,'buttonHref']] || $before!==j($d)) {
    throw new RuntimeException(j($notes));
}
$p['blocks']=[cleanBlock(['type'=>'space'])];
if (pageAdvice($p,$d,[])[0]['field']!=='blocks') throw new RuntimeException('Empty page');
echo "Missing file, sample, unpublished links, hidden block, empty gallery, decorative page, no mutation OK\n";
