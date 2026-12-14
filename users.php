<?php
declare(strict_types=1);

const USER_RIGHTS = [
    "drafts" => ["page-save", "preview", "history", "global-save", "template-save"],
    "publish" => [
        "page-publish",
        "global-publish",
        "page-unpublish",
        "page-delete",
        "page-restore",
        "category-publish",
        "template-delete",
    ],
    "seo" => ["seo-save"],
    "media" => ["upload", "media-save", "media-usage"],
    "prices" => ["price-save", "price-delete", "price-audit"],
    "catalog" => [
        "catalog-save",
        "catalog-delete",
        "catalog-page",
        "category-save",
        "category-design",
        "category-seo",
    ],
    "menu" => ["menu-save", "category-menu-save", "category-menu-generate", "category-menu-sync"],
    "requests" => ["requests-list", "requests-count"],
    "process" => ["requests-update"],
    "export" => ["requests-export"],
    "erase" => ["requests-delete"],
    "audit" => ["audit"],
];
const USER_ROLES = [
    "admin" => [
        "drafts",
        "publish",
        "media",
        "prices",
        "catalog",
        "menu",
        "requests",
        "process",
        "erase",
        "audit",
        "seo",
    ],
    "editor" => ["drafts", "media"],
    "seo" => ["seo"],
    "operator" => ["requests", "process"],
];
function actorName(): string
{
    return $GLOBALS["loginActor"] ?? ($_SESSION["user"] ?? "owner");
}
function &actorCredentials(array &$d): array
{
    $name = actorName();
    if ($name === "owner") {
        return $d;
    }
    if (empty($d["staff"][$name]["auth"]) || !empty($d["staff"][$name]["blocked"])) {
        throw new RuntimeException("Учётная запись недоступна.");
    }
    return $d["staff"][$name];
}
function authFingerprint(array $d): string
{
    if (actorName() === "owner") {
        return ownerFingerprint($d);
    }
    return staffFingerprint($d, actorName());
}
function staffFingerprint(array $d, string $name): string
{
    $u = $d["staff"][$name] ?? null;
    if (empty($u["auth"]) || !empty($u["blocked"])) {
        return "";
    }
    return hash("sha256", $name . ":" . ownerFingerprint($u));
}
function accountInfo(array $d): array
{
    $name = actorName();
    if ($name === "owner") {
        return ["login" => $name, "role" => "owner", "rights" => array_keys(USER_RIGHTS)];
    }
    $u = actorCredentials($d);
    return ["login" => $name, "role" => $u["role"], "rights" => $u["rights"]];
}
function userAllows(array $d, string $action): bool
{
    if (!moduleActionAllowed($d,$action)) return false;
    if (actorName() === "owner") {
        return true;
    }
    if (
        in_array(
            $action,
            [
                "state",
                "factor-status",
                "factor-start",
                "factor-enable",
                "factor-disable",
                "session-status",
                "session-revoke",
                "password-change",
                "step-confirm",
                "trusted-start",
                "trusted-stop",
            ],
            true,
        )
    ) {
        return true;
    }
    foreach (accountInfo($d)["rights"] as $right) {
        if (in_array($action, USER_RIGHTS[$right] ?? [], true)) {
            return true;
        }
    }
    return false;
}
function staffList(): array
{
    $d = readActiveSite();
    $list = [];
    foreach ($d["staff"] ?? [] as $name => $u) {
        $list[$name] = [
            "login" => $name,
            "role" => $u["role"],
            "rights" => $u["rights"],
            "blocked" => $u["blocked"],
            "factor" => !empty($u["twoFactor"]["secret"]),
            "revision" => $u["authEpoch"],
            "sessions" => [],
        ];
    }
    registry(function (&$rows, $p) use (&$list, $d) {
        foreach ($rows as $id => $row) {
            $name = $row["user"] ?? "owner";
            if (
                isset($list[$name]) &&
                !$list[$name]["blocked"] &&
                hash_equals($row["fingerprint"], staffFingerprint($d, $name))
            ) {
                $list[$name]["sessions"][] = ["id" => $id, "seen" => $row["seen"]];
            }
        }
    });
    return ["users" => array_values($list), "roles" => USER_ROLES];
}
function saveStaff(array $a): array
{
    $name = $a["login"] ?? null;
    $role = $a["role"] ?? null;
    $password = $a["password"] ?? "";
    $rights = $a["rights"] ?? null;
    if (
        !is_string($name) ||
        !preg_match('/^[a-z][a-z0-9_-]{2,31}$/D', $name) ||
        in_array($name, ["owner", "guest", "system"], true)
    ) {
        throw new RuntimeException(
            "Логин занят или недопустим. Используйте 3–32 символа, начиная с латинской буквы.",
        );
    }
    if (
        !is_string($role) ||
        !isset(USER_ROLES[$role]) ||
        !is_bool($a["blocked"] ?? null) ||
        !is_string($password)
    ) {
        throw new RuntimeException("Проверьте данные пользователя.");
    }
    $rights ??= USER_ROLES[$role];
    if (!is_array($rights) || !array_is_list($rights) || count($rights) > count(USER_RIGHTS)) {
        throw new RuntimeException("Проверьте права.");
    }
    foreach ($rights as $right) {
        if (!is_string($right) || !isset(USER_RIGHTS[$right])) {
            throw new RuntimeException("Неизвестное право.");
        }
    }
    foreach (
        [
            "publish" => "drafts",
            "catalog" => "drafts",
            "erase" => "requests",
            "process" => "requests",
            "export" => "requests",
        ]
        as $key => $required
    ) {
        if (in_array($key, $rights, true) && !in_array($required, $rights, true)) {
            throw new RuntimeException(
                "Для публикации и каталога нужны черновики, для обработки, экспорта и удаления заявок — просмотр.",
            );
        }
    }
    mutate(function ($d) use ($a, $name, $role, $rights, $password) {
        if (actorName() !== "owner" || !validAdminSession($d)) {
            throw new RuntimeException("Войдите заново.");
        }
        assertStepAtWrite("users-save");
        $u = $d["staff"][$name] ?? [];
        if (($a["revision"] ?? null) !== ($u["authEpoch"] ?? null)) {
            throw new RuntimeException("Логин занят или данные изменились. Обновите список.");
        }
        if (!$u && count($d["staff"] ?? []) >= 100) {
            throw new RuntimeException("Лимит 100 сотрудников.");
        }
        if (!$u || $password !== "") {
            validateAdminPassword($password);
            $u["auth"] = password_hash($password, PASSWORD_DEFAULT);
        }
        if (($a["resetFactor"] ?? false) === true) {
            $u["twoFactor"] = null;
        }
        $d["staff"][$name] = array_replace($u, [
            "role" => $role,
            "rights" => array_values(array_unique($rights)),
            "blocked" => $a["blocked"],
            "authEpoch" => bin2hex(random_bytes(16)),
        ]);
        return $d;
    }, []);
    auditEvent("users-save", $name);
    return staffList();
}

function accountAttemptFile(string $purpose): string
{
    $suffix = actorName() === "owner" ? "" : "-" . hash("sha256", actorName());
    return ROOT . "/storage/" . $purpose . $suffix . ".lock";
}
