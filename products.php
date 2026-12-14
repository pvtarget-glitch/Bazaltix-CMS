<?php
declare(strict_types=1);

const PRODUCT_STOCK = ["available" => "В наличии", "order" => "Под заказ", "absent" => "Нет в наличии"];
const PRODUCT_SETS = ["popular" => "Популярные товары", "new" => "Новинки", "sale" => "Акции"];
const PRODUCT_ROOT = "b7397f7f00000001";
function productData(array $site): array
{
    return $site["products"] ?? ["enabled" => false, "groups" => [], "items" => []];
}
function productReport(array $site): array
{
    $c = productData($site);
    return $c + ["undo" => isset($site["productUndo"]), "revision" => hash("sha256", j([$c,$site["productUndo"]??null]))];
}
function cleanOffer(array $row, array &$skus): array
{
    try {
        return validateProductOffer($row,$skus);
    } catch (RuntimeException $error) {
        $sku = s($row['sku'] ?? '',48);
        throw new RuntimeException(($sku !== '' ? "Артикул $sku. " : '') . $error->getMessage());
    }
}
function validateProductOffer(array $row, array &$skus): array
{
    $r = [];
    $sku = s($row["sku"] ?? "");
    if (!preg_match('/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,47}$/D', $sku) || isset($skus[strtoupper($sku)])) {
        throw new RuntimeException(
            "Укажите уникальный артикул из латинских букв, цифр, точки, дефиса или подчёркивания.",
        );
    }
    $skus[strtoupper($sku)] = true;
    $r["sku"] = $sku;
    foreach (["price", "old"] as $key) {
        $value = $row[$key] ?? "";
        if (
            !is_string($value) ||
            ($value !== "" && !preg_match('/^(0|[1-9][0-9]{0,8})(?:[.,][0-9]{1,2})?$/D', $value))
        ) {
            throw new RuntimeException(
                "Укажите цену в рублях с точностью до копейки или оставьте поле пустым.",
            );
        }
        $r[$key] = str_replace(",", ".", $value);
    }
    if ($r["old"] !== "" && ($r["price"] === "" || (float) $r["old"] <= (float) $r["price"])) {
        throw new RuntimeException("Старая цена должна быть выше текущей.");
    }
    $r["stock"] = s($row["stock"] ?? "");
    if (!isset(PRODUCT_STOCK[$r["stock"]])) {
        throw new RuntimeException("Проверьте наличие.");
    }
    return $r;
}
function productClean(array $c, array $site): array
{
    if (!is_bool($c["enabled"] ?? null)) {
        throw new RuntimeException("Выберите режим витрины.");
    }
    $out = ["enabled" => $c["enabled"], "groups" => [], "items" => []];
    $ids = array_fill_keys(array_column($site["pages"], "id"), true);
    $ids[PRODUCT_ROOT] = true;
    $paths = [];
    $skus = [];
    $media = array_fill_keys(array_column($site["media"], "path"), true);
    foreach (["groups" => 100, "items" => 500] as $kind => $limit) {
        $rows = $c[$kind] ?? null;
        if (!is_array($rows) || !array_is_list($rows) || count($rows) > $limit) {
            throw new RuntimeException("Проверьте размер каталога.");
        }
        foreach ($rows as $row) {
            if (!is_array($row)) {
                throw new RuntimeException("Некорректная запись.");
            }
            $id = s($row["id"] ?? "");
            $slug = s($row["slug"] ?? "");
            $title = s($row["title"] ?? "", 180);
            if (!preg_match('/^[a-f0-9]{16}$/D', $id) || isset($ids[$id]) || $title === "") {
                throw new RuntimeException("Проверьте название и идентификатор.");
            }
            if (
                !preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/D', $slug) ||
                strlen($slug) > 80 ||
                isset($paths[$slug])
            ) {
                throw new RuntimeException(
                    "Адрес занят или неверен. Используйте строчные латинские буквы, цифры и дефис.",
                );
            }
            $ids[$id] = true;
            $paths[$slug] = true;
            $r = compact("id", "slug", "title") + [
                "text" => s($row["text"] ?? "", 4000),
                "seo" => s($row["seo"] ?? "", 240),
                "description" => s($row["description"] ?? "", 500),
            ];
            if ($kind === "groups") {
                $r["parent"] = s($row["parent"] ?? "");
            } else {
                $r["group"] = s($row["group"] ?? "");
                if ($r["group"] !== "" && !byId($out["groups"], $r["group"])) {
                    throw new RuntimeException("Перенесите товары в другую категорию.");
                }
                $r += cleanOffer($row, $skus);
                $variants = $row["variants"] ?? [];
                if (!is_array($variants) || !array_is_list($variants) || count($variants) > 20) {
                    throw new RuntimeException("Допускается до 20 дополнительных вариантов.");
                }
                $names = [];
                foreach ($variants as $v) {
                    $name = s($v["label"] ?? "");
                    if (
                        !is_array($v) ||
                        $name === "" ||
                        strlen($name) > 100 ||
                        isset($names[productFold($name)])
                    ) {
                        throw new RuntimeException("Укажите разные названия вариантов до 100 байт.");
                    }
                    $names[productFold($name)] = true;
                    $r["variants"][] = ["label" => $name] + cleanOffer($v, $skus);
                }
                $r["specs"] = s($row["specs"] ?? "", 2000);
                foreach (["published", "popular", "new"] as $flag) {
                    $r[$flag] = ($row[$flag] ?? false) === true;
                }
                $images = $row["images"] ?? [];
                if (!is_array($images) || count($images) > 8) {
                    throw new RuntimeException("Выберите до восьми фото.");
                }
                foreach ($images as $img) {
                    if (!is_string($img) || !isset($media[$img]) || !imagePath($img)) {
                        throw new RuntimeException("Фото отсутствует в медиатеке.");
                    }
                }
                $r["images"] = array_values(array_unique($images));
            }
            $out[$kind][] = $r;
        }
    }
    foreach ($out["groups"] as $g) {
        $parent = $g["parent"];
        $depth = 1;
        while ($parent !== "") {
            $p = byId($out["groups"], $parent);
            if (!$p || ++$depth > 5) {
                throw new RuntimeException(
                    "Проверьте родительскую категорию. Допускается пять уровней без циклов.",
                );
            }
            $parent = $p["parent"];
        }
    }
    return $out;
}
function productChange(array $a): array
{
    $site = mutate(function ($d) use ($a) {
        if (actorName() !== "owner" || !validAdminSession($d)) {
            throw new RuntimeException("Войдите как владелец.");
        }
        assertStepAtWrite("products-save");
        if (($a["revision"] ?? null) !== productReport($d)["revision"]) {
            throw new PageConflict("Витрина изменилась в другой вкладке. Обновите список.");
        }
        $c = productData($d);
        $kind = $a["kind"] ?? "";
        if ($kind === "enabled") {
            $c["enabled"] = $a["value"] ?? null;
        } else {
            if (!in_array($kind, ["groups", "items"], true)) {
                throw new RuntimeException("Проверьте раздел.");
            }
            $id = s($a["id"] ?? "");
            $i = idx($c[$kind], $id);
            if ($id !== "" && $i < 0) {
                throw new RuntimeException("Запись не найдена.");
            }
            if (($a["remove"] ?? false) === true) {
                if ($i < 0) {
                    throw new RuntimeException("Не выбрана запись.");
                }
                array_splice($c[$kind], $i, 1);
            } else {
                if (!is_array($a["data"] ?? null)) {
                    throw new RuntimeException("Проверьте данные.");
                }
                $r = ["id" => $id ?: id()] + $a["data"];
                if ($i < 0) {
                    $c[$kind][] = $r;
                } else {
                    $c[$kind][$i] = $r;
                }
            }
        }
        unset($d["productUndo"]);
        $d["products"] = productClean($c, $d);
        return $d;
    }, []);
    auditEvent("products-save");
    return productReport($site);
}
function productTrail(array $groups, string $id): array
{
    $trail = [];
    while ($id !== "" && ($g = byId($groups, $id)) && count($trail) < 5) {
        array_unshift($trail, ["name" => $g["title"], "path" => "/products/" . $g["slug"]]);
        $id = $g["parent"];
    }
    return $trail;
}
function projectProducts(array &$out, array $site): void
{
    $c = productData($site);
    if (!$c["enabled"]) {
        return;
    }
    foreach ($site["pages"] as $r) {
        foreach (["draft", "published"] as $key) {
            if (($p = $r[$key] ?? null) && str_starts_with(pagePath($p, $site) . "/", "/products/")) {
                throw new RuntimeException(
                    "Витрине нужен свободный адрес /products. Перенесите одноимённую страницу.",
                );
            }
        }
    }
    if (in_array("products", array_column($site["categories"], "slug"), true)) {
        throw new RuntimeException("Категория products уже занимает адрес витрины.");
    }
    $out["productGroups"] = $c["groups"];
    $out["productsLive"] = true;
    $index = [
        "id" => PRODUCT_ROOT,
        "title" => "Каталог товаров",
        "slug" => "",
        "parent" => "",
        "text" => "",
        "seo" => "",
        "description" => "",
    ];
    foreach (array_merge([$index], $c["groups"], $c["items"]) as $row) {
        $item = isset($row["sku"]);
        if ($item && !$row["published"]) {
            continue;
        }
        $slug = "products" . ($row["slug"] !== "" ? "/" . $row["slug"] : "");
        $p = [
            "id" => $row["id"],
            "title" => $row["title"],
            "slug" => $slug,
            "category" => "",
            "nav" => false,
            "seo" => $row["seo"],
            "description" => $row["description"],
            "blocks" => [],
            "showcase" => $row,
        ];
        if ($item) {
            $form = block("form", "Запрос по товару · " . $row["title"] . " · " . $row["sku"]);
            $form["id"] = substr(hash("sha256", j($row)), 0, 16);
            $form["buttonLabel"] = "Отправить заявку";
            $form["formName"] = true;
            $form["formMessage"] = true;
            $p["blocks"][] = $form;
        }
        $out["pages"][] = ["id" => $p["id"], "published" => $p];
    }
}
function productPrice(array $r): string
{
    if ($r["price"] === "") {
        return "Цена по запросу";
    }
    $n = (float) $r["price"];
    return number_format($n, floor($n) === $n ? 0 : 2, ",", " ") . " ₽";
}
function productMoney(array $row): string
{
    $label = "<strong>" . e(productPrice($row)) . "</strong>";
    if ($row["old"] !== "") {
        $discount = (1 - (float) $row["price"] / (float) $row["old"]) * 100;
        $label .=
            " <del>" .
            e(productPrice(["price" => $row["old"]])) .
            '</del> <span class="pc-sale">−' .
            e(rtrim(rtrim(number_format($discount, 2, ".", ""), "0"), ".")) .
            "%</span>";
    }
    return $label;
}
function productTiles(array $items): void
{
    echo '<div class="tile-grid pc-grid">';
    foreach ($items as $r) {
        echo '<article class="tile"><a href="' . e(offerUrl($r)) . '">';
        picture(["image" => $r["images"][0] ?? "", "alt" => $r["title"]], "tile-image");
        echo "<h3>" .
            e($r["title"]) .
            "</h3></a><p>" .
            productMoney($r) .
            "</p><small>" .
            e(PRODUCT_STOCK[$r["stock"]]) .
            " · " .
            e($r["sku"]) .
            (!empty($r["variants"]) ? " · Вариантов: " . (1 + count($r["variants"])) : "") .
            "</small></article>";
    }
    echo "</div>";
}
function productSections(array $d, ?array $p = null): void
{
    $items = [];
    foreach ($d["pages"] as $page) {
        if (isset($page["published"]["showcase"]["sku"])) {
            $items[] = $page["published"]["showcase"];
        }
    }
    if (!$p) {
        foreach (PRODUCT_SETS as $key => $title) {
            $selected =
                $key === "sale"
                    ? catalogMatches($items, ["sale" => "1"])
                    : array_filter($items, fn($r) => $r[$key] ?? false);
            if (!$selected) {
                continue;
            }
            echo '<section class="section"><h2>' . e($title) . "</h2>";
            productTiles(array_slice($selected, 0, 6));
            echo '<a class="more" href="/products">В каталог →</a></section>';
        }
        return;
    }
    $r = $p["showcase"];
    echo '<section class="section pc-page"><h1>' . e($r["title"]) . "</h1>";
    if (isset($r["sku"])) {
        $base = $r;
        $sku = s($_GET["variant"] ?? "");
        if ($sku !== "") {
            foreach ($base["variants"] ?? [] as $variant) {
                if ($variant["sku"] === $sku) {
                    $r = selectedOffer($base, $variant);
                }
            }
            if (!isset($r["label"])) {
                echo "<p>Вариант недоступен. Выберите другой вариант в каталоге.</p></section>";
                return;
            }
        }
        echo '<div class="pc-detail"><div>';
        foreach ($r["images"] as $i => $img) {
            echo '<a href="' . e($img) . '">';
            picture(["image" => $img, "alt" => $r["title"]], "pc-photo", $i === 0);
            echo "</a>";
        }
        echo "</div><div>";
        if (!empty($base["variants"])) {
            echo '<nav class="pc-links" aria-label="Варианты товара">';
            foreach (offers($base) as $o) {
                echo '<a href="' .
                    e(offerUrl($o)) .
                    '"' .
                    ($o["sku"] === $r["sku"] ? ' aria-current="true"' : "") .
                    ">" .
                    e($o["label"] ?? "Основной") .
                    "</a>";
            }
            echo "</nav>";
        }
        echo "<small>Артикул · " .
            e($r["sku"]) .
            '</small><p class="pc-money">' .
            productMoney($r) .
            "</p><b>" .
            e(PRODUCT_STOCK[$r["stock"]]) .
            '</b><p class="prose">' .
            e($r["text"]) .
            "</p>";
        if ($r["specs"] !== "") {
            echo "<h2>Характеристики</h2><dl>";
            foreach (explode("\n", $r["specs"]) as $line) {
                [$k, $v] = array_pad(explode(":", $line, 2), 2, "");
                echo "<dt>" . e(trim($k)) . "</dt><dd>" . e(trim($v)) . "</dd>";
            }
            echo "</dl>";
        }
        echo "</div></div></section>";
        renderRequestForm(offerForm($p, $r), $p, $d, false);
        return;
    }
    $group = $r["id"] === PRODUCT_ROOT ? "" : $r["id"];
    $path = "/" . $p["slug"];
    echo '<p class="prose">' . e($r["text"]) . '</p><div class="pc-links">';
    foreach ($d["productGroups"] as $g) {
        if ($g["parent"] === $group) {
            echo '<a href="/products/' . e($g["slug"]) . '">' . e($g["title"]) . "</a>";
        }
    }
    echo "</div>";
    $list = array_filter(
        $items,
        fn($i) => !$group ||
            in_array($path, array_column(productTrail($d["productGroups"], $i["group"]), "path"), true),
    );
    if ($list) {
        $list = renderCatalogFilters($list, $path);
        if (!$list) {
            echo "<p>Ничего не найдено. Измените условия поиска.</p></section>";
            return;
        }
        productTiles($list);
    } else {
        echo "<p>Здесь пока нет опубликованных товаров.</p>";
    }
    echo "</section>";
}

function productFold(string $s): string
{
    static $fold = null;
    $fold ??= array_combine(
        preg_split("//u", "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ", -1, PREG_SPLIT_NO_EMPTY),
        preg_split("//u", "абвгдеежзийклмнопрстуфхцчшщъыьэюя", -1, PREG_SPLIT_NO_EMPTY),
    ) + ["ё" => "е"];
    return strtr(strtolower($s), $fold);
}
function selectedOffer(array $item, array $v): array
{
    return $v + ["title" => $item["title"] . " · " . $v["label"]] + $item;
}
function offers(array $item): Generator
{
    yield $item;
    foreach ($item["variants"] ?? [] as $v) {
        yield selectedOffer($item, $v);
    }
}
function offerUrl(array $o): string
{
    return "/products/" . $o["slug"] . (isset($o["label"]) ? "?variant=" . rawurlencode($o["sku"]) : "");
}
function offerForm(array $page, array $o): array
{
    $b = $page["blocks"][0];
    if (isset($o["label"])) {
        $b["id"] = substr(hash("sha256", j([$b["id"], $o["sku"]])), 0, 16);
        $b["title"] = "Запрос по товару · " . $o["title"] . " · " . $o["sku"];
    }
    return $b;
}
function catalogMatches(array $items, array $f): array
{
    $words = preg_split("/\s+/u", productFold($f["q"] ?? ""), -1, PREG_SPLIT_NO_EMPTY);
    $sort = $f["sort"] ?? "";
    $byPrice = in_array($sort, ["asc", "desc"], true);
    $compare = static function ($a, $b) use ($sort) {
        if ($sort === "title") {
            return strnatcmp(productFold($a["title"]), productFold($b["title"]));
        }
        if ($a["price"] === "" || $b["price"] === "") {
            return ($a["price"] === "") <=> ($b["price"] === "");
        }
        return ($a["price"] <=> $b["price"]) * ($sort === "desc" ? -1 : 1);
    };
    $results = [];
    foreach ($items as $item) {
        $best = null;
        foreach (offers($item) as $o) {
            if (($f["stock"] ?? "") !== "" && $o["stock"] !== $f["stock"]) {
                continue;
            }
            if (!empty($f["sale"]) && $o["old"] === "") {
                continue;
            }
            if (($f["min"] ?? "") !== "" && ($o["price"] === "" || $o["price"] < $f["min"])) {
                continue;
            }
            if (($f["max"] ?? "") !== "" && ($o["price"] === "" || $o["price"] > $f["max"])) {
                continue;
            }
            if ($words) {
                $haystack = productFold(implode(" ", [$o["title"], $o["sku"], $o["specs"], $o["text"]]));
                foreach ($words as $word) {
                    if (!str_contains($haystack, $word)) {
                        continue 2;
                    }
                }
            }
            if (!$best || $compare($o, $best) < 0) {
                $best = $o;
            }
            if (!$byPrice) {
                break;
            }
        }
        if ($best) {
            $results[] = $best;
        }
    }
    if ($sort !== "") {
        usort($results, $compare);
    }
    return $results;
}
function renderCatalogFilters(array $items, string $path): array
{
    $f = [];
    foreach (["q", "stock", "sort", "min", "max", "sale"] as $name) {
        $f[$name] = s($_GET[$name] ?? "", 160);
    }
    $sort = [
        "" => "По умолчанию",
        "asc" => "Сначала дешевле",
        "desc" => "Сначала дороже",
        "title" => "По названию",
    ];
    if (!isset($sort[$f["sort"]])) {
        $f["sort"] = "";
    }
    if (!isset(PRODUCT_STOCK[$f["stock"]])) {
        $f["stock"] = "";
    }
    $f["sale"] = $f["sale"] === "1";
    $invalid = false;
    echo '<form method="get" class="pc-filter" action="' .
        e($path) .
        '"><label>Поиск<input type="search" name="q" placeholder="Название, артикул, характеристики" value="' .
        e($f["q"]) .
        '"></label>';
    foreach (["min" => "Цена от, ₽", "max" => "Цена до, ₽"] as $k => $label) {
        $f[$k] = str_replace(",", ".", $f[$k]);
        if ($f[$k] !== "" && !preg_match('/^[0-9]{1,9}(?:[.][0-9]{1,2})?$/D', $f[$k])) {
            $invalid = true;
        }
        echo "<label>" .
            $label .
            '<input inputmode="decimal" name="' .
            $k .
            '" value="' .
            e($f[$k]) .
            '"></label>';
    }
    foreach (
        ["stock" => ["Наличие", ["" => "Любое"] + PRODUCT_STOCK], "sort" => ["Сортировка", $sort]]
        as $key => [$label, $choices]
    ) {
        echo "<label>" . $label . '<select name="' . $key . '">';
        foreach ($choices as $value => $name) {
            echo '<option value="' .
                $value .
                '"' .
                ($f[$key] === $value ? " selected" : "") .
                ">" .
                $name .
                "</option>";
        }
        echo "</select></label>";
    }
    echo '<label class="pc-check"><input type="checkbox" name="sale" value="1"' .
        ($f["sale"] ? " checked" : "") .
        '> Только со скидкой</label><button type="submit">Применить</button><a href="' .
        e($path) .
        '">Сбросить</a></form>';
    if ($invalid || ($f["min"] !== "" && $f["max"] !== "" && $f["min"] > $f["max"])) {
        echo '<p role="alert">Проверьте диапазон цен. Укажите суммы в рублях с точностью до копейки.</p>';
        return [];
    }
    $result = catalogMatches($items, $f);
    echo '<p class="pc-count">Найдено товаров · ' . count($result) . "</p>";
    return $result;
}
