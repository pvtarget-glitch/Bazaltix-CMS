<?php
function serveBackup(): never
{
    $lock = storageLock();
    try {
        assertLegacyBackupBudget();
        $d = readSite();
        if (!validAdminSession($d)) {
            throw new RuntimeException("Сессия устарела.");
        }
        assertStepAtWrite("backup");
    } finally {
        storageUnlock($lock);
    }
    if (!class_exists("ZipArchive")) {
        throw new RuntimeException("Для ZIP установите php8.3-zip.");
    }
    $payload = j(safeData($d, false));
    if (strlen($payload) > 16 * 1024 * 1024) {
        throw new RuntimeException(
            "Объём site.json превышает лимит восстановления 16 МиБ. Используйте полную офлайн-копию storage и uploads.",
        );
    }
    $file = tempnam(ROOT . "/storage", "backup-");
    $zip = new ZipArchive();
    if ($zip->open($file, ZipArchive::OVERWRITE) !== true) {
        unlink($file);
        throw new RuntimeException("Не удалось создать ZIP.");
    }
    if (!$zip->addFromString("site.json", $payload)) {
        $zip->close();
        @unlink($file);
        throw new RuntimeException("Не удалось записать site.json.");
    }
    unset($payload);
    foreach ($d["media"] as $m) {
        $p = imagePath($m["path"]);
        if (!$p || !is_file(ROOT . "/public" . $p) || is_link(ROOT . "/public" . $p)) {
            $zip->close();
            @unlink($file);
            throw new RuntimeException(
                "Резервная копия не создана: файл медиатеки отсутствует или недопустим.",
            );
        }
        if (!$zip->addFile(ROOT . "/public" . $p, ltrim($p, "/"))) {
            $zip->close();
            @unlink($file);
            throw new RuntimeException("Не удалось добавить файл в архив.");
        }
    }
    if (!$zip->close()) {
        @unlink($file);
        throw new RuntimeException("Не удалось завершить архив.");
    }
    header("Content-Type: application/zip");
    header('Content-Disposition: attachment; filename="service-cms-backup-' . date("Y-m-d") . '.zip"');
    auditEvent("backup");
    readfile($file);
    unlink($file);
    exit();
}
