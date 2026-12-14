<?php
declare(strict_types=1);

// An anonymous cache hit only needs the hosting guard and storage access.
const ROOT = __DIR__;
const VERSION = '2.14.3';
require_once ROOT.'/security.php';
const BACKUP_ZIP_LIMIT = 64 * 1024 * 1024;
const BACKUP_JSON_LIMIT = 16 * 1024 * 1024;
const BACKUP_MEDIA_LIMIT = 128 * 1024 * 1024;
const BACKUP_IMAGE_LIMIT = 5_000_000;
const BACKUP_ENTRY_LIMIT = 1600;
require_once ROOT.'/storage.php';
require_once ROOT.'/performance.php';
require_once ROOT."/domain/responsive.php";

/** Pass a fixed operation name. Messages and traces may contain private data. */
function logCmsFailure(string $operation, Throwable $error): void
{
    $kind = match (true) {
        $error instanceof PDOException => 'database',
        $error instanceof JsonException => 'json',
        $error instanceof RuntimeException => 'runtime',
        default => 'internal',
    };
    error_log("Bazaltix CMS: $operation failed ($kind)");
}
