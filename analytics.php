<?php
declare(strict_types=1);

function statsSchema(PDO $db): void
{
    $db->exec("CREATE TABLE IF NOT EXISTS traffic_daily (
 day TEXT NOT NULL, dimension TEXT NOT NULL, label TEXT NOT NULL,
 views INTEGER DEFAULT 0, calls INTEGER DEFAULT 0, chats INTEGER DEFAULT 0, leads INTEGER DEFAULT 0, visitors INTEGER DEFAULT 0, converted INTEGER DEFAULT 0,
 PRIMARY KEY(day,dimension,label)) WITHOUT ROWID;
 CREATE TABLE IF NOT EXISTS traffic_seen(day TEXT NOT NULL, token TEXT NOT NULL, hits INTEGER NOT NULL, converted INTEGER NOT NULL, PRIMARY KEY(day,token)) WITHOUT ROWID;");
}
function statsPrune(PDO $db): void
{
    $db->prepare("DELETE FROM traffic_seen WHERE day<?")->execute([gmdate("Y-m-d")]);
    $db->prepare("DELETE FROM traffic_daily WHERE day<?")->execute([gmdate("Y-m-d", time() - 89 * 86400)]);
}
function statsAllowed(): bool
{
    return empty($_COOKIE["SERVICECMSADMIN"]) &&
        ($_SERVER["HTTP_DNT"] ?? "") !== "1" &&
        ($_SERVER["HTTP_SEC_GPC"] ?? "") !== "1";
}
function statsCollect(array $a, bool $accepted = false): void
{
    if (
        !statsAllowed() ||
        !is_string($a["visitor"] ?? null) ||
        !preg_match('/^[a-f0-9]{32}$/D', $a["visitor"])
    ) {
        return;
    }
    $kind = $accepted ? "leads" : $a["event"] ?? "";
    if (!$accepted && !in_array($kind, ["views", "calls", "chats"], true)) {
        return;
    }
    $db = db();
    if (!$db) {
        return;
    }
    $lock = storageLock();
    try {
        $site = readPublicSite();
        if (empty($site["analyticsEnabled"])) {
            return;
        }
        $p = null;
        foreach ($site["pages"] as $row) {
            if ($row["published"]["id"] === ($a["page"] ?? null)) {
                $p = $row["published"];
                break;
            }
        }
        if (!$p) {
            return;
        }
        $day = gmdate("Y-m-d");
        $token = hash("sha256", $day . ":" . $a["visitor"]);
        $source = $a["source"] ?? "";
        if (!in_array($source, ["direct", "search", "social", "referral", "internal", "campaign"], true)) {
            $source = "direct";
        }
        $tags = [];
        foreach (["utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term"] as $key) {
            $v = $a[$key] ?? "";
            $tags[] =
                is_string($v) &&
                preg_match('/^[\p{L}][\p{L}0-9._ -]{0,47}$/uD', $v) &&
                !preg_match("/[0-9]{7}/", $v)
                    ? $v
                    : "";
        }
        $labels = [
            "all" => "",
            "page" => pagePath($p, $site),
            "category" => isset($p["showcase"])
                ? byId($site["productGroups"], $p["showcase"]["group"] ?? $p["id"])["title"] ?? "Товары"
                : byId($site["categories"], $p["category"])["title"] ?? "Общие страницы",
            "source" => $source,
        ];
        if (array_filter($tags)) {
            $labels["campaign"] = j($tags);
        }
        $db->beginTransaction();
        try {
            statsPrune($db);
            $q = $db->prepare(
                "SELECT views+calls+chats+leads FROM traffic_daily WHERE day=? AND dimension='all'",
            );
            $q->execute([$day]);
            $full = (int) $q->fetchColumn() >= 100000;
            $q->closeCursor();
            $q = $db->prepare("SELECT hits,converted FROM traffic_seen WHERE day=? AND token=?");
            $q->execute([$day, $token]);
            $seen = $q->fetch(PDO::FETCH_ASSOC);
            $q->closeCursor();
            if ($full || ($seen && $seen["hits"] >= 500 && !$accepted)) {
                $db->rollBack();
                return;
            }
            $converted = (int) ($accepted && empty($seen["converted"]));
            $db->prepare(
                "INSERT INTO traffic_seen VALUES(?,?,1,?) ON CONFLICT(day,token) DO UPDATE SET hits=hits+1,converted=max(converted,excluded.converted)",
            )->execute([$day, $token, $converted]);
            if (isset($labels["campaign"])) {
                $q = $db->prepare("SELECT count(*) FROM traffic_daily WHERE day=? AND dimension='campaign'");
                $q->execute([$day]);
                $overflow = (int) $q->fetchColumn() >= 300;
                $q->closeCursor();
                if ($overflow) {
                    $q = $db->prepare(
                        "SELECT 1 FROM traffic_daily WHERE day=? AND dimension='campaign' AND label=?",
                    );
                    $q->execute([$day, $labels["campaign"]]);
                    if (!$q->fetchColumn()) {
                        $labels["campaign"] = "[]";
                    }
                    $q->closeCursor();
                }
            }
            $q = $db->prepare(
                "INSERT INTO traffic_daily(day,dimension,label,$kind,visitors,converted) VALUES(?,?,?,1,?,?) ON CONFLICT(day,dimension,label) DO UPDATE SET $kind=$kind+1,visitors=visitors+excluded.visitors,converted=converted+excluded.converted",
            );
            foreach ($labels as $key => $label) {
                $q->execute([
                    $day,
                    $key,
                    $label,
                    (int) ($key === "all" && !$seen),
                    $key === "all" ? $converted : 0,
                ]);
            }
            $db->commit();
        } catch (Throwable $e) {
            if ($db->inTransaction()) {
                $db->rollBack();
            }
            throw $e;
        }
    } finally {
        storageUnlock($lock);
    }
}
function statsEndpoint(): never
{
    header("Cache-Control: no-store");
    try {
        if (
            $_SERVER["REQUEST_METHOD"] === "POST" &&
            ($_SERVER["HTTP_X_CMS_METRIC"] ?? "") === "1" &&
            ($_SERVER["HTTP_SEC_FETCH_SITE"] ?? "same-origin") === "same-origin" &&
            ($_SERVER["CONTENT_LENGTH"] ?? 0) <= 2048
        ) {
            $a = json_decode(file_get_contents("php://input", false, null, 0, 2049), true, 4);
            if (is_array($a)) {
                statsCollect($a);
            }
        }
    } catch (Throwable) {
        error_log("Bazaltix CMS: analytics unavailable");
    }
    http_response_code(204);
    exit();
}
function statsReport(int $days): array
{
    $db = db();
    if (!$db) {
        throw new RuntimeException("Для аналитики нужна SQLite.");
    }
    if (!in_array($days, [7, 30, 90], true)) {
        throw new RuntimeException("Выберите период.");
    }
    $site = readActiveSite();
    if (!validAdminSession($site) || actorName() !== "owner") {
        throw new RuntimeException("Войдите как владелец.");
    }
    $enabled = !empty($site["analyticsEnabled"]);
    $zero = array_fill_keys(["visitors", "views", "calls", "chats", "leads", "converted"], 0);
    $daily = [];
    $total = $zero;
    $top = [];
    $now = time();
    for ($i = $days - 1; $i >= 0; $i--) {
        $daily[gmdate("Y-m-d", $now - $i * 86400)] = $zero;
    }
    $crm = array_fill_keys(array_keys(CRM_STATES), 0);
    if (
        $db->query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='form_requests'")->fetchColumn()
    ) {
        try {
            $q = $db->prepare(
                "SELECT COALESCE(json_extract(payload,'$.status'),'new') AS state,count(*) AS n FROM form_requests WHERE expires>? GROUP BY state",
            );
            $q->execute([$now]);
            foreach ($q->fetchAll(PDO::FETCH_KEY_PAIR) as $key => $n) {
                if (isset($crm[$key])) {
                    $crm[$key] = (int) $n;
                }
            }
        } catch (PDOException $e) {
            if (!str_contains($e->getMessage(), "no such function: json_extract")) {
                throw $e;
            }
            $q = $db->prepare("SELECT payload FROM form_requests WHERE expires>?");
            $q->execute([$now]);
            while (($raw = $q->fetchColumn()) !== false) {
                $crm[crmRow($raw)["status"]]++;
            }
        }
    }
    if (
        $db->query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='traffic_daily'")->fetchColumn()
    ) {
        statsPrune($db);
        $db->beginTransaction();
        try {
            $q = $db->prepare("SELECT * FROM traffic_daily WHERE day>=? AND dimension='all'");
            $q->execute([array_key_first($daily)]);
            while ($r = $q->fetch(PDO::FETCH_ASSOC)) {
                foreach ($zero as $key => $unused) {
                    $daily[$r["day"]][$key] = (int) $r[$key];
                    $total[$key] += (int) $r[$key];
                }
            }
            $q = $db->prepare(
                "SELECT label,sum(views) views,sum(calls) calls,sum(chats) chats,sum(leads) leads FROM traffic_daily WHERE day>=? AND dimension=? GROUP BY label ORDER BY views DESC,leads DESC,label LIMIT 15",
            );
            foreach (["page", "category", "source", "campaign"] as $dim) {
                $q->execute([array_key_first($daily), $dim]);
                $top[$dim] = $q->fetchAll(PDO::FETCH_ASSOC);
            }
            $db->commit();
        } catch (Throwable $e) {
            $db->rollBack();
            throw $e;
        }
    }
    return compact("enabled", "days", "daily", "total", "top", "crm");
}
function statsControl(array $a): array
{
    $op = $a["operation"] ?? null;
    $db = db();
    if (!$db || !in_array($op, ["enable", "disable", "clear"], true)) {
        throw new RuntimeException("Проверьте команду и наличие SQLite.");
    }
    $check = static function ($site) {
        if (!validAdminSession($site) || actorName() !== "owner") {
            throw new RuntimeException("Войдите как владелец.");
        }
        assertStepAtWrite("analytics-control");
    };
    if ($op === "clear") {
        $lock = storageLock();
        try {
            $check(readActiveSite());
            statsSchema($db);
            $db->beginTransaction();
            try {
                $db->exec("DELETE FROM traffic_seen; DELETE FROM traffic_daily;");
                $db->commit();
            } catch (Throwable $e) {
                $db->rollBack();
                throw $e;
            }
        } finally {
            storageUnlock($lock);
        }
    } else {
        mutate(function ($site) use ($op, $db, $check) {
            $check($site);
            statsSchema($db);
            if ($op === "enable") {
                $site["analyticsEnabled"] = true;
            } else {
                unset($site["analyticsEnabled"]);
            }
            return $site;
        }, []);
    }
    auditEvent("analytics-" . $op);
    return ["ok" => true];
}
