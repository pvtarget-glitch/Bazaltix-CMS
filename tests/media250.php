<?php
require dirname(__DIR__).'/core.php';
require ROOT.'/api/media-actions.php';
$d=blankSite();
$rows=array_slice($d['media'],0,2);
$before=$d['media'];
function mediaCheck(bool $ok):void{
    if(!$ok)throw new RuntimeException('Unexpected media metadata change');
}
mediaCheck(mediaUsage(["productUndo"=>["items"=>[["image"=>$rows[0]["path"]]]]])===[$rows[0]["path"]=>1]);
$stale=$rows;
$stale[1]['title']='Changed elsewhere';
foreach ([$stale,[$rows[0],$rows[0]],[],array_fill(0,101,$rows[0])] as $bad){
    $rejected=false;
    try{applyMediaAction($d,'media-save','',['selection'=>$bad,'mode'=>'move','value'=>'Новая папка']);}
    catch(RuntimeException $e){$rejected=true;}
    mediaCheck($rejected&&$d['media']===$before);
}
applyMediaAction($d,'media-save','',['selection'=>$rows,'mode'=>'move','value'=>'Новая папка']);
mediaCheck($d['media'][0]['folder']==='Новая папка'&&$d['media'][1]['folder']==='Новая папка');
applyMediaAction($d,'media-save','',['selection'=>array_slice($d['media'],0,2),'mode'=>'rename','value'=>'Интерьер']);
mediaCheck($d['media'][0]['title']==='Интерьер 01'&&$d['media'][1]['title']==='Интерьер 02');
mediaCheck(array_column($d['media'],'path')===array_column($before,'path')&&array_slice($d['media'],2)===array_slice($before,2));
echo "Media batch selection, stale entries, duplicate IDs, size limits and stable URLs OK\n";
