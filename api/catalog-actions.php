<?php
function applyCatalogAction(array &$d, string $action, string $rid, array $v): void
{
    switch ($action) {
        case "price-save":
            $i = idx($d["prices"], $rid);
            if ($rid && $i < 0) {
                throw new RuntimeException("Позиция не найдена.");
            }
            $cat = s($v["category"] ?? "");
            if ($cat && !byId($d["categories"], $cat)) {
                throw new RuntimeException("Категория не найдена.");
            }
            $title = s($v["title"] ?? "", 300);
            if (!$title) {
                throw new RuntimeException("Введите название.");
            }
            $r = [
                "id" => $rid ?: id(),
                "category" => $cat,
                "title" => $title,
                "price" => s($v["price"] ?? "", 300),
                "note" => s($v["note"] ?? "", 1000),
            ];
            if ($i < 0) {
                $d["prices"][] = $r;
            } else {
                $d["prices"][$i] = $r;
            }
            break;
        case "price-delete":
            $d["prices"] = array_values(array_filter($d["prices"], fn($r) => $r["id"] !== $rid));
            break;
        case "catalog-save":
            $i = idx($d["catalog"], $rid);
            if ($rid && $i < 0) {
                throw new RuntimeException("Запись не найдена.");
            }
            $r = cleanCatalog($v, $d, $rid);
            if ($i < 0) {
                $d["catalog"][] = $r;
            } else {
                $d["catalog"][$i] = $r;
            }
            break;
        case "catalog-page":
            $entry = byId($d["catalog"], $rid);
            if (!$entry || !$entry["category"]) {
                throw new RuntimeException("Выберите запись с категорией техники.");
            }
            $sl = slug($v["slug"] ?? "");
            $hero = block("hero", $entry["title"], $entry["text"]);
            $hero["image"] = $entry["image"];
            $hero["alt"] = $entry["alt"];
            $price = block("price", "Стоимость работ", "Стоимость уточняется до начала работ.");
            $price["priceIds"] = array_column(
                array_values(array_filter($d["prices"], fn($r) => $r["category"] === $entry["category"])),
                "id",
            );
            $p = page($entry["title"], $sl, $entry["category"], [
                $hero,
                $price,
                block("call", "Связаться с мастером", "Уточните условия обслуживания по телефону."),
            ]);
            $p["description"] = s($entry["text"], 500);
            checkPath($p, $d, $p["id"]);
            $d["pages"][] = ["id" => $p["id"], "draft" => $p, "published" => null, "history" => []];
            $ci = idx($d["catalog"], $rid);
            $d["catalog"][$ci]["pageId"] = $p["id"];
            break;
        case "catalog-delete":
            $d["catalog"] = array_values(array_filter($d["catalog"], fn($r) => $r["id"] !== $rid));
            break;

        default:
            throw new RuntimeException("Неизвестная операция.");
    }
}
