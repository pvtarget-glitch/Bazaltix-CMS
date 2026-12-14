<?php
declare(strict_types=1);
// Confirm an exact operation, not a general privileged window. A fresh proof is required for every grant.
const STEP_PRICE_ACTIONS = [
    "price-save",
    "price-delete",
    "page-save",
    "page-publish",
    "page-delete",
    "page-unpublish",
    "page-restore",
    "global-save",
    "global-publish",
    "category-publish",
    "kit-install",
    "category-save",
    "catalog-page",
    "restore",
];
const STEP_SENSITIVE_ACTIONS = [
    "seo-save",
    "settings",
    "restore",
    "backup",
    "backup-check",
    "page-delete",
    "page-purge",
    "page-restore",
    "page-unpublish",
    "category-delete",
    "category-publish",
    "requests-list",
    "requests-update",
    "requests-delete",
    "requests-purge",
    "password-change",
    "menu-save",
    "category-menu-save",
    "redirect-delete",
    "redirect-add",
    "category-seo",
    "category-design",
    "category-menu-generate",
    "category-menu-sync",
    "catalog-save",
    "catalog-delete",
    "theme-save",
    "theme-import",
    "theme-delete",
    "template-save",
    "template-delete",
    "media-save",
    "library-install",
    "upload",
];
const STEP_ALWAYS_ACTIONS = [
    "media-clean", "update-install", "update-rollback",
    "extension-change",
    "industry-add", "modules-save",
    "products-save", "products-export", "analytics-control",
    "users-save",
    "session-revoke",
    "session-revoke-all",
    "security-policy",
    "notifications-save",
    "notifications-test",
    "notifications-dispatch",
    "emergency-lock",
    "trusted-start",
];
const STEP_FIXED_ACTIONS = [
    "requests-export",
    "restore",
    "page-purge",
    "category-delete",
    "requests-purge",
    "password-change",
];
const STEP_PUBLISH_ACTIONS = [
    "page-publish",
    "global-publish",
    "category-publish",
    "page-unpublish",
    "page-delete",
];
const STEP_EDIT_ACTIONS = [
    "seo-save",
    "page-save",
    "global-save",
    "category-save",
    "catalog-page",
    "catalog-save",
    "menu-save",
    "category-menu-save",
    "category-menu-generate",
    "category-menu-sync",
    "category-seo",
    "category-design",
    "theme-save",
    "theme-import",
    "template-save",
    "media-save",
    "library-install",
    "upload",
];
const STEP_EXTRA_ACTIONS = [
    "settings",
    "page-delete",
    "page-restore",
    "redirect-delete",
    "redirect-add",
    "catalog-delete",
    "theme-delete",
    "template-delete",
    "backup",
    "backup-check",
];
const STEP_REQUEST_ACTIONS = ["requests-list", "requests-update", "requests-delete"];
// Only these ordinary content operations may use a bounded editing window.
const TRUST_ACTIONS = [
    "price-save",
    "price-delete",
    "kit-install",
    "page-publish",
    "global-publish",
    "category-publish",
    "page-save",
    "global-save",
    "category-save",
    "catalog-page",
    "catalog-save",
    "menu-save",
    "category-menu-save",
    "category-menu-generate",
    "category-menu-sync",
    "category-seo",
    "category-design",
    "theme-save",
    "theme-import",
    "template-save",
    "media-save",
    "library-install",
    "upload",
    "settings",
];
const STEP_CONTACT_KEYS = [
    "telegramContact",
    "whatsappContact",
    "phone",
    "provider",
    "status",
    "inn",
    "registration",
    "address",
    "city",
    "hours",
    "ownerEmail",
    "privacyEmail",
    "baseUrl",
    "terms",
    "privacy",
    "consentText",
    "formsEnabled",
    "formsReview",
    "logRetention",
    "retentionDays",
    "live",
];
function contactSettingsChanged(array $before, array $after): bool
{
    foreach (STEP_CONTACT_KEYS as $k) {
        if (($before[$k] ?? null) !== ($after[$k] ?? null)) {
            return true;
        }
    }
    return false;
}
function stepActionKnown(string $action): bool
{
    return in_array(
        $action,
        array_merge(STEP_PRICE_ACTIONS, STEP_SENSITIVE_ACTIONS, STEP_ALWAYS_ACTIONS, STEP_FIXED_ACTIONS),
        true,
    );
}
// Returns exact (one-use), window (eligible for trusted editing), or none.
function stepMode(string $action, array $p, bool $contact = false): string
{
    if ($action === "requests-export" || in_array($action, STEP_ALWAYS_ACTIONS, true)) {
        return "exact";
    }
    if (!isset($p["profile"])) {
        return ($p["protectPrices"] && in_array($action, STEP_PRICE_ACTIONS, true)) ||
            ($p["protectSensitive"] && in_array($action, STEP_SENSITIVE_ACTIONS, true))
            ? "exact"
            : "none";
    }
    if (in_array($action, STEP_FIXED_ACTIONS, true) || ($action === "settings" && $contact)) {
        return "exact";
    }
    $required =
        ($p["protectPrices"] && in_array($action, ["price-save", "price-delete", "kit-install"], true)) ||
        ($p["protectPublish"] && in_array($action, STEP_PUBLISH_ACTIONS, true)) ||
        ($p["protectEditing"] && in_array($action, STEP_EDIT_ACTIONS, true)) ||
        ($p["protectSensitive"] && in_array($action, STEP_EXTRA_ACTIONS, true)) ||
        ($p["protectRequests"] && in_array($action, STEP_REQUEST_ACTIONS, true));
    return !$required ? "none" : (in_array($action, TRUST_ACTIONS, true) ? "window" : "exact");
}
function stepRequired(string $action, bool $contact = false): bool
{
    return stepMode($action, sessionPolicy(), $contact) !== "none";
}
function trustDeadline(array $row, array $p): int
{
    $until = $row["trustedUntil"] ?? 0;
    if (
        !isset($p["profile"]) ||
        !is_int($until) ||
        $until <= time() ||
        !isset($row["started"], $row["seen"])
    ) {
        return 0;
    }
    return max(0, min($until, $row["started"] + $p["absolute"] * 3600));
}
function trustedAllows(string $action, bool $contact = false): bool
{
    if (adminLocked() || !isset($_SESSION["handle"], $_SESSION["authFingerprint"])) {
        return false;
    }
    return registry(function (&$rows, $p) use ($action, $contact) {
        $row = $rows[$_SESSION["handle"]] ?? null;
        return stepMode($action, $p, $contact) === "window" &&
            $row &&
            sessionRowMatches($row, $_SESSION["authFingerprint"]) &&
            trustDeadline($row, $p) > time();
    });
}
function stepBinding(string $action): string
{
    if ($action === "update-install") return updateUploadDigest();
    if ($action === "upload") {
        $f = $_FILES["image"] ?? null;
        $folder = $_POST["folder"] ?? "";
        if (
            !is_array($f) ||
            ($f["error"] ?? null) !== UPLOAD_ERR_OK ||
            !is_uploaded_file($f["tmp_name"]) ||
            $f["size"] > 5_000_000 ||
            !is_string($folder) ||
            strlen($folder) > 4096
        ) {
            throw new RuntimeException("Выберите допустимое изображение.");
        }
        return hash("sha256", j([hash_file("sha256", $f["tmp_name"]), $f["name"], $folder]));
    }
    if (in_array($action, ["restore", "backup-check"], true)) {
        $f = $_FILES["backup"] ?? null;
        if (
            !is_array($f) ||
            ($f["error"] ?? null) !== UPLOAD_ERR_OK ||
            !is_uploaded_file($f["tmp_name"]) ||
            $f["size"] > 64 * 1024 * 1024
        ) {
            throw new RuntimeException("Выберите допустимый ZIP.");
        }
        return hash_file("sha256", $f["tmp_name"]);
    }
    $raw = file_get_contents("php://input", false, null, 0, 2_000_001);
    if ($raw === false || strlen($raw) > 2_000_000) {
        throw new RuntimeException("Слишком большой запрос.");
    }
    return hash("sha256", $raw);
}
function issueStepGrant(array $a): array
{
    $action = $a["action"] ?? null;
    $binding = $a["binding"] ?? null;
    $password = $a["password"] ?? null;
    $code = $a["code"] ?? "";
    if (
        !is_string($action) ||
        !stepActionKnown($action) ||
        !userAllows(readActiveSite(), $action) ||
        !is_string($binding) ||
        !preg_match('/^[a-f0-9]{64}$/D', $binding) ||
        !is_string($password) ||
        strlen($password) > 72 ||
        str_contains($password, "\0") ||
        !is_string($code) ||
        strlen($code) > 32
    ) {
        throw new RuntimeException("Проверьте поля подтверждения.");
    }
    unset($_SESSION["stepGrant"]);
    try {
        factorThrottle(function () use ($password, $code) {
            mutate(function ($d) use ($password, $code) {
                if (
                    !validAdminSession($d) ||
                    !password_verify($password, actorCredentials($d)["auth"]) ||
                    (secondFactorEnabled($d) && !factorCode($d, $code))
                ) {
                    throw new RuntimeException("Неверные данные подтверждения или код уже использован.");
                }
                return $d;
            }, []);
        });
    } catch (RuntimeException $e) {
        auditEvent("stepup-failed");
        throw $e;
    }
    $token = bin2hex(random_bytes(32));
    $_SESSION["stepGrant"] = [
        "hash" => hash("sha256", $token),
        "action" => $action,
        "binding" => $binding,
        "until" => time() + 90,
    ];
    return ["grant" => $token];
}
function consumeStepGrant(string $action, string $binding): bool
{
    $g = $_SESSION["stepGrant"] ?? null;
    $token = $_SERVER["HTTP_X_STEP_UP"] ?? "";
    if (
        !is_array($g) ||
        !is_string($token) ||
        !preg_match('/^[a-f0-9]{64}$/D', $token) ||
        ($g["until"] ?? 0) <= time() ||
        ($g["action"] ?? "") !== $action ||
        !hash_equals($g["binding"], $binding) ||
        !hash_equals($g["hash"], hash("sha256", $token))
    ) {
        return false;
    }
    unset($_SESSION["stepGrant"]);
    $GLOBALS["confirmedStepAction"] = $action;
    return true;
}
function assertStepAtWrite(string $action, bool $contact = false): void
{
    if (
        stepRequired($action, $contact) &&
        ($GLOBALS["confirmedStepAction"] ?? null) !== $action &&
        !trustedAllows($action, $contact)
    ) {
        throw new RuntimeException("Настройки защиты изменились. Повторите операцию с подтверждением.");
    }
}
