<?php
/** Schedule daily under the hosting account; do not expose via web. */
if (PHP_SAPI !== "cli") {
    exit(1);
}
require dirname(__DIR__) . "/core.php";
try {
    if (!db()) {
        throw new RuntimeException("SQLite required");
    }
    $lock = storageLock();
    try {
        $db = requestDb();
        $n = pruneRequests($db, time());
        if (
            $db
                ->query("SELECT 1 FROM sqlite_master WHERE type='table' AND name='traffic_daily'")
                ->fetchColumn()
        ) {
            statsPrune($db);
        }
        echo "Expired requests removed: $n\n";
    } finally {
        storageUnlock($lock);
    }
} catch (Throwable $e) {
    fwrite(STDERR, "Request cleanup failed. Check SQLite and storage permissions.\n");
    exit(1);
}
