<?php
declare(strict_types=1);
function pagePath(array $p, array $d): string
{
    $cat = byId($d["categories"], $p["category"]);
    return ($cat ? "/" . $cat["slug"] : "") .
        ($p["slug"] !== "" && (!$cat || $p["slug"] !== "obzor") ? "/" . $p["slug"] : "") ?:
        "/";
}
function isHome(array $r): bool
{
    return ($r["published"]["slug"] ?? null) === "" && ($r["published"]["category"] ?? null) === "";
}
function checkPath(array $p, array $d, string $id): void
{
    $path = pagePath($p, $d);
    foreach ($d["pages"] as $r) {
        if ($r["id"] === $id) {
            continue;
        }
        foreach (["draft", "published"] as $key) {
            $other = $r[$key];
            if ($other && pagePath($other, $d) === $path) {
                throw new RuntimeException(
                    "Адрес " . $path . " занят страницей «" . $other["title"] . "». Выберите другой адрес.",
                );
            }
        }
    }
    foreach ($d["categories"] as $category) {
        if ($p["category"] === "" && $path === "/" . $category["slug"]) {
            throw new RuntimeException(
                "Адрес " . $path . " занят категорией «" . $category["title"] . "». Выберите другой адрес.",
            );
        }
    }
}
function publicPages(array $d): array
{
    return array_values(
        array_filter(array_column($d["pages"], "published"), function ($p) use ($d) {
            return $p &&
                ($p["category"] === "" ||
                    (byId($d["categories"], $p["category"])["enabled"] ?? false) === true);
        }),
    );
}
function oldRoutes(array $d): array
{
    $out = [];
    foreach (publicPages($d) as $p) {
        $out[$p["id"]] = pagePath($p, $d);
    }
    return $out;
}
function trackRedirects(array $d, array $before): array
{
    $after = oldRoutes($d);
    foreach ($before as $id => $path) {
        if (isset($after[$id]) && $path !== "/" && $after[$id] !== $path) {
            $d["redirects"][$path] = $id;
        }
    }
    foreach ($after as $path) {
        unset($d["redirects"][$path]);
    }
    foreach ($d["redirects"] as $path => $id) {
        if (!byId($d["pages"], $id)) {
            unset($d["redirects"][$path]);
        }
    }
    $d["redirects"] = array_slice($d["redirects"], -1000, null, true);
    return $d;
}
function redirectTarget(array $d, string $path): ?string
{
    $id = $d["redirects"][$path] ?? null;
    if (!is_string($id)) {
        return null;
    }
    $p = menuPage($d, $id);
    if (!$p) {
        return null;
    }
    $target = pagePath($p, $d);
    return $target !== $path ? $target : null;
}
