<?php
declare(strict_types=1);
function blankSite(): array
{
    $legacy = require ROOT . "/legacy-seed.php";
    $settings = $legacy["settings"];
    $settings["name"] = "Сервис бытовой техники";
    $settings["theme"] = "blue";
    $settings["accent"] = "#245cca";
    $settings["baseUrl"] = "";
    $settings["logo"] = "";
    $settings["font"] = "system";
    $settings["radius"] = "rounded";
    $cat = [
        "id" => id(),
        "title" => "Стиральные машины",
        "slug" => "stiralnye-mashiny",
        "description" => "Диагностика и ремонт стиральных машин.",
        "enabled" => true,
    ];
    $pages = [];
    foreach ($legacy["pages"] as $old) {
        $blocks = [];
        foreach ($old["blocks"] as $b) {
            $items = [];
            foreach (preg_split("/\R/u", $b["items"]) ?: [] as $line) {
                if (!$line) {
                    continue;
                }
                $parts = explode("|", $line, 2);
                $items[] = [
                    "title" => $parts[0],
                    "text" => $parts[1] ?? "",
                    "link" => "",
                    "image" => "",
                    "alt" => "",
                ];
            }
            $blocks[] = block($b["type"], $b["title"], $b["text"], $items);
        }
        $catId = in_array($old["slug"], ["uslugi", "neispravnosti", "ceny", "marki"], true) ? $cat["id"] : "";
        $p = page($old["title"], $old["slug"], $catId, $blocks, $old["nav"]);
        $p["seo"] = $old["seo"];
        $p["description"] = $old["description"];
        $pages[] = ["id" => $p["id"], "draft" => $p, "published" => $p, "history" => []];
    }
    $p = page(
        "Ремонт стиральных машин",
        "obzor",
        $cat["id"],
        [
            block(
                "hero",
                "Ремонт стиральных машин",
                "Диагностика и ремонт. Уточните условия обслуживания по телефону.",
            ),
            block("faults", "Распространённые неисправности", "", [
                [
                    "title" => "Не сливает воду",
                    "text" => "Проверка сливной системы",
                    "link" => "/stiralnye-mashiny/neispravnosti",
                    "image" => "",
                    "alt" => "",
                ],
                [
                    "title" => "Не отжимает",
                    "text" => "Диагностика причины",
                    "link" => "/stiralnye-mashiny/neispravnosti",
                    "image" => "",
                    "alt" => "",
                ],
            ]),
            block("price", "Стоимость работ"),
            block("call", "Связаться с мастером"),
        ],
        true,
    );
    $pages[] = ["id" => $p["id"], "draft" => $p, "published" => $p, "history" => []];
    $home = &$pages[0];
    $home["draft"]["blocks"][0]["title"] = "Ремонт бытовой техники";
    $home["draft"]["blocks"][0]["text"] = "Выберите вид техники или уточните условия ремонта по телефону.";
    $home["draft"]["seo"] = "Ремонт бытовой техники";
    $home["draft"]["description"] = "Услуги ремонта бытовой техники.";
    array_splice($home["draft"]["blocks"], 1, 1);
    $home["published"] = $home["draft"];
    unset($home);
    $prices = [];
    foreach (["Диагностика", "Выезд", "Замена сливного насоса", "Замена нагревателя"] as $t) {
        $prices[] = ["id" => id(), "category" => $cat["id"], "title" => $t, "price" => "", "note" => ""];
    }
    foreach ($pages as &$row) {
        foreach ($row["draft"]["blocks"] as &$b) {
            if ($b["type"] === "price") {
                $b["items"] = [];
                $b["priceIds"] = array_column($prices, "id");
            }
        }
        unset($b);
        $row["published"] = $row["draft"];
    }
    unset($row);
    return demoSite([
        "version" => VERSION,
        "settings" => legalDefaults($settings),
        "categories" => [$cat],
        "pages" => $pages,
        "prices" => $prices,
        "templates" => [],
        "media" => [],
        "auth" => null,
        "installToken" => null,
        "rev" => 0,
    ]);
}
function install(string $pass, ?string $token = null, ?array $options = null): void
{
    validateAdminPassword($pass);
    mutate(function ($d) use ($pass, $token, $options) {
        if ($d["auth"]) {
            throw new RuntimeException("CMS уже установлена.");
        }
        if ($token !== null && !validInstallCode($d, trim($token, " \t\n\r"))) {
            throw new RuntimeException("Неверный код установки. Скопируйте последний код целиком и снова введите пароль.");
        }
        if ($options !== null) $d = installProfile($d,$options);
        $d["auth"] = password_hash($pass, PASSWORD_DEFAULT);
        $d["installToken"] = null;
        return $d;
    });
}
// File-manager installation: the operator creates a secret outside the document root.
function fileInstallCode(): string
{
    $p = ROOT . "/storage/install-code.txt";
    if (!is_file($p) || filesize($p) > 128) {
        return "";
    }
    $v = trim((string) file_get_contents($p));
    return preg_match('/^[a-f0-9]{32,64}$/D', $v) ? $v : "";
}
function validInstallCode(array $d, string $token): bool
{
    $file = fileInstallCode();
    return ($d["installToken"] && hash_equals($d["installToken"], hash("sha256", $token))) ||
        ($file !== "" && hash_equals($file, $token));
}
