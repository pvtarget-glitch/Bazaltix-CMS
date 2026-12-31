<?php
declare(strict_types=1);

// The issuer only sends compact HS256 JWTs. Never select a key or algorithm from input.
function hubActor(array $site, string $ticket, string $origin, string $key, string $file): ?string
{
    if (!preg_match('/^[a-f0-9]{64}$/D', $key) || $origin === '' ||
        ($_SERVER['HTTP_ORIGIN'] ?? '') !== $origin || strlen($ticket) > 2048 ||
        !preg_match('/^([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)$/D', $ticket, $parts)) return null;
    [, $header, $body, $signature] = $parts;
    $mac = hash_hmac('sha256', "$header.$body", $key, true);
    if (!hash_equals(rtrim(strtr(base64_encode($mac), '+/', '-_'), '='), $signature)) return null;
    $decode = static fn($s) => json_decode(base64_decode(strtr($s, '-_', '+/'), true) ?: '{}', true, 8);
    $h = $decode($header);
    $c = $decode($body);
    $login = $c['account'] ?? null;
    if (($h['alg'] ?? '') !== 'HS256' || ($h['typ'] ?? '') !== 'JWT' ||
        ($c['iss'] ?? '') !== $origin || ($c['aud'] ?? '') !== 'bazaltix:cms' ||
        !is_string($c['sub'] ?? null) || !is_string($login) || !preg_match('/^[a-z0-9_.-]{1,32}$/D', $login) ||
        !is_int($c['iat'] ?? null) || $c['iat'] > time() || ($c['exp'] ?? 0) !== $c['iat'] + 30 ||
        $c['exp'] <= time() || !is_string($c['jti'] ?? null) || !preg_match('/^[0-9a-f]{48}$/D', $c['jti'])) return null;
    $user = $login === 'owner' ? $site : ($site['staff'][$login] ?? []);
    if (empty($site['auth']) || empty($user['auth']) || !empty($user['blocked']) || !empty($user['twoFactor']['secret'])) return null;

    $db = new PDO('sqlite:' . $file, null, null, [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]);
    $db->exec('CREATE TABLE IF NOT EXISTS spent (id TEXT PRIMARY KEY, expires INTEGER)');
    $db->exec('DELETE FROM spent WHERE expires <= ' . time());
    $stmt = $db->prepare('INSERT OR IGNORE INTO spent VALUES (?, ?)');
    $stmt->execute([$c['jti'], $c['exp']]);
    return $stmt->rowCount() === 1 && time() < $c['exp'] ? $login : null;
}
