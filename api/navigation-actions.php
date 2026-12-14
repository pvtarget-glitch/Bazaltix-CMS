<?php
function applyNavigationAction(array &$d, string $action, string $rid, array $v): void
{
    switch ($action) {
        case "category-menu-generate":
            $d = addCategoryMenu($d, $rid);
            break;
        case "category-menu-sync":
            $d = syncCategoryMenu($d, $rid);
            break;
        case "category-menu-save":
            $i = idx($d["categoryMenus"], $rid);
            if ($i < 0) {
                throw new RuntimeException("Дерево не найдено.");
            }
            $d["categoryMenus"][$i] = cleanCategoryMenu($v, $d, $rid);
            break;
        case "menu-save":
            $d["menu"] = cleanMenu($v["menu"] ?? null, $d);
            break;
        case "redirect-add":
            $from=localLink($v['from']??'');
            $target=menuPage($d,$rid);
            if (!$target || !$from || $from==='/' || $from!==($v['from']??'') ||
                preg_match('~^/(admin|legal|assets|uploads|products)(/|$)~D',$from) ||
                isset($d['redirects'][$from]) || count($d['redirects'])>=1000)
                throw new RuntimeException('Выберите опубликованную страницу и свободный старый путь вида /old-page.');
            foreach($d['pages'] as $row) foreach(['draft','published'] as $key)
                if (!empty($row[$key]) && pagePath($row[$key],$d)===$from) throw new RuntimeException('Этот адрес уже занят страницей.');
            $d['redirects'][$from]=$rid;
            break;
        case "redirect-delete":
            $from = localLink($v["from"] ?? "");
            unset($d["redirects"][$from]);
            break;

        default:
            throw new RuntimeException("Неизвестная операция.");
    }
}
