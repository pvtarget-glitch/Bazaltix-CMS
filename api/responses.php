<?php
function reply(array $v, int $code = 200): never
{
    http_response_code($code);
    header("Content-Type: application/json; charset=utf-8");
    echo j($v);
    exit();
}
function apiFailure(string $label, Throwable $error, string $message, int $code = 500): never
{
    logCmsFailure($label, $error);
    reply(['error' => $message], $code);
}

function safeData(array $d, bool $derived = true): array
{
    unset($d["productUndo"],$d["analyticsEnabled"],$d["staff"], $d["auth"], $d["installToken"], $d["twoFactor"], $d["authEpoch"]);
    $d["storageMode"] = db() ? "sqlite" : "json";
    if ($derived) {
        $d["mediaUsage"] = mediaUsage($d);
    }
    return $d;
}
function compactApi(): bool
{
    return ($_GET["compact"] ?? "") === "1";
}
function editorState(?array $d = null, ?array $snapshot = null, bool $sharePublished = false): array
{
    $state = compactApi() ? safeData(adminSummary($snapshot), false) : safeData($d ?? readSite());
    unset($state["products"]);
    $account = accountInfo($d ?? ($GLOBALS["d"] ?? readActiveSite()));
    if ($account["role"] !== "owner") {
        $state["account"] = $account;
        $rights = $account["rights"];
        if (!in_array("drafts", $rights, true)) {
            $keys = ["version", "rev", "storageMode", "account", "pages", "siteConfig"];
            $fields = ["title"];
            if (in_array("media", $rights, true)) {
                array_push($keys, "media", "mediaUsage");
            }
            if (in_array("prices", $rights, true)) {
                array_push($keys, "prices", "categories");
            }
            $menu = in_array("menu", $rights, true);
            $seo = in_array("seo", $rights, true);
            if ($menu) {
                array_push($keys, "menu", "categoryMenus", "categories");
                array_push($fields, "category", "slug");
            }
            if ($seo) {
                array_push($fields, "seo", "description");
            }
            $state = array_intersect_key($state, array_flip($keys));
            $fieldSet = array_flip($fields);
            $state["pages"] =
                $seo || $menu
                    ? array_map(function ($row) use ($fieldSet) {
                        return [
                            "id" => $row["id"],
                            "revision" => pageRevision($row),
                            "updatedBy" => $row["updatedBy"] ?? null,
                            "published" => !empty($row["published"]),
                            "draft" => array_intersect_key($row["draft"], $fieldSet),
                        ];
                    }, $state["pages"])
                    : [];
            return $state;
        }
    }
    if (compactApi()) {
        // Hash both versions before packing. Only clients advertising support
        // receive the marker, and only for byte-equivalent page structures.
        $state["pages"] = array_map(static function (array $row) use ($sharePublished): array {
            $row = editorRow($row);
            if ($sharePublished && is_array($row['published']) && $row['draft'] === $row['published']) {
                $row['published'] = '@draft';
            }
            return $row;
        }, $state["pages"]);
    }
    return $state;
}
function jsonInput(): array
{
    $raw = file_get_contents("php://input", false, null, 0, 2_000_001);
    if (strlen($raw) > 2_000_000) {
        throw new RuntimeException("Слишком большой запрос.");
    }
    $a = json_decode($raw, true, 512, JSON_THROW_ON_ERROR);
    if (!is_array($a)) {
        throw new RuntimeException("Неверные данные.");
    }
    return $a;
}
