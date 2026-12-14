<?php
declare(strict_types=1);
// Keep this entry point stable while a compatible release is switched.
$releaseGate = fopen(__FILE__, 'rb');
if (!$releaseGate || !flock($releaseGate, LOCK_SH) || is_file(dirname(__DIR__).'/storage/update.pending')) {
    http_response_code(503);
    header('Retry-After: 60');
    exit('Service CMS — идёт обслуживание сайта.');
}
require dirname(__DIR__).'/entry.php';
