<?php
/** RFC 6238, SHA-1, 6 digits, 30 seconds; secrets never returned by state or backup. */
function base32Secret(string $bytes): string
{
    $alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
    $out = "";
    $buf = 0;
    $bits = 0;
    foreach (str_split($bytes) as $ch) {
        $buf = ($buf << 8) | ord($ch);
        $bits += 8;
        while ($bits >= 5) {
            $bits -= 5;
            $out .= $alphabet[($buf >> $bits) & 31];
        }
        $buf &= (1 << $bits) - 1;
    }
    if ($bits) {
        $out .= $alphabet[($buf << (5 - $bits)) & 31];
    }
    return $out;
}
function totpAt(string $key, int $step): string
{
    $mac = hash_hmac("sha1", pack("N2", intdiv($step, 4294967296), $step % 4294967296), $key, true);
    $off = ord($mac[19]) & 15;
    $num = unpack("N", substr($mac, $off, 4))[1] & 0x7fffffff;
    return str_pad((string) ($num % 1000000), 6, "0", STR_PAD_LEFT);
}
function matchTotp(string $hex, string $code, int $last = -1): ?int
{
    if (!preg_match('/^[0-9]{6}$/D', $code) || !preg_match('/^[a-f0-9]{40}$/D', $hex)) {
        return null;
    }
    $step = intdiv(time(), 30);
    foreach ([$step, $step - 1, $step + 1] as $i) {
        if ($i > $last && hash_equals(totpAt(hex2bin($hex), $i), $code)) {
            return $i;
        }
    }
    return null;
}
function secondFactorEnabled(array $d): bool
{
    return !empty(actorCredentials($d)["twoFactor"]["secret"]);
}
function factorCode(array &$d, string $code): bool
{
    $u = &actorCredentials($d);
    $f = &$u["twoFactor"];
    $code = strtoupper(trim($code));
    $step = matchTotp($f["secret"], $code, $f["lastStep"] ?? -1);
    if ($step !== null) {
        $f["lastStep"] = $step;
        return true;
    }
    if (!preg_match('/^[A-F0-9]{8}(?:-?[A-F0-9]{8})$/D', $code)) {
        return false;
    }
    $digest = hash("sha256", str_replace("-", "", $code));
    foreach ($f["recovery"] as $i => $stored) {
        if (hash_equals($stored, $digest)) {
            array_splice($f["recovery"], $i, 1);
            return true;
        }
    }
    return false;
}
/** Shared account-wide limit, independent of IP or session. All changes serialized. */
function factorThrottle(callable $fn): mixed
{
    umask(0077);
    $lock = fopen(accountAttemptFile("factor-attempts"), "c+");
    if (!$lock || !flock($lock, LOCK_EX)) {
        if (is_resource($lock)) fclose($lock);
        throw new RuntimeException("Не удалось проверить код.");
    }
    try {
        $bucket = json_decode(stream_get_contents($lock, 4096) ?: "{}", true) ?: [];
        $now = time();
        if (($bucket["until"] ?? 0) <= $now) {
            $bucket = ["until" => $now + 300, "count" => 0];
        }
        if ($bucket["count"] >= 10) {
            throw new RuntimeException("Слишком много попыток. Повторите через несколько минут.");
        }
        $bucket["count"]++;
        rewind($lock);
        if (!ftruncate($lock, 0) || fwrite($lock, j($bucket)) === false || !fflush($lock)) {
            throw new RuntimeException("Ошибка ограничения попыток.");
        }
        $result = $fn();
        rewind($lock);
        if (
            !ftruncate($lock, 0) ||
            fwrite($lock, j(["until" => 0, "count" => 0])) === false ||
            !fflush($lock)
        ) {
            error_log("Bazaltix CMS: factor throttle reset failed");
        }
        return $result;
    } finally {
        flock($lock, LOCK_UN);
        fclose($lock);
    }
}
function verifySecondFactor(array $verified, string $code): array
{
    if (!secondFactorEnabled($verified)) {
        return $verified;
    }
    try {
        return factorThrottle(function () use ($verified, $code) {
            return mutate(function ($d) use ($verified, $code) {
                if (
                    !hash_equals(authFingerprint($d), authFingerprint($verified)) ||
                    !secondFactorEnabled($d) ||
                    !factorCode($d, $code)
                ) {
                    throw new RuntimeException("Неверный или уже использованный код.");
                }
                return $d;
            }, []);
        });
    } catch (RuntimeException $e) {
        auditEvent("factor-login-failed");
        throw $e;
    }
}
function factorSettings(string $action, array $a): array
{
    $password = $a["password"] ?? null;
    $code = $a["code"] ?? "";
    if (!is_string($password) || strlen($password) > 72 || !is_string($code) || strlen($code) > 32) {
        throw new RuntimeException("Проверьте поля.");
    }
    if ($action === "factor-start") {
        return factorThrottle(function () use ($password) {
            $d = readActiveSite();
            if (
                !validAdminSession($d) ||
                secondFactorEnabled($d) ||
                !password_verify($password, actorCredentials($d)["auth"])
            ) {
                throw new RuntimeException("Неверный пароль или операция недоступна.");
            }
            $secret = random_bytes(20);
            $_SESSION["factorPending"] = ["secret" => bin2hex($secret), "until" => time() + 600];
            return ["secret" => base32Secret($secret)];
        });
    }
    $codes = [];
    factorThrottle(function () use ($action, $password, $code, &$codes) {
        mutate(function ($d) use ($action, $password, $code, &$codes) {
            if (!validAdminSession($d) || !password_verify($password, actorCredentials($d)["auth"])) {
                throw new RuntimeException("Неверный пароль или сессия устарела.");
            }
            $u = &actorCredentials($d);
            if ($action === "factor-enable") {
                $pending = $_SESSION["factorPending"] ?? [];
                if (
                    secondFactorEnabled($d) ||
                    ($pending["until"] ?? 0) < time() ||
                    ($step = matchTotp($pending["secret"] ?? "", $code)) === null
                ) {
                    throw new RuntimeException("Неверный код или срок настройки истёк.");
                }
                $hashes = [];
                for ($i = 0; $i < 10; $i++) {
                    $raw = strtoupper(bin2hex(random_bytes(8)));
                    $codes[] = substr($raw, 0, 8) . "-" . substr($raw, 8);
                    $hashes[] = hash("sha256", $raw);
                }
                $u["twoFactor"] = [
                    "secret" => $pending["secret"],
                    "lastStep" => $step,
                    "recovery" => $hashes,
                ];
            } elseif ($action === "factor-disable") {
                if (!secondFactorEnabled($d) || !factorCode($d, $code)) {
                    throw new RuntimeException("Неверный или уже использованный код.");
                }
                $u["twoFactor"] = null;
            } else {
                throw new RuntimeException("Недействительная операция.");
            }
            $u["authEpoch"] = bin2hex(random_bytes(16));
            return $d;
        }, []);
    });
    auditEvent($action);
    endAdminSession();
    return ["ok" => true, "codes" => $codes];
}
