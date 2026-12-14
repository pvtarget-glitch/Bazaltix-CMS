<?php
function applyMediaAction(array &$d, string $action, string $rid, array $v): void
{
    switch ($action) {
        case "library-install":
            $d = installIllustrationLibrary($d);
            break;
        case "media-save":
            if (array_key_exists("selection", $v)) {
                updateMediaSelection($d, $v);
                break;
            }
            $i = idx($d["media"], $rid);
            if ($i < 0) {
                throw new RuntimeException("Файл не найден.");
            }
            $title = s($v["title"] ?? "", 200);
            if (!$title) {
                throw new RuntimeException("Введите название.");
            }
            $d["media"][$i]["title"] = $title;
            $d["media"][$i]["folder"] = s($v["folder"] ?? "", 100);
            break;

        default:
            throw new RuntimeException("Неизвестная операция.");
    }
}

// Keep stored paths stable. Validate the entire selection before applying metadata changes.
function updateMediaSelection(array &$d, array $v): void
{
    $rows = $v['selection'];
    if (!is_array($rows) || !array_is_list($rows) || !$rows || count($rows)>100) {
        throw new RuntimeException('Выберите от 1 до 100 изображений.');
    }
    $mode=$v['mode']??'';
    $value=$v['value']??null;
    $limit=$mode==='move'?100:160;
    if (!in_array($mode,['move','rename'],true)||!is_string($value)||strlen(trim($value))>$limit) {
        throw new RuntimeException('Проверьте операцию и длину названия.');
    }
    $value=s($value,$limit);
    if ($mode==='rename' && $value==='') throw new RuntimeException('Задайте общее название.');
    $map=array_flip(array_column($d['media'],'id'));
    $changes=[];
    foreach ($rows as $pos=>$row) {
        $id=is_array($row)?($row['id']??null):null;
        if(!is_string($id)||!isset($map[$id])||isset($changes[$map[$id]])){
            throw new RuntimeException('Список файлов изменился. Обновите медиатеку.');
        }
        $i=$map[$id];
        $old=$d['media'][$i];
        if(($row['title']??null)!==$old['title']||($row['folder']??null)!==($old['folder']??'')){
            throw new RuntimeException('Изображение уже изменено. Обновите медиатеку и повторите выбор.');
        }
        $changes[$i]=$mode==='move'?['folder'=>$value]:['title'=>sprintf('%s %02d',$value,$pos+1)];
    }
    foreach($changes as $i=>$patch)$d['media'][$i]=array_replace($d['media'][$i],$patch);
}
