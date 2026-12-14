<?php
function hostingDiagnostics(array $d): array
{
    $checks = [
        ["PHP 8.2+", version_compare(PHP_VERSION, "8.2.0", ">="), PHP_VERSION],
        ["PDO SQLite", in_array("sqlite", PDO::getAvailableDrivers(), true), "Основное хранилище"],
        ["SQLite активна", db() !== null, "JSON допустим только локально"],
        [
            "GD / WebP",
            function_exists("imagewebp") && function_exists("imagecreatefromstring"),
            "Обработка изображений",
        ],
        ["ZipArchive", class_exists("ZipArchive"), "Резервные копии"],
        ["Fileinfo", class_exists("finfo"), "Проверка изображений"],
        ["Запись в storage", is_writable(ROOT . "/storage"), "База и резервные копии"],
        ["Запись в uploads", is_writable(ROOT . "/public/uploads"), "Медиатека"],
        ["HTTPS", isHttps(), "На хостинге обязателен; за обратным прокси проверяется конфигурация"],
        [
            "Корень сайта public",
            realpath($_SERVER["DOCUMENT_ROOT"] ?? "") === realpath(ROOT . "/public"),
            "Хранилище вне document root",
        ],
        ["Контакты и реквизиты", ready($d["settings"]), "Проверка заполнения, не юридическая экспертиза"],
        ["Адрес сайта для SEO", baseUrl($d["settings"]["baseUrl"]) !== "", "Для Sitemap и canonical"],
        [
            "Демо-данные проверены",
            !$d["demoContent"] || $d["settings"]["demoReview"] === "ПРОВЕРЕНО",
            "Подтверждение администратора",
        ],
    ];
    $checks[] = [
        "Двухфакторная авторизация",
        secondFactorEnabled($d),
        secondFactorEnabled($d)
            ? "Включена; резервных кодов: " . count($d["twoFactor"]["recovery"] ?? [])
            : "Необязательно, рекомендуется на хостинге",
    ];
    $checks[] = [
        "Режим вывода ошибок",
        !filter_var(ini_get("display_errors"), FILTER_VALIDATE_BOOLEAN),
        "Подробности не должны передаваться посетителям",
    ];
    $checks[] = [
        "Защита файлов учётной записи",
        !is_link(ROOT . "/storage") &&
        (!is_file(ROOT . "/storage/site.sqlite") || (fileperms(ROOT . "/storage/site.sqlite") & 0077) === 0),
        "SQLite: доступ только владельцу процесса (0600)",
    ];
    return [
        "performance" => cacheReport(),
        "images" => imageOverview($d["media"]),
        "checks" => array_map(fn($r) => ["title" => $r[0], "ok" => $r[1], "detail" => $r[2]], $checks),
        "drafts" => count(array_filter($d["pages"], fn($r) => !$r["published"])),
        "hiddenMenus" => count(array_filter($d["categoryMenus"], fn($m) => !$m["root"]["enabled"])),
        "issues" => contentDiagnostics($d),
    ];
}
