<?php
declare(strict_types=1);

function cleanUnusedMedia(array $input): never
{
    $ids=$input['ids']??[];
    if(!is_array($ids)||!array_is_list($ids)||!$ids||count($ids)>50||count(array_filter($ids,'is_string'))!==count($ids)
        ||count(array_unique($ids))!==count($ids)) throw new RuntimeException('Выберите от 1 до 50 разных фотографий.');
    $protected=json_decode(file_get_contents(ROOT.'/INTEGRITY.json'),true,32,JSON_THROW_ON_ERROR)['files'];
    $moved=[];
    try {
        $site=mutate(function($d)use($ids,$protected,&$moved){
            if(actorName()!=='owner'||!validAdminSession($d)) throw new RuntimeException('Доступ только владельцу.');
            assertStepAtWrite('media-clean');
            $used=mediaUsage($d);
            $paths=[];
            foreach($ids as $id){
                $row=byId($d['media'],$id);
                $path=imagePath($row['path']??'');
                $file=ROOT.'/public'.$path;
                if(!$path||isset($used[$path])||isset($protected['public'.$path])||is_link($file)||!is_file($file))
                    throw new RuntimeException('Файл уже используется, входит в поставку или отсутствует. Обновите список.');
                $paths[]=$file;
            }
            foreach($paths as $file){
                $tmp=ROOT.'/storage/cleanup-'.bin2hex(random_bytes(12));
                if(!rename($file,$tmp)) throw new RuntimeException('Проверьте права на папки фотографий и хранилища.');
                $moved[$file]=$tmp;
            }
            $d['media']=array_values(array_filter($d['media'],fn($m)=>!in_array($m['id'],$ids,true)));
            return $d;
        });
    } catch(Throwable $e) {
        foreach($moved as $file=>$tmp) if(!file_exists($file)) rename($tmp,$file);
        throw $e;
    }
    $left=0;
    foreach($moved as $file=>$tmp) {
        if(!@unlink($tmp)) $left++;
        if(is_link(IMAGE_CACHE_DIR))continue;
        $name=basename($file);
        foreach(glob(IMAGE_CACHE_DIR.'/'.$name.'*')?:[] as $copy){
            $key=basename($copy);
            if((in_array($key,[$name.'.json',$name.'.lock'],true)||preg_match(IMAGE_COPY_PATTERN,$key))&&!@unlink($copy)) $left++;
        }
    }
    auditEvent('media-clean');
    reply(['state'=>editorState($site),'left'=>$left]);
}
