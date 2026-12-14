<?php
declare(strict_types=1);

function writeContentBackup(string $file, array $site): void
{
    $payload = j(safeData($site, false));
    if (strlen($payload) > BACKUP_JSON_LIMIT) {
        throw new RuntimeException("Объём site.json превышает лимит восстановления 16 МиБ. Используйте офлайн-копию.");
    }
    if (count($site['media']) + 1 > BACKUP_ENTRY_LIMIT) {
        throw new RuntimeException("Слишком много файлов для восстановления из ZIP. Используйте офлайн-копию.");
    }
    $zip = new ZipArchive();
    if ($zip->open($file, ZipArchive::OVERWRITE) !== true) {
        throw new RuntimeException("Не удалось создать ZIP.");
    }
    try {
        if (!$zip->addFromString('site.json', $payload)) {
            throw new RuntimeException("Не удалось записать site.json.");
        }
        unset($payload);
        $total = 0;
        foreach ($site['media'] as $entry) {
            $path = imagePath($entry['path']);
            $source = ROOT . '/public' . $path;
            if (!$path || is_link($source) || !is_file($source)) {
                throw new RuntimeException("Файл медиатеки отсутствует или недопустим. Проверьте медиатеку.");
            }
            $size = filesize($source);
            if ($size === false || $size > BACKUP_IMAGE_LIMIT || ($total += $size) > BACKUP_MEDIA_LIMIT) {
                throw new RuntimeException("Размер изображений превышает лимит восстановления ZIP. Используйте офлайн-копию.");
            }
            if (!$zip->addFile($source, ltrim($path, '/'))) {
                throw new RuntimeException("Не удалось добавить файл в архив.");
            }
        }
        // ZipArchive reads queued files at close. Keep the write lock until then.
        if (!$zip->close()) {
            throw new RuntimeException("Не удалось завершить архив.");
        }
    } finally {
        unset($zip);
    }
    clearstatcache(true, $file);
    $size = filesize($file);
    if (!$size || $size > BACKUP_ZIP_LIMIT) {
        throw new RuntimeException("Архив не помещается в лимит восстановления 64 МиБ. Используйте офлайн-копию.");
    }
}

function serveBackup(): never
{
    if (!class_exists('ZipArchive')) {
        throw new RuntimeException("Для ZIP установите расширение PHP ZipArchive.");
    }
    $file = null;
    $cleanup = static function () use (&$file): void {
        if (is_string($file) && (!file_exists($file) || @unlink($file))) {
            $file = null;
        }
    };
    try {
        $lock = storageLock();
        try {
            assertLegacyBackupBudget();
            $site = readSite();
            if (!validAdminSession($site)) {
                throw new RuntimeException("Сессия устарела.");
            }
            assertStepAtWrite('backup');
            $file = tempnam(ROOT . '/storage', 'backup-');
            if (!$file || dirname($file) !== ROOT . '/storage') {
                throw new RuntimeException("Не удалось создать временный файл в storage.");
            }
            register_shutdown_function($cleanup);
            writeContentBackup($file, $site);
        } finally {
            storageUnlock($lock);
        }
        unset($site);
        auditEvent('backup');
        header('Content-Type: application/zip');
        header('Content-Disposition: attachment; filename="bazaltix-cms-backup-' . date('Y-m-d') . '.zip"');
        readfile($file);
    } finally {
        $cleanup();
    }
    exit();
}
