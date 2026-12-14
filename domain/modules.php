<?php
declare(strict_types=1);

const SITE_MODULES = [
    "products" => "Товары и витрина",
    "prices" => "Прайс-листы",
    "catalog" => "Справочники",
    "requests" => "Заявки и CRM",
    "analytics" => "Аналитика",
    "reviews" => "Отзывы",
    "gallery" => "Фотогалереи",
    "team" => "Команда",
    "kits" => "Комплекты бытовой техники",
];
const SITE_PROFILES = [
    "service" => ["Услуги", ["prices", "catalog", "requests", "analytics", "reviews", "gallery", "team"]],
    "showcase" => ["Товарная витрина", ["products", "requests", "analytics", "gallery", "reviews"]],
    "company" => ["Корпоративный сайт", ["team", "gallery", "requests", "analytics"]],
    "portfolio" => ["Портфолио", ["gallery", "reviews", "requests", "analytics"]],
    "landing" => ["Лендинг", ["requests", "analytics", "reviews"]],
    "mixed" => [
        "Услуги и товары",
        ["prices", "catalog", "products", "requests", "analytics", "reviews", "gallery", "team"],
    ],
    "custom" => ["Индивидуальный", []],
];
const SITE_THEMES = [
    "blue" => ["Синий", "#245cca"],
    "green" => ["Зелёный", "#126457"],
    "orange" => ["Терракотовый", "#b44717"],
];
const SITE_BLOCK_MODULE = [
    "price" => "prices",
    "reviews" => "reviews",
    "team" => "team",
    "gallery" => "gallery",
    "form" => "requests",
];

function siteConfiguration(array $d): array
{
    return $d["siteConfig"] ?? ["profile" => "custom", "modules" => array_keys(SITE_MODULES)];
}
function moduleOn(array $d, string $key): bool
{
    return !isset($d["siteConfig"]) || in_array($key, $d["siteConfig"]["modules"], true);
}
function cleanConfiguration(array $config): array
{
    $profile = $config["profile"] ?? "";
    if (!is_string($profile) || !isset(SITE_PROFILES[$profile])) {
        throw new RuntimeException("Выберите тип сайта.");
    }
    $keys = $config["modules"] ?? null;
    if (!is_array($keys) || !array_is_list($keys) || count($keys) > count(SITE_MODULES)) {
        throw new RuntimeException("Проверьте список модулей.");
    }
    foreach ($keys as $key) {
        if (!is_string($key) || !isset(SITE_MODULES[$key])) {
            throw new RuntimeException("Неизвестный модуль.");
        }
    }
    return [
        "profile" => $profile,
        "modules" => array_values(array_intersect(array_keys(SITE_MODULES), $keys)),
    ];
}
function moduleActionAllowed(array $d, string $action): bool
{
    if (!isset($d["siteConfig"])) {
        return true;
    }
    foreach (
        [
            "products-" => "products",
            "analytics-" => "analytics",
            "price-" => "prices",
            "catalog-" => "catalog",
            "requests-" => "requests",
            "kit-" => "kits",
        ]
        as $prefix => $key
    ) {
        if (str_starts_with($action, $prefix)) {
            return moduleOn($d, $key);
        }
    }
    return true;
}
function starterPages(array &$d, string $profile): int
{
    $count = 0;
    $packs = [
        "service" => [
            ["services", "Услуги", "cards"],
            ["pricing", "Стоимость", "price"],
            ["reviews", "Отзывы", "reviews"],
        ],
        "showcase" => [["delivery", "Условия получения", "text"], ["contacts", "Контакты", "contacts"]],
        "company" => [
            ["about", "О компании", "text"],
            ["team", "Команда", "team"],
            ["projects", "Проекты", "cards"],
            ["documents", "Документы", "articles"],
        ],
        "portfolio" => [
            ["works", "Портфолио", "gallery"],
            ["projects", "Проекты", "cards"],
            ["about", "Обо мне", "text"],
        ],
        "landing" => [["offer", "Предложение", "hero"]],
        "mixed" => [
            ["services", "Услуги", "cards"],
            ["pricing", "Стоимость", "price"],
            ["contacts", "Контакты", "contacts"],
        ],
        "custom" => [],
    ];
    $used = [];
    foreach ($d["pages"] as $row) {
        foreach (["draft", "published"] as $k) {
            if (isset($row[$k])) {
                $used[pagePath($row[$k], $d)] = true;
            }
        }
    }
    foreach ($d["categories"] as $cat) {
        $used["/" . $cat["slug"]] = true;
    }
    foreach ($packs[$profile] as [$slug, $title, $type]) {
        if (isset($used["/" . $slug]) || isset($d["redirects"]["/" . $slug])) {
            continue;
        }
        if (isset(SITE_BLOCK_MODULE[$type]) && !moduleOn($d, SITE_BLOCK_MODULE[$type])) {
            continue;
        }
        if (count($d["pages"]) >= 1500) {
            throw new RuntimeException("Достигнут лимит страниц.");
        }
        $p = page($title, $slug, "", [block($type, $title)], true);
        $p = cleanPage($p, $d, $p["id"]);
        $d["pages"][] = ["id" => $p["id"], "draft" => $p, "published" => null, "history" => []];
        $count++;
    }
    return $count;
}
function installProfile(array $d, array $input): array
{
    $mode = $input["content"] ?? "clean";
    if ($mode === "industry") {
        return applyIndustry($d, s($input["industry"] ?? ""), s($input["name"] ?? "", 180));
    }
    if ($mode === "demo") {
        return $d;
    }
    if (!in_array($mode, ["clean", "starter"], true)) {
        throw new RuntimeException("Проверьте начальное содержимое.");
    }
    $profile = s($input["profile"] ?? "service");
    $d["siteConfig"] = cleanConfiguration([
        "profile" => $profile,
        "modules" => $profile === "custom" ? $input["modules"] ?? [] : SITE_PROFILES[$profile][1] ?? [],
    ]);
    $theme = s($input["theme"] ?? "blue");
    if (!isset(SITE_THEMES[$theme])) {
        throw new RuntimeException("Проверьте оформление.");
    }
    $name = s($input["name"] ?? "", 180) ?: "Мой сайт";
    foreach (
        [
            "pages",
            "categories",
            "categoryMenus",
            "prices",
            "catalog",
            "media",
            "globalBlocks",
            "templates",
            "trash",
            "redirects",
            "designThemes",
        ]
        as $key
    ) {
        $d[$key] = [];
    }
    $d["menu"] = null;
    $d["demoContent"] = false;
    $d["settings"] = array_replace($d["settings"], [
        "name" => $name,
        "headerNote" => "",
        "footerNote" => "",
        "ogImage" => "",
        "theme" => $theme,
        "accent" => SITE_THEMES[$theme][1],
        "live" => false,
        "formsEnabled" => "no",
    ]);
    $home = page($name, "", "", [], false);
    $d["pages"][] = ["id" => $home["id"], "draft" => $home, "published" => $home, "history" => []];
    if ($mode === "starter") {
        starterPages($d, $profile);
    }
    return $d;
}
function moduleRevision(array $d): string
{
    return hash(
        "sha256",
        j([
            $d["siteConfig"] ?? null,
            !empty($d["products"]["enabled"]),
            !empty($d["analyticsEnabled"]),
            $d["settings"]["formsEnabled"],
        ]),
    );
}
function moduleReport(array $d): array
{
    return [
        "current" => siteConfiguration($d),
        "profiles" => SITE_PROFILES,
        "labels" => SITE_MODULES,
        "revision" => moduleRevision($d),
        "liveProducts" => !empty($d["products"]["enabled"]),
        "collect" => !empty($d["analyticsEnabled"]),
        "forms" => $d["settings"]["formsEnabled"] === "yes",
    ];
}
function saveModules(array $input): array
{
    $count = 0;
    $site = mutate(function ($d) use ($input, &$count) {
        if (actorName() !== "owner" || !validAdminSession($d)) {
            throw new RuntimeException("Войдите как владелец.");
        }
        assertStepAtWrite("modules-save");
        if (($input["revision"] ?? null) !== moduleRevision($d)) {
            throw new PageConflict("Настройки сайта изменились. Обновите раздел.");
        }
        $d["siteConfig"] = cleanConfiguration($input);
        if (!moduleOn($d, "requests")) {
            $d["settings"]["formsEnabled"] = "no";
        }
        if (!moduleOn($d, "analytics")) {
            unset($d["analyticsEnabled"]);
        }
        if (($input["drafts"] ?? false) === true) {
            $count = starterPages($d, $d["siteConfig"]["profile"]);
        }
        return $d;
    }, []);
    auditEvent("modules-save");
    return ["added" => $count, "state" => editorState($site)];
}
function installationFields(): void
{
    $selected = static fn($k, $v) => ($_POST[$k] ?? null) === $v ? " selected" : "";
    echo '<fieldset class="setup-group"><legend>1 · Начало работы</legend><label>Содержимое<select name="content">';
    foreach (
        [
            "clean" => "Только главная страница",
            "starter" => "Главная и черновики по профилю",
            "industry" => "Отраслевой шаблон с примерами",
            "demo" => "Демо ремонта техники · 37 страниц",
        ]
        as $value => $label
    ) {
        echo '<option value="' . $value . '"' . $selected("content", $value) . ">" . $label . "</option>";
    }
    echo '</select></label><div id="industry-picker"><label>Отраслевой шаблон<select name="industry">';
    foreach (industries() as $key => $row) {
        echo '<option value="' . $key . '"' . $selected("industry", $key) . ">" . e($row[0]) . "</option>";
    }
    echo '</select></label><a id="industry-preview" target="_blank" rel="noopener" href="/admin?industryPreview=repair">Открыть предпросмотр ↗</a><p>Пример сразу появится на сайте с отключённой индексацией. Замените демонстрационные тексты. Профиль и оформление задаёт шаблон.</p></div><div id="setup-options"><label>Название сайта<input name="name" maxlength="90" value="' .
        e(s($_POST["name"] ?? "", 180)) .
        '" placeholder="Мой сайт"></label><div id="setup-profile"><label>Тип сайта<select name="profile">';
    foreach (SITE_PROFILES as $key => [$title, $modules]) {
        echo '<option value="' .
            $key .
            '"' .
            $selected("profile", $key) .
            ' data-modules="' .
            e(implode(", ", array_map(fn($m) => SITE_MODULES[$m], $modules))) .
            '">' .
            e($title) .
            "</option>";
    }
    echo '</select></label><p class="muted" id="setup-summary" aria-live="polite"></p><details id="setup-custom"><summary>Модули индивидуального профиля</summary>';
    foreach (SITE_MODULES as $k => $label) {
        $checked =
            is_array($_POST["modules"] ?? null) && in_array($k, $_POST["modules"], true) ? " checked" : "";
        echo '<label class="check"><input type="checkbox" name="modules[]" value="' .
            $k .
            '"' .
            $checked .
            ">" .
            e($label) .
            "</label>";
    }
    echo '</details><label>Оформление<select name="theme">';
    foreach (SITE_THEMES as $key => [$label, $color]) {
        echo '<option value="' . $key . '"' . $selected("theme", $key) . ">" . $label . "</option>";
    }
    echo '</select></label></div></div></fieldset><h2>2 · Доступ владельца</h2><p>Ваш логин — <strong>owner</strong>. Сохраните пароль в менеджере паролей. Допустимо от 12 до 72 байт. Русская буква занимает два байта.</p><script defer src="/assets/setup.js?v=' .
        e(VERSION) .
        '"></script>';
}
