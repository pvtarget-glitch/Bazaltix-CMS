<?php
declare(strict_types=1);
require_once __DIR__ . "/sheets.php";

function batchImport(array $c, array $a): array
{
    $map = $a["map"] ?? [];
    $rows = $a["rows"] ?? [];
    if (
        !is_array($map) ||
        !array_is_list($map) ||
        count($map) > 24 ||
        !is_array($rows) ||
        !array_is_list($rows) ||
        !$rows ||
        count($rows) > 1500
    ) {
        throw new RuntimeException("Проверьте размер таблицы.");
    }
    $keys = [];
    foreach ($map as $k) {
        if ($k === "") {
            continue;
        }
        if (!is_string($k) || !isset(SHEET_FIELDS[$k]) || isset($keys[$k])) {
            throw new RuntimeException("Каждое поле можно сопоставить только один раз.");
        }
        $keys[$k] = true;
    }
    if (!isset($keys["sku"]) || count($keys) < 2) {
        throw new RuntimeException("Выберите артикул и хотя бы одно поле для изменения.");
    }
    $groups = array_column($c["groups"], "id", "slug");
    $models = [];
    $variants = [];
    foreach ($c["items"] as $i => $item) {
        $models[strtoupper($item["sku"])] = $i;
        foreach ($item["variants"] ?? [] as $j => $v) {
            $variants[strtoupper($v["sku"])] = [$i, $j];
        }
    }
    $seen = [];
    $pending = [];
    foreach ($rows as $n => $cells) {
        $line = $n + 2;
        if (!is_array($cells) || !array_is_list($cells) || count($cells) > count($map)) {
            throw new RuntimeException("Проверьте запись $line.");
        }
        $r = [];
        foreach ($cells as $i => $v) {
            $k = $map[$i];
            if ($k === "") {
                continue;
            }
            if (!is_string($v) || str_contains($v, "\0")) {
                throw new RuntimeException("Ошибка ячейки в записи $line.");
            }
            $v = trim($v);
            if ($v === "") {
                continue;
            }
            $limit =
                [
                    "title" => 180,
                    "label" => 100,
                    "seo" => 240,
                    "description" => 500,
                    "specs" => 2000,
                    "text" => 4000,
                    "sku" => 48,
                    "slug" => 80,
                ][$k] ?? 100;
            if (strlen($v) > $limit) {
                throw new RuntimeException(
                    "Запись $line, поле " . SHEET_FIELDS[$k] . " длиннее $limit байт.",
                );
            }
            $r[$k] = $v;
        }
        $key = strtoupper($r["sku"] ?? "");
        if (!preg_match('/^[A-Z0-9][A-Z0-9._-]{0,47}$/D', $key)) {
            throw new RuntimeException("Проверьте артикул в записи $line.");
        }
        if (isset($seen[$key])) {
            throw new RuntimeException("Повтор артикула $key в записях {$seen[$key]} и $line.");
        }
        $seen[$key] = $line;
        foreach (["price", "old"] as $k) {
            if (isset($r[$k])) {
                if(!preg_match('/^(?:[0-9]+|[0-9]{1,3}(?:[ \x{00a0}\x{202f}][0-9]{3})+)(?:[.,][0-9]{1,2})?$/uD',$r[$k])){
                    throw new RuntimeException("Запись $line, артикул $key. Проверьте цену.");
                }
                $r[$k] = str_replace([" ", "\u{a0}", "\u{202f}", ","], ["", "", "", "."], $r[$k]);
            }
        }
        if (isset($r["stock"])) {
            $stock = productFold($r["stock"]);
            $r["stock"] = array_search($stock, array_map("productFold", PRODUCT_STOCK), true) ?: $stock;
        }
        foreach (["published", "popular", "new"] as $k) {
            if (isset($r[$k])) {
                $r[$k] = match (productFold($r[$k])) {
                    "да", "1", "true" => true,
                    "нет", "0", "false" => false,
                    default => throw new RuntimeException("Запись $line. Укажите Да или Нет."),
                };
            }
        }
        if (isset($r["group"])) {
            $r["group"] =
                $groups[$r["group"]] ??
                throw new RuntimeException("Запись $line. Укажите адрес существующей категории.");
        }
        if (isset($r["parent"]) || isset($variants[$key])) {
            if (
                isset($models[$key]) ||
                array_diff(array_keys($r), ["sku", "parent", "price", "old", "stock", "label"])
            ) {
                throw new RuntimeException("Проверьте поля варианта $key.");
            }
            $pending[$key] = $r;
            continue;
        }
        if (isset($r["label"])) {
            throw new RuntimeException("Для варианта $key укажите артикул модели.");
        }
        if (isset($models[$key])) {
            $i = $models[$key];
            unset($r["sku"]);
            $c["items"][$i] = $r + $c["items"][$i];
        } else {
            if (!isset($r["title"])) {
                throw new RuntimeException("Для нового товара $key нужно название.");
            }
            $models[$key] = count($c["items"]);
            $c["items"][] = $r + [
                "id" => id(),
                "stock" => "order",
                "slug" => "sku-" . strtolower(trim(preg_replace("/[^A-Z0-9]+/", "-", $key), "-")),
            ];
        }
    }
    foreach ($pending as $key => $v) {
        $i = isset($v["parent"]) ? $models[strtoupper($v["parent"])] ?? null : $variants[$key][0] ?? null;
        if ($i === null || ($variants[$key][0] ?? $i) !== $i) {
            throw new RuntimeException("Проверьте модель для варианта $key.");
        }
        unset($v["parent"]);
        if (isset($variants[$key])) {
            $j = $variants[$key][1];
            unset($v["sku"]);
            $c["items"][$i]["variants"][$j] = $v + $c["items"][$i]["variants"][$j];
        } else {
            $c["items"][$i]["variants"][] = $v + ["stock" => "order"];
        }
    }
    return $c;
}
function batchEdit(array $c, array $a): array
{
    $ids = $a["ids"] ?? [];
    if (!is_array($ids) || !$ids || count($ids) > 500 || array_diff($ids, array_column($c["items"], "id"))) {
        throw new RuntimeException("Выберите товары.");
    }
    $fields = $a["fields"] ?? [];
    if (!is_array($fields)) {
        throw new RuntimeException("Выберите поля.");
    }
    $pct = $fields["percent"] ?? "";
    if (!is_string($pct) || ($pct !== "" && !preg_match('/^[+-]?\d{1,3}([.,]\d{1,2})?$/D', $pct))) {
        throw new RuntimeException("Укажите процент от −100 до 999.");
    }
    $pct = (float) str_replace(",", ".", $pct);
    if ($pct < -100 || $pct > 999) {
        throw new RuntimeException("Укажите процент от −100 до 999.");
    }
    $edit = static function (&$v) use ($fields, $pct) {
        if ($pct && $v["price"] !== "") {
            $v["price"] = rtrim(
                rtrim(number_format((float) $v["price"] * (1 + $pct / 100), 2, ".", ""), "0"),
                ".",
            );
        }
        if (!empty($fields["stock"])) {
            $v["stock"] = $fields["stock"];
        }
        if (($fields["clearOld"] ?? false) === true) {
            $v["old"] = "";
        }
    };
    foreach ($c["items"] as &$item) {
        if (!in_array($item["id"], $ids, true)) {
            continue;
        }
        foreach (["published", "popular", "new"] as $k) {
            if (is_bool($fields[$k] ?? null)) {
                $item[$k] = $fields[$k];
            }
        }
        if (isset($fields["group"])) {
            $item["group"] = $fields["group"];
        }
        $edit($item);
        if (($fields["variants"] ?? false) === true) {
            foreach (array_keys($item["variants"] ?? []) as $i) {
                $edit($item["variants"][$i]);
            };
        }
    }
    return $c;
}
function batchPlan(array $d, array $a): array
{
    $before = productData($d);
    if (($a["revision"] ?? null) !== productReport($d)["revision"]) {
        throw new PageConflict("Витрина изменилась. Обновите список и повторите проверку.");
    }
    $next = match ($a["mode"] ?? "") {
        "import" => batchImport($before, $a),
        "edit" => batchEdit($before, $a),
        "undo" => $d["productUndo"] ?? throw new RuntimeException("Нет доступного отката."),
        default => throw new RuntimeException("Проверьте действие."),
    };
    $next = productClean($next, $d);
    $old = [];
    $changes = [];
    $headers = array_values(SHEET_FIELDS);
    foreach (sheetRows($before) as $i => $row) {
        if ($i) {
            $old[$row[0]] = $row;
        }
    }
    foreach (sheetRows($next) as $i => $row) {
        if (!$i) {
            continue;
        }
        $sku = $row[0];
        $prev = $old[$sku] ?? null;
        unset($old[$sku]);
        $diff = [];
        foreach ($row as $k => $value) {
            if ($value !== ($prev[$k] ?? "")) {
                $diff[] = [$headers[$k], $prev[$k] ?? "", $value];
            }
        }
        if ($diff) {
            $changes[] = [$sku, $prev ? "Изменить" : "Добавить", $diff];
        }
    }
    foreach ($old as $row) {
        $changes[] = [$row[0], "Убрать", []];
    }
    $preview = ["changes" => $changes, "token" => hash("sha256", j([$a["revision"], $a["mode"], $changes]))];
    return [$next, $preview];
}
function batchApply(array $a): array
{
    $site = mutate(function ($d) use ($a) {
        if (actorName() !== "owner" || !validAdminSession($d)) {
            throw new RuntimeException("Войдите как владелец.");
        }
        assertStepAtWrite("products-save");
        [$next, $preview] = batchPlan($d, $a);
        if (!$preview["changes"] || ($a["token"] ?? "") !== $preview["token"]) {
            throw new PageConflict("Повторите предпросмотр изменений.");
        }
        if ($a["mode"] === "undo") {
            unset($d["productUndo"]);
        } else {
            $d["productUndo"] = productData($d);
        }
        $d["products"] = $next;
        return $d;
    }, []);
    auditEvent("products-" . $a["mode"]);
    return productReport($site);
}
