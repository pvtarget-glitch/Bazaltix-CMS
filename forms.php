<?php
declare(strict_types=1);

// Form definitions are content. Personal submissions never enter site state,
// history, public projections, the normal content ZIP or the global search.
function legalDefaults(array $x): array
{
    return $x + [
        "ownerEmail" => "",
        "privacyEmail" => "",
        "logRetention" => "",
        "consentText" => "",
        "formsEnabled" => "no",
        "formsReview" => "",
        "retentionDays" => "30",
    ];
}
function normalizeLegal(array $x): array
{
    $x = legalDefaults($x);
    foreach (["ownerEmail", "privacyEmail"] as $k) {
        $x[$k] = s($x[$k], 254);
        if ($x[$k] !== "" && !filter_var($x[$k], FILTER_VALIDATE_EMAIL)) {
            throw new RuntimeException("Укажите корректный адрес электронной почты.");
        }
    }
    $x["logRetention"] = s($x["logRetention"], 500);
    $x["consentText"] = s($x["consentText"], 8000);
    $x["formsEnabled"] = $x["formsEnabled"] === "yes" ? "yes" : "no";
    $x["formsReview"] = $x["formsReview"] === "ПРОВЕРЕНО" ? "ПРОВЕРЕНО" : "";
    if (
        !preg_match('/^[0-9]{1,2}$/D', (string) $x["retentionDays"]) ||
        (int) $x["retentionDays"] < 1 ||
        (int) $x["retentionDays"] > 90
    ) {
        throw new RuntimeException("Срок хранения заявок: от 1 до 90 дней.");
    }
    $x["retentionDays"] = (string) (int) $x["retentionDays"];
    return $x;
}
// Legal completeness is advisory; actual transport and storage gates stay in force.
function formsReady(array $x): bool
{
    return ($x["formsEnabled"] ?? "no") === "yes" &&
        (int) ($x["retentionDays"] ?? 0) >= 1 &&
        (int) $x["retentionDays"] <= 90;
}
function formDocumentsReady(array $x): bool
{
    return trim($x["privacy"] ?? "") !== "" && trim($x["consentText"] ?? "") !== "";
}
function formAccepts(array $x, ?bool $local = null): bool
{
    return formsReady($x) && (($local ?? localDevelopment() || PHP_SAPI === "cli") || formDocumentsReady($x));
}
function effectiveConsent(array $x): string
{
    return trim($x["consentText"] ?? "") !== ""
        ? $x["consentText"]
        : "Даю согласие на обработку указанных в этой форме данных для рассмотрения заявки и связи со мной. Это базовый текст для локальной проверки; не вводите реальные данные.";
}
function formConfigDigest(array $x, array $b): string
{
    return hash(
        "sha256",
        j([
            $x["provider"],
            $x["status"],
            $x["inn"],
            $x["registration"],
            $x["address"],
            $x["privacyEmail"],
            $x["ownerEmail"],
            $x["privacy"],
            effectiveConsent($x),
            $x["retentionDays"],
            $b["title"],
            $b["text"],
            $b["formName"] ?? false,
            $b["formMessage"] ?? false,
        ]),
    );
}
function formKey(array $d): string
{
    return $d["publicAuthFingerprint"] ?? (!empty($d["auth"]) ? ownerFingerprint($d) : "");
}
function formToken(array $d, array $p, array $b, int $at, string $nonce): string
{
    return hash_hmac(
        "sha256",
        j([$p["id"], $b["id"], pagePath($p, $d), formConfigDigest($d["settings"], $b), $at, $nonce]),
        formKey($d),
    );
}
function publishedForm(array $d, string $pid, string $bid): ?array
{
    foreach (publicPages($d) as $p) {
        if ($p["id"] === $pid) {
            if(isset($p["showcase"]["sku"])){
                foreach(offers($p["showcase"]) as $offer){
                    $form=offerForm($p,$offer);
                    if($form["id"]===$bid){
                        $p["showcase"]=$offer;
                        return [$p,$form];
                    }
                }
                return null;
            }
            foreach ($p["blocks"] as $placement) {
                $b = resolveSharedBlock($placement, $d);
                if ($b && $b["id"] === $bid && $b["visible"] && $b["type"] === "form" && empty($b["formsId"])) {
                    return [$p, $b];
                }
            }
            break;
        }
    }
    return null;
}
function renderRequestForm(array $b, array $p, array $d, bool $preview): void
{
    $x = $d["settings"];
    $id = $b['formsId'] ?? '';
    if ($id !== '') {
        $catalog = bzFormsCatalog();
        $title = $catalog['forms'][$id] ?? '';
        if (!$preview && $title==='') return;
        echo '<section class="section request-form"' . ($preview?' data-edit-block="'.e($b['id']).'"':'') . '><div class="section-body">';
        if ($b['title']!=='') echo '<h2>'.e($b['title']).'</h2>';
        if ($b['text']!=='') echo '<p class="prose">'.e($b['text']).'</p>';
        if ($preview) {
            echo '<p>Bazaltix Forms · '.e($title ?: 'Форма отсутствует в каталоге').'</p>';
        } else {
            $link = e($catalog['origin'].'/f/'.$id);
            echo '<iframe data-bz-forms loading="lazy" referrerpolicy="no-referrer" width="100%" height="740" style="border:0" title="'.e($title).'" src="'.$link.'"></iframe>';
            echo '<a href="'.$link.'" target="_blank" rel="noopener noreferrer">Открыть форму отдельно</a>';
        }
        echo '</div></section>';
        return;
    }
    if (!$preview && (!formsReady($x) || formKey($d) === "" || db() === null)) {
        return;
    }
    if (!$preview && !formAccepts($x)) {
        echo '<section class="section request-form bg-' .
            e($b["bg"]) .
            '"><div class="section-body"><h2>' .
            e($b["title"] ?: "Оставить заявку") .
            "</h2><p>Приём заявок временно недоступен.</p></div></section>";
        return;
    }
    echo '<section class="section request-form bg-' .
        e($b["bg"]) .
        '"' .
        ($preview ? ' data-edit-block="' . e($b["id"]) . '"' : "") .
        '><div class="section-body"><h2' .
        ($preview ? ' data-edit-field="title"' : "") .
        ">" .
        e($b["title"] ?: "Оставить заявку") .
        "</h2>";
    if ($b["text"]) {
        echo '<p class="prose"' . ($preview ? ' data-edit-field="text"' : "") . ">" . e($b["text"]) . "</p>";
    }
    if ($preview) {
        echo "<p>Предпросмотр: отправка недоступна. " .
            (formsReady($x)
                ? "Форма включена. На публичном хостинге необходимы политика и отдельное согласие."
                : "Формы выключены в настройках.") .
            "</p><fieldset disabled>";
    } else {
        $at = time();
        $nonce = bin2hex(random_bytes(16));
        echo '<form method="post" action="/?submit-form=1" autocomplete="on">';
        foreach (
            [
                "page" => $p["id"],
                "block" => $b["id"],
                "issued" => (string) $at,
                "nonce" => $nonce,
                "signature" => formToken($d, $p, $b, $at, $nonce),
            ]
            as $k => $v
        ) {
            echo '<input type="hidden" name="' . e($k) . '" value="' . e($v) . '">';
        }
        echo '<div hidden aria-hidden="true"><label>Оставьте пустым<input name="website" tabindex="-1" autocomplete="off"></label></div>';
    }
    if ($b["formName"] ?? false) {
        echo '<label>Имя (необязательно)<input name="name" autocomplete="given-name" maxlength="100"></label>';
    }
    echo '<label>Телефон для связи<input type="tel" name="phone" autocomplete="tel" required maxlength="30"></label>';
    if ($b["formMessage"] ?? false) {
        echo '<label>Краткое описание неисправности (необязательно)<textarea name="message" maxlength="500" rows="3"></textarea></label><p>Не указывайте адрес, документы, медицинские и иные лишние сведения.</p>';
    }
    echo "<p>Передаваемые данные: телефон" .
        ($b["formName"] ?? false ? ", имя" : "") .
        ($b["formMessage"] ?? false ? ", описание неисправности" : "") .
        '.</p><p><a href="/legal#privacy" target="_blank" rel="noopener">Политика обработки персональных данных</a></p><details class="consent-document" open><summary>Отдельное согласие на обработку персональных данных</summary><p class="prose">' .
        e(effectiveConsent($x)) .
        '</p></details><label class="request-check"><input type="checkbox" name="consent" value="yes" required> Даю согласие на обработку персональных данных для рассмотрения этой заявки.</label><button class="btn" type="submit">' .
        e($b["buttonLabel"] ?: "Отправить заявку") .
        "</button>";
    echo ($preview ? "</fieldset>" : "</form>") . "</div></section>";
}
function submissionValue(array $post, string $key, int $max): string
{
    $v = $post[$key] ?? "";
    if (
        !is_string($v) ||
        strlen($v) > $max ||
        !preg_match("//u", $v) ||
        preg_match('/[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]/', $v)
    ) {
        throw new RuntimeException("Проверьте поля заявки.");
    }
    return trim($v);
}
function validateRequest(array $post, array $d, int $now): array
{
    if (!formAccepts($d["settings"]) || formKey($d) === "") {
        throw new RuntimeException("Приём заявок отключён.");
    }
    $pid = submissionValue($post, "page", 16);
    $bid = submissionValue($post, "block", 16);
    $pair = publishedForm($d, $pid, $bid);
    if (!$pair) {
        throw new RuntimeException("Форма недоступна.");
    }
    [$p, $b] = $pair;
    $issued = submissionValue($post, "issued", 12);
    $nonce = submissionValue($post, "nonce", 32);
    $sig = submissionValue($post, "signature", 64);
    if (
        !ctype_digit($issued) ||
        (int) $issued > $now ||
        $now - (int) $issued > 7200 ||
        !preg_match('/^[a-f0-9]{32}$/D', $nonce) ||
        !hash_equals(formToken($d, $p, $b, (int) $issued, $nonce), $sig)
    ) {
        throw new RuntimeException("Форма устарела. Обновите страницу.");
    }
    if (submissionValue($post, "website", 200) !== "" || submissionValue($post, "consent", 3) !== "yes") {
        throw new RuntimeException("Необходимо отдельное согласие.");
    }
    $phone = submissionValue($post, "phone", 30);
    $digits = preg_replace("/[^0-9]/", "", $phone);
    if (!preg_match('/^\+?[0-9 ()-]+$/D', $phone) || strlen($digits) < 10 || strlen($digits) > 15) {
        throw new RuntimeException("Проверьте телефон.");
    }
    $name = $b["formName"] ?? false ? submissionValue($post, "name", 400) : "";
    $message = $b["formMessage"] ?? false ? submissionValue($post, "message", 2000) : "";
    if (preg_match_all("/./us", $name) > 100 || preg_match_all("/./us", $message) > 500) {
        throw new RuntimeException("Слишком длинное поле.");
    }
    $x = $d["settings"];
    $product = $p["showcase"] ?? [];
    return [
        ...isset($product["sku"])
            ? [
                "product" => array_intersect_key(
                    $product,
                    array_flip(["id", "title", "sku", "price", "stock"]),
                ),
            ]
            : [],
        "id" => id(),
        "created" => $now,
        "expires" => $now + (int) $x["retentionDays"] * 86400,
        "nonce" => hash("sha256", $nonce),
        "page" => $p["id"],
        "path" => pagePath($p, $d),
        "form" => $b["title"] ?: "Заявка",
        "phone" => $phone,
        "name" => $name,
        "message" => $message,
        "operator" => $x["provider"],
        "fields" => array_values(
            array_filter([
                "phone",
                $b["formName"] ?? false ? "name" : null,
                $b["formMessage"] ?? false ? "message" : null,
            ]),
        ),
        "consent" => effectiveConsent($x),
        "consentHash" => formConfigDigest($x, $b),
        "retentionDays" => (int) $x["retentionDays"],
    ];
}
function requestDb(): PDO
{
    $db = db();
    if (!$db) {
        throw new RuntimeException("Заявки доступны только с SQLite.");
    }
    $db->exec(
        "PRAGMA secure_delete=ON; CREATE TABLE IF NOT EXISTS form_requests (id TEXT PRIMARY KEY, nonce TEXT NOT NULL UNIQUE, created INTEGER NOT NULL, expires INTEGER NOT NULL, payload TEXT NOT NULL); CREATE INDEX IF NOT EXISTS form_requests_expiry ON form_requests(expires); CREATE INDEX IF NOT EXISTS form_requests_created ON form_requests(created); CREATE TABLE IF NOT EXISTS form_receipts (nonce TEXT PRIMARY KEY, created INTEGER NOT NULL, expires INTEGER NOT NULL); CREATE INDEX IF NOT EXISTS form_receipts_expiry ON form_receipts(expires); CREATE INDEX IF NOT EXISTS form_receipts_created ON form_receipts(created);",
    );
    return $db;
}
function pruneRequests(PDO $db, int $now): int
{
    $q = $db->prepare("DELETE FROM form_requests WHERE expires<=?");
    $q->execute([$now]);
    $n = $q->rowCount();
    $q = $db->prepare("DELETE FROM form_receipts WHERE expires<=?");
    $q->execute([$now]);
    return $n;
}
function acceptRequest(array $post): void
{
    $db = db();
    if (!$db) {
        throw new RuntimeException("Заявки доступны только с SQLite.");
    }
    $lock = storageLock();
    try {
        $d = readPublicSite();
        $row = validateRequest($post, $d, time());
        $db = requestDb();
        $db->beginTransaction();
        try {
            pruneRequests($db, time());
            $q = $db->prepare("SELECT count(*) FROM form_receipts WHERE created>=?");
            $q->execute([time() - 60]);
            if (
                (int) $q->fetchColumn() >= 15 ||
                (int) $db->query("SELECT count(*) FROM form_requests")->fetchColumn() >= 1000
            ) {
                throw new RuntimeException("Приём заявок временно ограничен. Позвоните исполнителю.");
            }
            $q = $db->prepare("SELECT 1 FROM form_receipts WHERE nonce=?");
            $q->execute([$row["nonce"]]);
            if ($q->fetchColumn()) {
                throw new RuntimeException("Заявка уже принята.");
            }
            $q = $db->prepare(
                "INSERT INTO form_requests(id,nonce,created,expires,payload) VALUES(?,?,?,?,?)",
            );
            $q->execute([$row["id"], $row["nonce"], $row["created"], $row["expires"], j($row)]);
            $q = $db->prepare("INSERT INTO form_receipts(nonce,created,expires) VALUES(?,?,?)");
            $q->execute([$row["nonce"], $row["created"], time() + 7201]);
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
    enqueueNotice("request-new");
    if (
        !empty($d["analyticsEnabled"]) &&
        is_string($post["metrics"] ?? null) &&
        strlen($post["metrics"]) <= 1800
    ) {
        try {
            $metrics = json_decode($post["metrics"], true, 4);
            if (is_array($metrics)) {
                statsCollect(["page" => $row["page"]] + $metrics, true);
            }
        } catch (Throwable) {
            error_log("Bazaltix CMS: analytics unavailable");
        }
    }
}
function requestAdmin(string $action, array $a): array
{
    $db = db();
    if (!$db) {
        throw new RuntimeException("Заявки доступны только с SQLite.");
    }
    $lock = storageLock();
    try {
        $d = readActiveSite();
        if (!validAdminSession($d)) {
            throw new RuntimeException("Сессия устарела.");
        }
        assertStepAtWrite($action);
        if (!userAllows($d, $action)) {
            throw new RuntimeException("Недостаточно прав.");
        }
        $db = requestDb();
        if ($action === "requests-count") {
            return crmCount($db);
        }
        pruneRequests($db, time());
        if ($action === "requests-delete") {
            $rid = s($a["id"] ?? "");
            if (!preg_match('/^[a-f0-9]{16}$/D', $rid)) {
                throw new RuntimeException("Некорректная заявка.");
            }
            $q = $db->prepare("SELECT payload FROM form_requests WHERE id=?");
            $q->execute([$rid]);
            $raw = $q->fetchColumn();
            $q->closeCursor();
            if (!$raw || crmRow($raw)["revision"] !== ($a["revision"] ?? 0)) {
                throw new PageConflict("Заявка была изменена или удалена. Обновите список перед удалением.");
            }
            $q = $db->prepare("DELETE FROM form_requests WHERE id=? AND payload=?");
            $q->execute([$rid, $raw]);
            if (!$q->rowCount()) {
                throw new PageConflict("Обновите список заявок.");
            }
            auditEvent("request-delete");
            return ["ok" => true];
        }
        if ($action === "requests-purge") {
            $db->exec("DELETE FROM form_requests");
            auditEvent("requests-purge");
            return ["ok" => true];
        }
        $team = crmTeam($d);
        if ($action === "requests-update") {
            crmFilter($a);
            crmUpdate($db, $a, $team);
        }
        return crmResults($db, $a, $team, $action === "requests-export");
    } finally {
        storageUnlock($lock);
    }
}
function handleRequestPost(): never
{
    header("Cache-Control: no-store");
    header("X-Robots-Tag: noindex, nofollow");
    if ($_SERVER["REQUEST_METHOD"] !== "POST") {
        http_response_code(405);
        header("Allow: POST");
        exit();
    }
    $ok = false;
    $message = "Не удалось принять заявку. Обновите страницу или позвоните исполнителю.";
    try {
        if (
            (int) ($_SERVER["CONTENT_LENGTH"] ?? 0) > 12000 ||
            !str_starts_with(
                strtolower($_SERVER["CONTENT_TYPE"] ?? ""),
                "application/x-www-form-urlencoded",
            ) ||
            ($_SERVER["HTTP_SEC_FETCH_SITE"] ?? "") === "cross-site"
        ) {
            throw new RuntimeException("Недействительный запрос.");
        }
        $origin = $_SERVER["HTTP_ORIGIN"] ?? "";
        $x = readPublicSite()["settings"];
        if ($origin !== "" && !localDevelopment() && !hash_equals(baseUrl($x["baseUrl"]), $origin)) {
            throw new RuntimeException("Недействительный источник запроса.");
        }
        acceptRequest($_POST);
        $ok = true;
        $message = "Заявка принята. Ожидайте звонка.";
    } catch (Throwable $e) {
        http_response_code(400);
    }
    head($ok ? "Заявка принята" : "Заявка не отправлена");
    echo '<main class="wrap"><h1>' .
        e($message) .
        '</h1><a href="/">Вернуться на сайт</a></main></body></html>';
    exit();
}
