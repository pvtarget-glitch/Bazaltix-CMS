<?php
declare(strict_types=1);

const CRM_STATES = [
    "new" => "Новая",
    "active" => "В работе",
    "waiting" => "Ожидает ответа",
    "done" => "Выполнена",
    "cancelled" => "Отменена",
];
const CRM_CONTACT = ["note" => "Заметка", "call" => "Звонок", "message" => "Сообщение", "visit" => "Выезд"];

function crmTeam(array $d): array
{
    $people = ["owner"];
    foreach ($d["staff"] ?? [] as $name => $u) {
        if (
            !$u["blocked"] &&
            in_array("requests", $u["rights"], true) &&
            in_array("process", $u["rights"], true)
        ) {
            $people[] = $name;
        }
    }
    return $people;
}
function crmRow(string $payload): array
{
    $row = decodeStorage($payload);
    return $row + ["status" => "new", "assignee" => "", "timeline" => [], "revision" => 0];
}
function crmDate(string $value): ?int
{
    if ($value === "") {
        return null;
    }
    $t = DateTimeImmutable::createFromFormat("!Y-m-d", $value, new DateTimeZone("UTC"));
    if (!$t || $t->format("Y-m-d") !== $value) {
        throw new RuntimeException("Проверьте дату.");
    }
    return $t->getTimestamp();
}
function crmFilter(array $a): callable
{
    $status = submissionValue($a, "status", 20);
    $agent = submissionValue($a, "agent", 32);
    $q = submissionValue($a, "query", 320);
    $from = crmDate(submissionValue($a, "from", 10));
    $to = crmDate(submissionValue($a, "to", 10));
    if (($status !== "" && !isset(CRM_STATES[$status])) || ($from !== null && $to !== null && $from > $to)) {
        throw new RuntimeException("Проверьте фильтры.");
    }
    $digits = preg_match('/^[+0-9 ()-]+$/D', $q) ? preg_replace("/\D/", "", $q) : "";
    return static function ($r) use ($status, $agent, $from, $to, $digits, $q) {
        if ($status !== "" && $status !== $r["status"]) {
            return false;
        }
        if ($agent !== "" && ($agent === "-" ? "" : $agent) !== $r["assignee"]) {
            return false;
        }
        if (($from !== null && $r["created"] < $from) || ($to !== null && $r["created"] >= $to + 86400)) {
            return false;
        }
        if ($q === "" || ($digits !== "" && str_contains(preg_replace("/\D/", "", $r["phone"]), $digits))) {
            return true;
        }
        return preg_match(
            "~" . preg_quote($q, "~") . "~iu",
            implode("\n", [$r["name"], $r["phone"], $r["message"], $r["form"], $r["path"], $r["id"]]),
        ) === 1;
    };
}
function crmUpdate(PDO $db, array $a, array $team): void
{
    $id = submissionValue($a, "id", 16);
    $stmt = $db->prepare("SELECT payload FROM form_requests WHERE id=?");
    $stmt->execute([$id]);
    $raw = $stmt->fetchColumn();
    $stmt->closeCursor();
    if (!$raw) {
        throw new PageConflict("Заявка удалена или срок хранения истёк.");
    }
    $row = crmRow($raw);
    if (($a["revision"] ?? null) !== $row["revision"]) {
        throw new PageConflict("Заявка изменилась. Скопируйте заметку и обновите список.");
    }
    $status = $a["nextStatus"] ?? null;
    $who = $a["assignee"] ?? null;
    $kind = $a["kind"] ?? "note";
    $text = submissionValue($a, "comment", 2000);
    if (
        !is_string($status) ||
        !isset(CRM_STATES[$status]) ||
        !is_string($kind) ||
        !isset(CRM_CONTACT[$kind]) ||
        preg_match_all("/./us", $text) > 500
    ) {
        throw new RuntimeException("Проверьте статус, тип записи и длину комментария.");
    }
    if (!is_string($who) || ($who !== "" && $who !== $row["assignee"] && !in_array($who, $team, true))) {
        throw new RuntimeException("Выберите доступного сотрудника.");
    }
    $event = ["at" => time(), "user" => actorName(), "kind" => $kind, "comment" => $text];
    foreach (["status" => $status, "assignee" => $who] as $key => $v) {
        if ($row[$key] !== $v) {
            $event[$key] = [$row[$key], $v];
            $row[$key] = $v;
        }
    }
    if ($text === "" && $kind === "note" && !isset($event["status"]) && !isset($event["assignee"])) {
        throw new RuntimeException("Измените поля или добавьте комментарий.");
    }
    if (count($row["timeline"]) >= 100) {
        throw new RuntimeException("Достигнут предел в 100 записей истории.");
    }
    array_unshift($row["timeline"], $event);
    $row["revision"]++;
    $stmt = $db->prepare("UPDATE form_requests SET payload=? WHERE id=? AND payload=? AND expires>?");
    $stmt->execute([j($row), $id, $raw, time()]);
    if (!$stmt->rowCount()) {
        throw new PageConflict("Обновите список заявок.");
    }
    auditEvent("requests-update");
}
function crmCsvLine($stream, array $cells): void
{
    $cells = array_map(static function ($v) {
        $v = preg_replace('/[\r\n\t]+/u', " ", (string) $v);
        return preg_match("/^[\s\p{Z}\p{Cf}]*[=+@\-＝＋＠－]/u", $v) ? "'" . $v : $v;
    }, $cells);
    if (fputcsv($stream, $cells, ";", '"', "", "\r\n") === false) {
        throw new RuntimeException("Ошибка экспорта.");
    }
}
function crmResults(PDO $db, array $a, array $team, bool $export): array
{
    $match = crmFilter($a);
    $page = max(1, min(50, (int) ($a["page"] ?? 1)));
    $total = 0;
    $rows = [];
    $stats = array_fill_keys(array_keys(CRM_STATES), 0);
    $unassigned = 0;
    $agents = $team;
    if ($export) {
        $file = fopen("php://memory", "w+");
        fwrite($file, "\xEF\xBB\xBF");
        crmCsvLine($file, [
            "ID",
            "Создана (UTC)",
            "Статус",
            "Ответственный",
            "Имя",
            "Телефон",
            "Описание",
            "Форма",
            "Страница",
            "Удалить до (UTC)",
        ]);
    }
    $query = $db->prepare("SELECT payload FROM form_requests WHERE expires>? ORDER BY created DESC,id DESC");
    $query->execute([time()]);
    while (($raw = $query->fetchColumn()) !== false) {
        $r = crmRow($raw);
        if ($r["assignee"] !== "" && !in_array($r["assignee"], $agents, true)) {
            $agents[] = $r["assignee"];
        }
        if (!$match($r)) {
            continue;
        }
        $total++;
        $stats[$r["status"]]++;
        if ($r["assignee"] === "") {
            $unassigned++;
        }
        if ($export) {
            crmCsvLine($file, [
                $r["id"],
                gmdate("Y-m-d H:i:s", $r["created"]),
                CRM_STATES[$r["status"]],
                $r["assignee"],
                $r["name"],
                $r["phone"],
                $r["message"],
                $r["form"],
                $r["path"],
                gmdate("Y-m-d H:i:s", $r["expires"]),
            ]);
        } elseif ($total > ($page - 1) * 20 && count($rows) < 20) {
            unset($r["nonce"]);
            $rows[] = $r;
        }
    }
    if ($export) {
        rewind($file);
        $csv = stream_get_contents($file);
        fclose($file);
        auditEvent("requests-export");
        return ["csv" => $csv];
    }
    if (!$rows && $page > 1) {
        return crmResults($db, array_replace($a, ["page" => max(1, (int) ceil($total / 20))]), $team, false);
    }
    return compact("rows", "total", "page", "stats", "unassigned", "team", "agents") + [
        "states" => CRM_STATES,
        "contacts" => CRM_CONTACT,
    ];
}
function crmCount(PDO $db): array
{
    // Support hosts where SQLite has no JSON extension.
    try {
        $q = $db->prepare(
            "SELECT count(*) FROM form_requests WHERE expires>? AND COALESCE(json_extract(payload,'$.status'),'new')='new'",
        );
        $q->execute([time()]);
        return ["count" => (int) $q->fetchColumn()];
    } catch (PDOException $e) {
        if (!str_contains($e->getMessage(), "no such function: json_extract")) {
            throw $e;
        }
        $q = $db->prepare("SELECT payload FROM form_requests WHERE expires>?");
        $q->execute([time()]);
        $count = 0;
        while (($raw = $q->fetchColumn()) !== false) {
            if (crmRow($raw)["status"] === "new") {
                $count++;
            }
        }
        return compact("count");
    }
}
