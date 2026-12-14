<?php
declare(strict_types=1);

// Version 1 accepts data only. No package can supply scripts, CSS, templates or paths.
function extensionType(string $type): bool
{
    return preg_match('/^x-[a-z][a-z0-9-]{1,39}$/D',$type) === 1;
}

function packageText(mixed $v, int $bytes, bool $required=false): string
{
    if (!is_string($v) || strlen($v)>$bytes || ($required && trim($v)==='') ||
        preg_match('/[<>\x00-\x08\x0b\x0c\x0e-\x1f]/u',$v)) {
        throw new RuntimeException('Проверьте длину и формат текста в пакете. HTML не поддерживается.');
    }
    return trim($v);
}

function compatibleBlock(array $m,string $version): bool
{
    if (version_compare($version,'2.13.2','<') &&
        (isset($m['minCms']) || isset($m['maxCms']) || isset($m['linkLabel']) || in_array($m['layout'],['specs','quotes','team'],true))) return false;
    return (!isset($m['minCms']) || version_compare($version,$m['minCms'],'>=')) &&
        (!isset($m['maxCms']) || version_compare($version,$m['maxCms'],'<='));
}

function incompatibleBlocks(array $site,string $version): array
{
    $ids=[];
    foreach ($site['extensions']??[] as $row) {
        if (!compatibleBlock($row['manifest'],$version)) $ids[]=$row['id'];
    }
    return $ids;
}

function extensionManifest(mixed $v): array
{
    if (!is_array($v) || ($v['format']??null)!=='service-cms.block/1' ||
        array_diff(array_keys($v),['format','id','name','version','layout','title','text','items','labels','search','sort','minCms','maxCms','linkLabel']) ||
        !is_string($v['id']??null) || !extensionType($v['id']) ||
        !is_string($v['version']??null) || !preg_match('/^\d{1,4}\.\d{1,4}\.\d{1,4}$/D',$v['version']) ||
        !in_array($v['layout']??null,['numbers','timeline','directory','accordion','specs','quotes','team'],true) ||
        !is_array($v['items']??null) || !array_is_list($v['items']) || count($v['items'])>12 ||
        strlen(j($v))>16384) {
        throw new RuntimeException('Неверный пакет блока. Нужен формат service-cms.block/1 до 16 КиБ.');
    }
    foreach (['minCms','maxCms'] as $bound) {
        if (array_key_exists($bound,$v) && (!is_string($v[$bound]) || !preg_match('/^\d{1,4}\.\d{1,4}\.\d{1,4}$/D',$v[$bound])))
            throw new RuntimeException('Версию CMS указывают в формате 2.13.2.');
    }
    if (!compatibleBlock($v,VERSION)) throw new RuntimeException('Пакет несовместим с Bazaltix CMS '.VERSION.'. Проверьте minCms и maxCms.');
    if (array_key_exists('linkLabel',$v)) $v['linkLabel']=packageText($v['linkLabel'],80,true);
    foreach (['search','sort'] as $option) {
        if (array_key_exists($option,$v) && !is_bool($v[$option])) throw new RuntimeException('Для поиска и сортировки укажите true или false.');
    }
    if (array_key_exists('labels',$v)) {
        if (!is_array($v['labels']) || array_diff(array_keys($v['labels']),['title','text'])) throw new RuntimeException('Проверьте подписи полей.');
        foreach ($v['labels'] as $key=>$label) $v['labels'][$key]=packageText($label,80,true);
    }
    $v['name']=packageText($v['name']??null,100,true);
    $v['title']=packageText($v['title']??$v['name'],240);
    $v['text']=packageText($v['text']??'',800);
    foreach ($v['items'] as $i=>$row) {
        if (!is_array($row) || array_diff(array_keys($row),['title','text'])) {
            throw new RuntimeException('Проверьте элементы блока.');
        }
        $v['items'][$i]=['title'=>packageText($row['title']??null,200,true),'text'=>packageText($row['text']??'',500)];
    }
    if (strlen(j($v))>16384) throw new RuntimeException('Сократите содержимое блока до 16 КиБ.');
    return $v;
}

function cleanExtensions(mixed $rows): array
{
    if (!is_array($rows) || !array_is_list($rows) || count($rows)>32) throw new RuntimeException('Допускается до 32 расширений.');
    $out=[];
    foreach ($rows as $row) {
        $manifest=extensionManifest($row['manifest']??null);
        $id=$manifest['id'];
        if (isset($out[$id]) || !is_bool($row['enabled']??null)) throw new RuntimeException('Проверьте список расширений и уникальность ID.');
        $out[$id]=['id'=>$id,'enabled'=>$row['enabled'],'manifest'=>$manifest];
    }
    return array_values($out);
}

function changeExtension(array &$d,string $rid,array $data): void
{
    $rows=$d['extensions']??[];
    if (actorName()!=='owner') throw new RuntimeException('Только владелец сайта может управлять расширениями.');
    $op=$data['operation']??'';
    if ($op==='install') {
        $m=extensionManifest($data['manifest']??null);
        if (byId($rows,$m['id'])) throw new RuntimeException('Блок с таким ID уже установлен.');
        $rows[]=['enabled'=>true,'manifest'=>$m];
    } else {
        $i=idx($rows,$rid);
        if ($i<0 || ($data['current']??null)!==$rows[$i]) throw new RuntimeException('Список изменился. Обновите страницу.');
        if ($op==='upgrade') {
            $m=extensionManifest($data['manifest']??null);
            if ($m['id']!==$rid || !version_compare($m['version'],$rows[$i]['manifest']['version'],'>'))
                throw new RuntimeException('Для обновления нужен тот же ID и более новая версия пакета.');
            $rows[$i]['manifest']=$m;
        }
        elseif ($op==='remove') array_splice($rows,$i,1);
        elseif ($op==='toggle') $rows[$i]['enabled']=!$rows[$i]['enabled'];
        else throw new RuntimeException('Неизвестная операция с расширением.');
    }
    $d['extensions']=cleanExtensions($rows);
}

function importTheme(array $v): array
{
    $design=$v['design']??null;
    if (($v['format']??null)!=='service-cms.theme/1' || array_diff(array_keys($v),['format','title','design']) ||
        !is_array($design) || !$design || count(themeSubset($design))!==count($design)) {
        throw new RuntimeException('Неверная тема. Допускаются только параметры оформления Bazaltix CMS.');
    }
    return ['id'=>id(),'title'=>packageText($v['title']??null,120,true),'design'=>themeSubset($design)];
}

function extensionItems(array $b,array $d,bool $preview): void
{
    $ext=byId($d['extensions']??[],$b['type']);
    $layout=($ext['enabled']??false)?$ext['manifest']['layout']:'plain';
    echo '<div class="extension-list ext-'.e($layout).'">';
    $config=($ext['enabled']??false)?$ext['manifest']:[];
    $search=$config['search']??($layout==='directory');
    $sort=$config['sort']??false;
    if (($search || $sort) && !$preview) {
        echo '<div hidden class="extension-filter">';
        if ($search) echo '<label>Поиск по списку<input type="search" placeholder="Начните вводить название"></label>';
        if ($sort) echo '<label>Порядок<select><option value="">Как на сайте</option><option value="asc">От А до Я</option><option value="desc">От Я до А</option></select></label>';
        echo '<span role="status"></span></div>';
    }
    foreach ($b['items'] as $i=>$item) {
        $edit=$preview?' data-edit-item="'.$i.'" data-edit-field=':'';
        $details=$layout==='accordion';
        $tag=$details?'summary':'h3';
        $body=$layout==='quotes'?'blockquote':'p';
        echo $details?'<details class="extension-row">':'<article class="extension-row">';
        echo '<'.$tag.($preview?$edit.'"title"':'').'>'.inlineText($item,'title').'</'.$tag.'>';
        picture($item,'tile-image');
        echo '<'.$body.' class="prose"'.($preview?$edit.'"text"':'').'>'.inlineText($item,'text').'</'.$body.'>';
        if ($item['link']) echo '<a href="'.e($item['link']).'">'.e($config['linkLabel']??'Подробнее').'<span> →</span></a>';
        echo $details?'</details>':'</article>';
    }
    echo '</div>';
}
