<?php
declare(strict_types=1);
// Server-side registry. Public handles are not authentication credentials.
function adminLocked(): bool
{
    $f = ROOT . "/storage/admin-lock.json";
    return file_exists($f) || is_link($f);
}
// A policy without profile is an explicit legacy configuration from 1.0.5/6.
const POLICY_FLAGS = [
    "protectPrices",
    "protectPublish",
    "protectEditing",
    "protectSensitive",
    "protectRequests",
];
function profileFlags(string $profile): array
{
    return match ($profile) {
        "basic" => array_fill_keys(POLICY_FLAGS, false),
        "balanced" => array_combine(POLICY_FLAGS, [true, true, false, false, true]),
        "strict" => array_fill_keys(POLICY_FLAGS, true),
        default => throw new RuntimeException("Неизвестный профиль безопасности."),
    };
}
function sessionPolicyDefaults(): array
{
    return ["idle" => 30, "absolute" => 12, "profile" => "balanced"] + profileFlags("balanced");
}
function sessionPolicyClean(array $p): array
{
    $idle = $p["idle"] ?? null;
    $absolute = $p["absolute"] ?? null;
    if (!in_array($idle, [5, 10, 15, 30, 60], true) || !in_array($absolute, [1, 2, 4, 8, 12], true)) {
        throw new RuntimeException("Недопустимые настройки безопасности.");
    }
    $out = ["idle" => $idle, "absolute" => $absolute];
    if (!array_key_exists("profile", $p)) {
        foreach (["protectPrices", "protectSensitive"] as $k) {
            if (!is_bool($p[$k] ?? null)) {
                throw new RuntimeException("Недопустимые настройки безопасности.");
            }
            $out[$k] = $p[$k];
        }
        return $out;
    }
    $profile = $p["profile"];
    if (!is_string($profile) || !in_array($profile, ["basic", "balanced", "strict", "custom"], true)) {
        throw new RuntimeException("Недопустимый профиль.");
    }
    $out["profile"] = $profile;
    if ($profile !== "custom") {
        return $out + profileFlags($profile);
    }
    foreach (POLICY_FLAGS as $k) {
        if (!is_bool($p[$k] ?? null)) {
            throw new RuntimeException("Недопустимые настройки безопасности.");
        }
        $out[$k] = $p[$k];
    }
    return $out;
}
function sessionPolicy(): array
{
    $f = ROOT . "/storage/security-policy.json";
    if (!is_file($f) && !is_link($f)) {
        return sessionPolicyDefaults();
    }
    if (is_link($f) || !is_file($f) || filesize($f) > 4096 || (fileperms($f) & 0077) !== 0) {
        throw new RuntimeException("Файл политики безопасности недоступен.");
    }
    return sessionPolicyClean(json_decode(file_get_contents($f), true, 16, JSON_THROW_ON_ERROR));
}
function registry(callable $fn, bool $write = false): mixed
{
    umask(0077);
    $lock = fopen(ROOT . "/storage/admin-sessions.lock", "c+");
    if (!$lock || !flock($lock, $write ? LOCK_EX : LOCK_SH)) {
        if ($lock) {
            fclose($lock);
        }
        throw new RuntimeException("Реестр сессий недоступен.");
    }
    try {
        $f = ROOT . "/storage/admin-sessions.json";
        if (is_link($f) || (is_file($f) && (filesize($f) > 131072 || (fileperms($f) & 0077) !== 0))) {
            throw new RuntimeException("Реестр сессий недоступен.");
        }
        $rows = is_file($f) ? json_decode(file_get_contents($f), true, 16, JSON_THROW_ON_ERROR) : [];
        if (!is_array($rows)) {
            throw new RuntimeException("Реестр сессий повреждён.");
        }
        $p = sessionPolicy();
        $now = time();
        foreach ($rows as $id => $row) {
            if (
                !is_array($row) ||
                !preg_match('/^[a-f0-9]{32}$/D', (string) $id) ||
                !is_int($row["started"] ?? null) ||
                !is_int($row["seen"] ?? null) ||
                !is_string($row["fingerprint"] ?? null) ||
                !is_string($row["sid"] ?? null) ||
                $row["started"] > $now ||
                $row["seen"] > $now ||
                $row["seen"] < $row["started"] ||
                $now - $row["started"] >= $p["absolute"] * 3600 ||
                $now - $row["seen"] >= $p["idle"] * 60
            ) {
                unset($rows[$id]);
            }
        }
        $result = $fn($rows, $p);
        if ($write) {
            atomic($f, j($rows));
        }
        return $result;
    } finally {
        flock($lock, LOCK_UN);
        fclose($lock);
    }
}
function registerAdminSession(array $d): void
{
    $handle = bin2hex(random_bytes(16));
    $fingerprint = authFingerprint($d);
    $now = time();
    registry(function (&$rows, $p) use ($handle, $fingerprint, $now, $d) {
        if (adminLocked()) {
            throw new RuntimeException("Административный доступ заблокирован владельцем.");
        }
        $own = 0;
        foreach ($rows as $id => $r) {
            $name = $r["user"] ?? "owner";
            $expected = $name === "owner" ? ownerFingerprint($d) : staffFingerprint($d, $name);
            if (!$expected || !hash_equals($expected, $r["fingerprint"])) {
                unset($rows[$id]);
            } elseif ($name === actorName()) {
                $own++;
            }
        }
        if ($own >= 32 || count($rows) >= (actorName() === "owner" ? 320 : 288)) {
            throw new RuntimeException("Достигнут лимит активных сессий. Завершите одну из них.");
        }
        $rows[$handle] = [
            "user" => actorName(),
            "fingerprint" => $fingerprint,
            "sid" => hash("sha256", session_id()),
            "started" => $now,
            "seen" => $now,
        ];
    }, true);
    $_SESSION = [
        "ok" => true,
        "user" => actorName(),
        "authFingerprint" => $fingerprint,
        "started" => $now,
        "lastSeen" => $now,
        "handle" => $handle,
        "csrf" => bin2hex(random_bytes(32)),
    ];
}
function sessionRowMatches(array $row, string $fingerprint): bool
{
    return hash_equals($row["fingerprint"], $fingerprint) &&
        hash_equals($row["sid"], hash("sha256", session_id())) &&
        $row["started"] === ($_SESSION["started"] ?? null);
}
function registrySessionValid(string $fingerprint, bool $touch = false): bool
{
    if (adminLocked()) {
        return false;
    }
    $handle = $_SESSION["handle"] ?? "";
    if (!is_string($handle) || !preg_match('/^[a-f0-9]{32}$/D', $handle)) {
        return false;
    }
    try {
        return registry(function (&$rows, $p) use ($fingerprint, $handle, $touch) {
            $r = $rows[$handle] ?? null;
            if (!$r || !sessionRowMatches($r, $fingerprint)) {
                return false;
            }
            $now = time();
            $seen = $_SESSION["lastSeen"] ?? null;
            if (!is_int($seen) || $seen > $now || $seen < $r["started"] || $now - $seen >= $p["idle"] * 60) {
                return false;
            }
            if ($touch) {
                $rows[$handle]["seen"] = $now;
            }
            return true;
        }, $touch);
    } catch (Throwable $e) {
        error_log("Bazaltix CMS: session registry validation failed");
        return false;
    }
}
function touchAdminSession(array $d): bool
{
    if (!validAdminSession($d) || !registrySessionValid(authFingerprint($d), true)) {
        return false;
    }
    $_SESSION["lastSeen"] = time();
    return true;
}
function forgetAdminSession(): void
{
    try {
        $handle = $_SESSION["handle"] ?? "";
        if (is_string($handle) && $handle !== "") {
            registry(function (&$rows, $p) use ($handle) {
                if (
                    isset($rows[$handle]) &&
                    sessionRowMatches($rows[$handle], $_SESSION["authFingerprint"] ?? "")
                ) {
                    unset($rows[$handle]);
                }
            }, true);
        }
    } catch (Throwable $e) {
        error_log("Bazaltix CMS: session unregister failed");
    }
}
function sessionOverview(): array
{
    $d = readActiveSite();
    if (!validAdminSession($d)) {
        throw new RuntimeException("Сессия устарела.");
    }
    $fp = authFingerprint($d);
    return registry(function (&$rows, $p) use ($fp, $d) {
        $out = [];
        foreach ($rows as $id => $r) {
            if (hash_equals($fp, $r["fingerprint"])) {
                $out[] = [
                    "id" => $id,
                    "current" => $id === ($_SESSION["handle"] ?? ""),
                    "started" => $r["started"],
                    "lastSeen" => $r["seen"],
                    "expires" => min($r["started"] + $p["absolute"] * 3600, $r["seen"] + $p["idle"] * 60),
                ];
            }
        }
        return [
            "policy" => $p,
            "sessions" => $out,
            "factor" => secondFactorEnabled($d),
            "trustedUntil" => trustDeadline($rows[$_SESSION["handle"]] ?? [], $p),
            "serverNow" => time(),
            "needsSetup" => !is_file(ROOT . "/storage/security-policy.json"),
        ];
    });
}

require_once __DIR__.'/domain/step-up.php';

function manageSessions(string $action, array $a): array
{
    $lock = storageLock();
    $logout = false;
    try {
        $d = readActiveSite();
        if (!validAdminSession($d)) {
            throw new RuntimeException("Сессия устарела.");
        }
        assertStepAtWrite($action);
        $current = $_SESSION["handle"];
        $fp = authFingerprint($d);
        if ($action === "security-policy") {
            $p = sessionPolicyClean($a);
            if (isset(sessionPolicy()["profile"]) && !isset($p["profile"])) {
                throw new RuntimeException("Выберите профиль безопасности.");
            }
            registry(function (&$rows, $old) use ($p) {
                atomic(ROOT . "/storage/security-policy.json", j($p));
                $now = time();
                foreach ($rows as $id => $r) {
                    unset($rows[$id]["trustedUntil"]);
                    if (
                        $now - $r["started"] >= $p["absolute"] * 3600 ||
                        $now - $r["seen"] >= $p["idle"] * 60
                    ) {
                        unset($rows[$id]);
                    }
                }
            }, true);
            $logout = !validAdminSession($d);
        } elseif ($action === "trusted-start" || $action === "trusted-stop") {
            $minutes = $a["minutes"] ?? null;
            if ($action === "trusted-start" && !in_array($minutes, [5, 15, 30], true)) {
                throw new RuntimeException("Выберите 5, 15 или 30 минут.");
            }
            registry(function (&$rows, $p) use ($current, $fp, $action, $minutes) {
                $r = $rows[$current] ?? null;
                if (!$r || !sessionRowMatches($r, $fp)) {
                    throw new RuntimeException("Сессия устарела.");
                }
                if ($action === "trusted-stop") {
                    unset($rows[$current]["trustedUntil"]);
                    return;
                }
                if (!isset($p["profile"])) {
                    throw new RuntimeException("Сначала выберите новый профиль.");
                }
                $rows[$current]["trustedUntil"] = min(
                    time() + $minutes * 60,
                    $r["started"] + $p["absolute"] * 3600,
                );
            }, true);
        } elseif ($action === "session-revoke-all") {
            registry(function (&$rows, $p) {
                $rows = [];
            }, true);
            $logout = true;
        } elseif ($action === "session-revoke") {
            $id = $a["id"] ?? null;
            if (!is_string($id) || !preg_match('/^[a-f0-9]{32}$/D', $id)) {
                throw new RuntimeException("Сессия не найдена.");
            }
            registry(function (&$rows, $p) use ($id, $fp) {
                if (
                    !isset($rows[$id]) ||
                    (actorName() !== "owner" && !hash_equals($fp, $rows[$id]["fingerprint"]))
                ) {
                    throw new RuntimeException("Сессия уже завершена.");
                }
                unset($rows[$id]);
            }, true);
            $logout = $id === $current;
        } else {
            throw new RuntimeException("Недопустимая операция.");
        }
    } finally {
        storageUnlock($lock);
    }
    auditEvent($action);
    if ($logout) {
        endAdminSession();
    }
    return ["ok" => true, "logout" => $logout];
}

// Lockout is intentionally server-side; only the hosting owner can unlock it.
function changeEmergencyLock(bool $enable, bool $web = false): void
{
    $lock = storageLock();
    try {
        if ($web) {
            $d = readActiveSite();
            if (!validAdminSession($d)) {
                throw new RuntimeException("Сессия устарела.");
            }
            assertStepAtWrite("emergency-lock");
        }
        registry(function (&$rows, $p) use ($enable) {
            if ($enable) {
                atomic(ROOT . "/storage/admin-lock.json", j(["at" => time()]));
            }
            $rows = [];
        }, true);
        if (!$enable && adminLocked()) {
            $f = ROOT . "/storage/admin-lock.json";
            if (is_link($f) || !is_file($f) || !unlink($f)) {
                throw new RuntimeException("Не удалось снять блокировку.");
            }
        }
    } finally {
        storageUnlock($lock);
    }
    auditEvent($enable ? "emergency-lock" : "emergency-unlock");
    if ($web) {
        endAdminSession();
    }
}
