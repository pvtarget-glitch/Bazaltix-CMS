<?php
declare(strict_types=1);
function catalogTypes(): array
{
    return [
        "cards" => "Услуги",
        "brands" => "Производители",
        "errors" => "Коды ошибок",
        "faults" => "Неисправности",
    ];
}
function cleanCatalog(array $v, array $d, string $rid): array
{
    $type = s($v["type"] ?? "");
    $cat = s($v["category"] ?? "");
    $title = s($v["title"] ?? "", 300);
    if (!isset(catalogTypes()[$type]) || !$title || ($cat && !byId($d["categories"], $cat))) {
        throw new RuntimeException("Укажите тип, название и корректную категорию.");
    }
    return [
        "id" => $rid ?: id(),
        "type" => $type,
        "category" => $cat,
        "title" => $title,
        "text" => s($v["text"] ?? "", 5000),
        "link" => localLink($v["link"] ?? ""),
        "pageId" => byId($d["pages"], s($v["pageId"] ?? "")) ? s($v["pageId"]) : "",
        "image" => imagePath($v["image"] ?? ""),
        "alt" => s($v["alt"] ?? "", 300),
    ];
}
function cleanMenu(mixed $rows, array $d): ?array
{
    if ($rows === null) {
        return null;
    }
    if (!is_array($rows) || count($rows) > 60) {
        throw new RuntimeException("Некорректное меню.");
    }
    $out = [];
    foreach ($rows as $r) {
        if (!is_array($r)) {
            throw new RuntimeException("Некорректный пункт.");
        }
        $pid = s($r["page"] ?? "");
        if (!byId($d["pages"], $pid)) {
            throw new RuntimeException("Страница меню не найдена.");
        }
        $children = [];
        foreach (array_slice(is_array($r["children"] ?? null) ? $r["children"] : [], 0, 30) as $c) {
            if (!is_array($c) || !byId($d["pages"], s($c["page"] ?? ""))) {
                throw new RuntimeException("Подпункт меню не найден.");
            }
            $children[] = ["page" => $c["page"], "label" => s($c["label"] ?? "", 160)];
        }
        $out[] = ["page" => $pid, "label" => s($r["label"] ?? "", 160), "children" => $children];
    }
    return $out;
}
function menuPage(array $d, string $pid): ?array
{
    $r = byId($d["pages"], $pid);
    $p = $r["published"] ?? null;
    if (!$p || ($p["category"] !== "" && !(byId($d["categories"], $p["category"])["enabled"] ?? false))) {
        return null;
    }
    return $p;
}
