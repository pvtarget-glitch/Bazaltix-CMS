<?php
declare(strict_types=1);
function trashPage(array $d, string $rid): array
{
    $i = idx($d["pages"], $rid);
    if ($i < 0 || isHome($d["pages"][$i])) {
        throw new RuntimeException("Главную нельзя удалить.");
    }
    if (count($d["trash"]) >= 200) {
        throw new RuntimeException("Корзина заполнена (200 страниц). Освободите место.");
    }
    $r = $d["pages"][$i];
    $r["deletedAt"] = gmdate("c");
    $d["trash"][] = $r;
    array_splice($d["pages"], $i, 1);
    if (is_array($d["menu"])) {
        $d["menu"] = array_values(array_filter($d["menu"], fn($m) => $m["page"] !== $rid));
        foreach ($d["menu"] as &$m) {
            $m["children"] = array_values(array_filter($m["children"], fn($c) => $c["page"] !== $rid));
        }
        unset($m);
    }
    foreach ($d["catalog"] as &$c) {
        if (($c["pageId"] ?? "") === $rid) {
            $c["pageId"] = "";
        }
    }
    unset($c);
    return $d;
}
function restoreTrashedPage(array $d, string $rid, ?string $newSlug = null): array
{
    $i = idx($d["trash"], $rid);
    if ($i < 0 || byId($d["pages"], $rid)) {
        throw new RuntimeException("Страница не найдена или конфликт идентификатора.");
    }
    $r = $d["trash"][$i];
    $draft = $r["draft"];
    if ($newSlug !== null) {
        $draft["slug"] = slug($newSlug);
    }
    $p = cleanPage($draft, $d, $rid);
    if (pagePath($p, $d) === "/") {
        throw new RuntimeException("Нельзя заменить главную.");
    }
    checkPath($p, $d, $rid);
    $r["draft"] = $p;
    if ($r["published"] && $r["published"] !== $p) {
        array_unshift($r["history"], ["at" => $r["deletedAt"], "page" => $r["published"]]);
        $r["history"] = array_slice($r["history"], 0, 15);
    }
    $r["published"] = null;
    unset($r["deletedAt"]);
    $d["pages"][] = $r;
    array_splice($d["trash"], $i, 1);
    return $d;
}
