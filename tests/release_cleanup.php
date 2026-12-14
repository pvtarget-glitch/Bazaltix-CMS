<?php
declare(strict_types=1);
require_once dirname(__DIR__).'/api/release-archive.php';
$base=sys_get_temp_dir().'/bazaltix-'.bin2hex(random_bytes(12));
$stage=$base.'/staged';
mkdir($stage.'/api',0700,true);
file_put_contents($stage.'/api/partial.php','test');
file_put_contents($base.'/keep','snapshot');
if (DIRECTORY_SEPARATOR === '/') symlink($base,$stage.'/outside');
try {
    discardReleaseStage($stage);
    discardReleaseStage($stage);
    if(is_dir($stage)||file_get_contents($base.'/keep')!=='snapshot')throw new RuntimeException('Unexpected cleanup result');
    echo "Partial stage cleanup, retry and adjacent snapshot OK\n";
} finally {
    @unlink($base.'/keep');
    @rmdir($base);
}
