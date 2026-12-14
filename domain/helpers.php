<?php
declare(strict_types=1);
function e(mixed $v): string
{
    return htmlspecialchars((string) $v, ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8");
}
function j(mixed $v): string
{
    return json_encode($v, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
}
function s(mixed $v, int $max = 16000): string
{
    if (!is_string($v)) {
        return "";
    }
    $v = trim($v);
    if (!preg_match("//u", $v)) {
        return "";
    }
    if (strlen($v) <= $max) {
        return $v;
    }
    $v = substr($v, 0, $max);
    while ($v !== "" && !preg_match("//u", $v)) {
        $v = substr($v, 0, -1);
    }
    return $v;
}
function id(): string
{
    return bin2hex(random_bytes(8));
}
function slug(mixed $v): string
{
    $v = s($v, 100);
    if (!preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/D', $v)) {
        throw new RuntimeException("Адрес: латинские буквы, цифры и дефисы.");
    }
    return $v;
}
function atomic(string $file, string $data): void
{
    $tmp = tempnam(dirname($file), "tmp");
    if ($tmp === false) {
        throw new RuntimeException("Нет доступа к хранилищу.");
    }
    try {
        if (file_put_contents($tmp, $data, LOCK_EX) === false) {
            throw new RuntimeException("Ошибка записи.");
        }
        chmod($tmp, 0600);
        if (!rename($tmp, $file)) {
            throw new RuntimeException("Ошибка сохранения.");
        }
    } finally {
        if (is_file($tmp)) {
            unlink($tmp);
        }
    }
}
function byId(array $rows, string $id): ?array
{
    foreach ($rows as $r) {
        if ($r["id"] === $id) {
            return $r;
        }
    }
    return null;
}
function idx(array $rows, string $id): int
{
    foreach ($rows as $i => $r) {
        if ($r["id"] === $id) {
            return $i;
        }
    }
    return -1;
}
function imagePath(mixed $v): string
{
    $v = s($v, 200);
    return preg_match('~^/uploads/[a-f0-9]{32}\.(jpg|png|webp)$~D', $v) ? $v : "";
}
function localLink(mixed $v): string
{
    $v = s($v, 240);
    return preg_match('~^/(?:[a-z0-9-]+/)*[a-z0-9-]*$~D', $v) ? $v : "";
}
