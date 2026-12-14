<?php
/** Administrative credentials and a bounded, local operational audit trail. */
/** The caller owns the exclusive lock. Keep the same inode for waiting writers. */
function writeAttemptState($lock, array $state): void
{
    $payload = j($state);
    $size = strlen($payload);
    if (!rewind($lock) || @fwrite($lock, $payload) !== $size ||
        !fflush($lock) || !ftruncate($lock, $size)) {
        throw new RuntimeException("Ошибка ограничения попыток.");
    }
}

function validateAdminPassword(string $pass): void
{
    if (strlen($pass) < 12 || strlen($pass) > 72 || str_contains($pass, "\0")) {
        throw new RuntimeException("Пароль: от 12 до 72 байт, без нулевых символов.");
    }
}
function auditEvent(string $event, ?string $target = null): void
{
    // Never record request bodies, passwords, tokens, IPs or arbitrary user input.
    if (!preg_match('/^[a-z][a-z-]{0,49}$/D', $event)) {
        return;
    }
    $lock = null;
    try {
        umask(0077);
        $lock = fopen(ROOT . "/storage/audit.lock", "c+");
        if (!$lock || !flock($lock, LOCK_EX)) {
            throw new RuntimeException("audit lock");
        }
        $file = ROOT . "/storage/audit.json";
        $rows = is_file($file) ? json_decode(file_get_contents($file), true, 512, JSON_THROW_ON_ERROR) : [];
        if (!is_array($rows)) {
            throw new RuntimeException("audit format");
        }
        array_unshift(
            $rows,
            [
                "at" => gmdate("c"),
                "event" => $event,
                "user" => !empty($_SESSION["ok"])
                    ? $_SESSION["user"] ?? "owner"
                    : (PHP_SAPI === "cli"
                        ? "system"
                        : "guest"),
            ] + ($target === null ? [] : ["target" => $target]),
        );
        atomic($file, j(array_slice($rows, 0, 200)));
    } catch (Throwable $e) {
        error_log("Bazaltix CMS: audit write failed");
    } finally {
        if (is_resource($lock)) {
            flock($lock, LOCK_UN);
            fclose($lock);
        }
    }
    enqueueNotice($event);
}
function auditRead(): array
{
    $file = ROOT . "/storage/audit.json";
    if (!is_file($file)) {
        return [];
    }
    $rows = json_decode(file_get_contents($file), true, 512, JSON_THROW_ON_ERROR);
    if (!is_array($rows)) {
        throw new RuntimeException("Журнал недоступен.");
    }
    return array_slice($rows, 0, 200);
}
function endAdminSession(): void
{
    forgetAdminSession();
    $_SESSION = [];
    if (session_status() === PHP_SESSION_ACTIVE) {
        session_destroy();
    }
    setcookie(session_name(), "", [
        "expires" => time() - 3600,
        "path" => "/",
        "secure" => isHttps(),
        "httponly" => true,
        "samesite" => "Strict",
    ]);
}
function changeAdminPassword(array $a): void
{
    $old = $a["current"] ?? null;
    $new = $a["new"] ?? null;
    $confirm = $a["confirm"] ?? null;
    if (
        !is_string($old) ||
        !is_string($new) ||
        !is_string($confirm) ||
        strlen($old) > 72 ||
        str_contains($old, "\0")
    ) {
        throw new RuntimeException("Проверьте поля пароля.");
    }
    validateAdminPassword($new);
    if (!hash_equals($new, $confirm)) {
        throw new RuntimeException("Новые пароли не совпадают.");
    }
    if (hash_equals($old, $new)) {
        throw new RuntimeException("Новый пароль должен отличаться от текущего.");
    }
    $fingerprint = $_SESSION["authFingerprint"] ?? "";
    umask(0077);
    $lock = fopen(accountAttemptFile("password-change"), "c+");
    if (!$lock || !flock($lock, LOCK_EX)) {
        if (is_resource($lock)) fclose($lock);
        throw new RuntimeException("Не удалось проверить пароль.");
    }
    try {
        $bucket = json_decode(stream_get_contents($lock, 4096) ?: "{}", true) ?: [];
        $now = time();
        if (($bucket["fingerprint"] ?? "") !== $fingerprint || ($bucket["until"] ?? 0) <= $now) {
            $bucket = ["fingerprint" => $fingerprint, "until" => $now + 300, "count" => 0];
        }
        if ($bucket["count"] >= 5) {
            throw new RuntimeException(
                "Слишком много попыток смены пароля. Повторите через несколько минут.",
            );
        }
        // Recheck authentication inside the same write lock that protects the password update.
        $wrong = false;
        mutate(function ($d) use ($old, $new, $fingerprint, &$wrong) {
            if (!validAdminSession($d) || !hash_equals(authFingerprint($d), $fingerprint)) {
                throw new RuntimeException("Сессия устарела. Войдите заново.");
            }
            assertStepAtWrite("password-change");
            if (!password_verify($old, actorCredentials($d)["auth"])) {
                $wrong = true;
                throw new RuntimeException("Текущий пароль неверен.");
            }
            $u = &actorCredentials($d);
            $u["auth"] = password_hash($new, PASSWORD_DEFAULT);
            if (actorName() !== "owner") {
                $u["authEpoch"] = bin2hex(random_bytes(16));
            }
            return $d;
        }, []);
    } catch (RuntimeException $e) {
        if (!empty($wrong)) {
            $bucket["count"]++;
            writeAttemptState($lock, $bucket);
            auditEvent("password-change-failed");
        }
        throw $e;
    } finally {
        flock($lock, LOCK_UN);
        fclose($lock);
    }
    auditEvent("password-change");
    endAdminSession();
}
