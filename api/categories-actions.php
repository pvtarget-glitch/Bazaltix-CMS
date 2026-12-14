<?php
function applyCategoriesAction(array &$d, string $action, string $rid, array $v): void
{
    switch ($action) {
        case "kit-install":
            $d = installKit($d, s($v["kit"] ?? ""));
            break;
        case "category-save":
            $i = idx($d["categories"], $rid);
            if ($rid && $i < 0) {
                throw new RuntimeException("Категория не найдена.");
            }
            $sl = slug($v["slug"] ?? "");
            if (in_array($sl, ["admin", "legal", "assets", "uploads", "robots", "sitemap"], true)) {
                throw new RuntimeException("Служебный адрес.");
            }
            $title = s($v["title"] ?? "", 200);
            if (!$title) {
                throw new RuntimeException("Введите название.");
            }
            foreach ($d["categories"] as $c) {
                if ($c["id"] !== $rid && $c["slug"] === $sl) {
                    throw new RuntimeException("Адрес уже занят.");
                }
            }
            foreach ($d["pages"] as $r) {
                foreach (["draft", "published"] as $k) {
                    if ($r[$k] && $r[$k]["category"] === "" && $r[$k]["slug"] === $sl) {
                        throw new RuntimeException("Адрес занят страницей.");
                    }
                };
            }
            $cat = [
                "id" => $rid ?: id(),
                "slug" => $sl,
                "title" => $title,
                "description" => s($v["description"] ?? "", 2000),
                "enabled" => ($v["enabled"] ?? false) === true,
                "design" => $i < 0 ? [] : $d["categories"][$i]["design"] ?? [],
            ];
            if ($i < 0) {
                $d["categories"][] = $cat;
                $p = page(
                    $title,
                    "obzor",
                    $cat["id"],
                    [
                        block("hero", $title),
                        block("cards", "Услуги"),
                        block("price", "Стоимость работ"),
                        block("call", "Связаться с мастером"),
                    ],
                    true,
                );
                $d["pages"][] = ["id" => $p["id"], "draft" => $p, "published" => null, "history" => []];
                foreach (
                    [
                        "uslugi" => ["Услуги", "cards"],
                        "neispravnosti" => ["Неисправности", "faults"],
                        "ceny" => ["Цены", "price"],
                        "marki" => ["Производители", "brands"],
                    ]
                    as $sl => $meta
                ) {
                    $q = page(
                        $meta[0],
                        $sl,
                        $cat["id"],
                        [block($meta[1], $meta[0]), block("call", "Связаться с мастером")],
                        true,
                    );
                    $q["seo"] = s($meta[0] . " — " . $title, 240);
                    $d["pages"][] = ["id" => $q["id"], "draft" => $q, "published" => null, "history" => []];
                }
                $d = addCategoryMenu($d, $cat["id"]);
            } else {
                $d["categories"][$i] = $cat;
            }
            break;
        case "category-delete":
            foreach ($d["trash"] as $r) {
                foreach (["draft", "published"] as $k) {
                    if (($r[$k]["category"] ?? "") === $rid) {
                        throw new RuntimeException("Сначала обработайте страницы этой категории в корзине.");
                    }
                };
            }
            foreach ($d["catalog"] as $entry) {
                if ($entry["category"] === $rid) {
                    throw new RuntimeException("Сначала перенесите записи справочников.");
                }
            }
            foreach ($d["pages"] as $r) {
                foreach (["draft", "published"] as $k) {
                    if (($r[$k]["category"] ?? "") === $rid) {
                        throw new RuntimeException("Сначала удалите или перенесите страницы категории.");
                    }
                };
            }
            foreach ($d["prices"] as $r) {
                if ($r["category"] === $rid) {
                    throw new RuntimeException("Сначала перенесите позиции прайса.");
                }
            }
            $d["categories"] = array_values(array_filter($d["categories"], fn($r) => $r["id"] !== $rid));
            break;

        default:
            throw new RuntimeException("Неизвестная операция.");
    }
}
