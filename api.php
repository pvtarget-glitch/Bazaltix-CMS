<?php
require_once __DIR__ . "/readiness.php";
require_once ROOT . "/api/responses.php";
require_once ROOT . "/api/crm.php";
require_once ROOT . "/api/diagnostics.php";
require_once ROOT . "/api/scope.php";
require_once ROOT . "/api/settings.php";
require_once ROOT . "/api/upload.php";
require_once ROOT . "/api/backup.php";
require_once ROOT . "/api/product-batch.php";
require_once ROOT . "/api/appearance-actions.php";
require_once ROOT . "/api/pages-actions.php";
require_once ROOT . "/api/categories-actions.php";
require_once ROOT . "/api/catalog-actions.php";
require_once ROOT . "/api/navigation-actions.php";
require_once ROOT . "/api/media-actions.php";
require_once ROOT . "/api/mutations.php";
function runApi(?array $snapshot = null): never
{
    if (empty($_SESSION["ok"])) {
        reply(["error" => "Требуется вход"], 401);
    }
    $action = s($_GET["api"] ?? "");
    if (str_starts_with($action,'update-')) require_once ROOT.'/api/updates.php';
    if (!userAllows($GLOBALS["d"], $action)) {
        reply(["error" => "Недостаточно прав."], 403);
    }
    if($action==='industry-list' && $_SERVER['REQUEST_METHOD']==='GET')reply(['items'=>array_map(fn($r)=>array_slice($r,0,6),industries())]);
    if ($action === "modules-list"  && $_SERVER["REQUEST_METHOD"] === "GET") reply(moduleReport($GLOBALS["d"]));
    if ($action === "products-list" && $_SERVER["REQUEST_METHOD"] === "GET") {
        reply(productReport($GLOBALS["d"])+["fields"=>SHEET_FIELDS]);
    }
    if ($action === "users-list" && $_SERVER["REQUEST_METHOD"] === "GET") {
        reply(staffList());
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "state") {
        reply(editorState(null, $snapshot));
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "diagnostics") {
        reply(hostingDiagnostics(readActiveSite()));
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "readiness") {
        reply(releaseReadiness(readActiveSite()));
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "factor-status") {
        $d = readActiveSite();
        reply([
            "enabled" => secondFactorEnabled($d),
            "remaining" => count(actorCredentials($d)["twoFactor"]["recovery"] ?? []),
        ]);
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "price-audit") {
        try {
            reply(["events" => priceJournalRead()]);
        } catch (Throwable $e) {
            reply(["error" => "Журнал цен недоступен."], 503);
        }
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "session-status") {
        try {
            reply(sessionOverview());
        } catch (Throwable $e) {
            reply(["error" => "Реестр сессий недоступен."], 503);
        }
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "notification-status") {
        reply(noticeStatus());
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "notification-settings") {
        try {
            reply(noticeSettings());
        } catch (Throwable $e) {
            reply(
                ["error" => "Конфигурация оповещений недоступна. Проверьте закрытый файл на сервере."],
                503,
            );
        }
    }
    if ($_SERVER["REQUEST_METHOD"] === "GET" && $action === "audit") {
        try {
            reply(["events" => auditRead()]);
        } catch (Throwable $e) {
            error_log("Bazaltix CMS: audit read failed");
            reply(["error" => "Журнал недоступен."], 500);
        }
    }
    if (
        $_SERVER["REQUEST_METHOD"] !== "POST" ||
        !hash_equals($_SESSION["csrf"], $_SERVER["HTTP_X_CSRF_TOKEN"] ?? "")
    ) {
        reply(["error" => "Недействительный запрос"], 403);
    }
    try {
        if ($action === "step-confirm") {
            reply(issueStepGrant(jsonInput()));
        }
        if ($action === "settings") {
            $input = jsonInput();
            $oldSettings = readActiveSite()["settings"];
            $v = $input["data"] ?? [];
            if (!is_array($v)) {
                throw new RuntimeException("Неверные данные.");
            }
            $contact = contactSettingsChanged($oldSettings, normalizedSettingsUpdate($oldSettings, $v));
        } else {
            $contact = false;
        }
        if (stepRequired($action, $contact) && !trustedAllows($action, $contact)) {
            $binding = stepBinding($action);
            if (!consumeStepGrant($action, $binding)) {
                reply(
                    [
                        "error" => "Подтвердите операцию.",
                        "binding" => $binding,
                        "factor" => secondFactorEnabled(readActiveSite()),
                    ],
                    428,
                );
            }
        }
        if ($action==='media-clean') {require_once ROOT.'/api/cleanup.php'; cleanUnusedMedia(jsonInput());}
        if (str_starts_with($action,'update-')) serveUpdate($action);
        if (in_array($action, ["notifications-save", "notifications-test", "notifications-dispatch"], true)) {
            reply(manageNotices($action, jsonInput()));
        }
        if ($action === 'industry-add')reply(industryDrafts(jsonInput()));
        if ($action === "modules-save") reply(saveModules(jsonInput()));
        if ($action === "products-read") reply(sheetRead());
        if ($action === "products-preview") reply(batchPlan(readActiveSite(),jsonInput())[1]);
        if ($action === "products-export") sheetExport(productData(readActiveSite()),s(jsonInput()["format"]??""));
        if ($action === "products-save") {
            $input=jsonInput();
            reply((($input["kind"]??"")==="batch"?batchApply($input):productChange($input))+["fields"=>SHEET_FIELDS]);
        }
        if ($action === "analytics-report") {
            reply(statsReport((int) (jsonInput()["days"] ?? 7)));
        }
        if ($action === "analytics-control") {
            reply(statsControl(jsonInput()));
        }
        if ($action === "users-save") {
            reply(saveStaff(jsonInput()));
        }
        if ($action === "emergency-lock") {
            changeEmergencyLock(true, true);
            reply(["ok" => true, "logout" => true]);
        }
        if (in_array($action, ["session-revoke","session-revoke-all","security-policy","trusted-start","trusted-stop"], true)) {
            reply(manageSessions($action, jsonInput()));
        }
        if ($action === "cache-control") {
            $op = jsonInput()["operation"] ?? "";
            if (!in_array($op, ["enable", "disable", "clear"], true)) {
                throw new RuntimeException("Неизвестная команда кеша.");
            }
            if (!validAdminSession(readActiveSite())) {
                throw new RuntimeException("Войдите заново.");
            }
            $report = cacheReport($op);
            auditEvent("cache-" . $op);
            reply(["performance" => $report]);
        }
        if ($action === "history") {
            $a = jsonInput();
            reply(["history" => readOwnerHistory(s($a["kind"] ?? ""), s($a["id"] ?? ""))]);
        }
        if ($action === "media-usage") {
            $images=imageOverview($GLOBALS["d"]["media"],true);
            if(actorName()==="owner"){
                $list=json_decode(file_get_contents(ROOT.'/INTEGRITY.json'),true,32,JSON_THROW_ON_ERROR)['files'];
                foreach($GLOBALS['d']['media'] as $m) if(isset($images['rows'][$m['id']]))
                    $images['rows'][$m['id']]['removable']=!isset($list['public'.$m['path']]);
            }
            reply(["usage"=>archiveMediaUsage(), "images"=>$images]);
        }
        if ($action === "image-prepare") {
            $input=jsonInput();
            $site=readActiveSite();
            if (actorName()!=="owner" || !validAdminSession($site)) reply(["error"=>"Нет доступа."],403);
            $item=byId($site["media"],s($input["id"]??""));
            if (!$item) throw new RuntimeException("Файл не найден.");
            $old=imageCopies($item["path"]);
            $info=buildImageCopies($item["path"]);
            if ($info!==$old && $info["copies"]) invalidateImagePages();
            reply(["count"=>count($info["copies"])]);
        }
        if ($action === "backup-check") {
            require_once ROOT . "/restore.php";
            reply(["checked" => restoreBackup($_FILES["backup"] ?? null, true)]);
        }
        if ($action === "restore") {
            require_once ROOT . "/restore.php";
            $diff = [];
            $restored = restoreBackup($_FILES["backup"] ?? null, false, $diff);
            auditEvent("restore");
            priceJournalWrite($diff, "restore");
            reply(["state" => editorState($restored)]);
        }
        if ($action === "upload") {
            serveUpload();
        }
        $a = jsonInput();
        if (
            in_array(
                $action,
                [
                    "requests-list",
                    "requests-count",
                    "requests-update",
                    "requests-export",
                    "requests-delete",
                    "requests-purge",
                ],
                true,
            )
        ) {
            try {
                $result = requestAdmin($action, $a);
                if ($action === "requests-export") {
                    header("Content-Type: text/csv; charset=utf-8");
                    header(
                        'Content-Disposition: attachment; filename="requests-' . gmdate("Y-m-d") . '.csv"',
                    );
                    echo $result["csv"];
                    exit();
                }
                reply($result);
            } catch (PDOException $e) {
                error_log("Bazaltix CMS: request storage failed");
                reply(["error" => "Хранилище заявок недоступно."], 500);
            }
        }
        if (in_array($action, ["factor-start", "factor-enable", "factor-disable"], true)) {
            reply(factorSettings($action, $a));
        }
        if ($action === "password-change") {
            changeAdminPassword($a);
            reply(["ok" => true]);
        }
        if ($action === "preview") {
            $d = readActiveSite();
            $p = cleanPage($a["page"] ?? [], $d, s($a["id"] ?? "") ?: id());
            if (($a["assistant"] ?? false) === true) {
                $notes = pageAdvice($p, $d, assistantRoutes($d));
                try {
                    checkPath($p, $d, $p['id']);
                } catch (RuntimeException $error) {
                    array_unshift($notes, ['message'=>$error->getMessage(), 'field'=>'slug','block'=>-1,'item'=>-1]);
                }
                ob_start();
                try {
                    renderPage($p, $d, true);
                    $html = ob_get_contents();
                } finally {
                    ob_end_clean();
                }
                reply(['notes'=>$notes, 'html'=>$html]);
            }
            header("Content-Type: text/html; charset=utf-8");
            if (actorName()==='owner' && is_array($a['appearance']??null)) {
                $d['settings']=normalizedSettingsUpdate($d['settings'],$a['appearance']);
            }
            renderPage($p, $d, true);
            exit();
        }
        if ($action === "backup") {
            serveBackup();
        }
        $savedId = null;
        $priceDiff = [];
        $menusChanged = false;
        $d = mutate(function ($d) use ($a, $action, &$priceDiff, &$savedId, &$menusChanged) {
            if (!validAdminSession($d)) {
                throw new RuntimeException("Сессия устарела. Войдите заново.");
            }
            assertStepAtWrite($action);
            $before = oldRoutes($d);
            $priceBefore = priceAuditSnapshot($d);
            $rid = s($a["id"] ?? "");
            $v = $a["data"] ?? [];
            if (!is_array($v)) {
                throw new RuntimeException("Неверные данные.");
            }
            if (
                $rid !== "" &&
                in_array($action, ["page-save", "page-publish", "page-unpublish", "page-delete"], true)
            ) {
                checkPageRevision(byId($d["pages"], $rid), $a);
            }
            $previous = array_column($d["pages"], null, "id");
            if ($action === "seo-save") {
                $row = $previous[$rid] ?? null;
                if (!$row || !isset($a["revision"]) || array_diff(array_keys($v), ["seo", "description"])) {
                    throw new RuntimeException("Проверьте поля SEO.");
                }
                checkPageRevision($row, $a);
                $clean = cleanPage(array_replace($row["draft"], $v), $d, $rid);
                $i = idx($d["pages"], $rid);
                $draft = array_replace($row["draft"], array_intersect_key($clean, $v));
                if ($draft !== $row["draft"]) {
                    array_unshift($d["pages"][$i]["history"], ["at" => gmdate("c"), "page" => $row["draft"]]);
                    $d["pages"][$i]["history"] = array_slice($d["pages"][$i]["history"], 0, 15);
                    $d["pages"][$i]["draft"] = $draft;
                }
            } else {
                if ($action === "settings" && isset($a["siteRev"]) && $a["siteRev"] !== $d["rev"]) {
                    throw new RuntimeException("Сайт изменился в другой вкладке. Сохраните черновик и загрузите актуальные настройки.");
                }
                applyEditorAction($d, $action, $rid, $v, $savedId);
            }
            foreach ($d["pages"] as &$row) {
                $old = $previous[$row["id"]] ?? null;
                if (
                    isset($old["updatedBy"], $row["history"][0]) &&
                    $row["draft"] !== $old["draft"] &&
                    $row["history"][0]["page"] === $old["draft"]
                ) {
                    $row["history"][0]["updatedBy"] = $old["updatedBy"];
                }
                if (!$old || $row["draft"] !== $old["draft"] || $row["published"] !== $old["published"]) {
                    $row["updatedBy"] = actorName();
                }
            }
            unset($row);
            $priceDiff = priceAuditDiff($priceBefore, priceAuditSnapshot($d));
            $next = trackRedirects(pruneCategoryMenus($d), $before);
            $menusChanged = $d["categoryMenus"] !== $next["categoryMenus"];
            return $next;
        }, editorScope($action, $a));
        auditEvent($action);
        priceJournalWrite($priceDiff, $action);
        if (
            compactApi() &&
            ($a["partial"] ?? false) === true &&
            ($a["siteRev"] ?? null) === $d["rev"] - 1 &&
            in_array($action, ["price-save", "price-delete"], true)
        ) {
            $id = s($a["id"] ?? "");
            $price = $action === "price-delete" ? null : ($id ? byId($d["prices"], $id) : end($d["prices"]));
            reply(["price" => $price, "rev" => $d["rev"]]);
        }
        if (
            compactApi() &&
            $savedId &&
            ($a["partial"] ?? false) === true &&
            ($a["siteRev"] ?? null) === $d["rev"] - 1 &&
            in_array($action, ["page-save", "page-publish"], true)
        ) {
            $row = byId($d["pages"], $savedId);
            $row["history"] = [];
            $result = ["page" => editorRow($row), "rev" => $d["rev"]];
            if ($action === "page-publish") {
                $result["redirects"] = $d["redirects"];
            }
            if ($menusChanged) {
                $result["categoryMenus"] = $d["categoryMenus"];
            }
            reply($result);
        }
        reply(["state" => editorState($d), "savedId" => $savedId]);
    } catch (PageConflict $e) {
        reply(["error" => $e->getMessage()], 409);
    } catch (PDOException $e) {
        error_log((string) $e);
        reply(["error" => "Ошибка хранилища."], 500);
    } catch (RuntimeException | JsonException $e) {
        reply(["error" => $e->getMessage()], 400);
    } catch (Throwable $e) {
        error_log((string) $e);
        reply(["error" => "Ошибка сервера. Проверьте журналы и права доступа."], 500);
    }
}
