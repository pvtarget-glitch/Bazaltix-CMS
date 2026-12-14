<?php
declare(strict_types=1);
require dirname(__DIR__) . '/core.php';

$site = ['pages' => [], 'media' => []];
for ($i = 0; $i < 1500; ++$i) {
    $site['media'][] = ['path' => sprintf('/uploads/%032x.webp', $i)];
}
$photos = array_slice(array_column($site['media'], 'path'), -8);
$catalog = ['enabled' => true, 'groups' => [], 'items' => []];
for ($i = 1; $i <= 500; ++$i) {
    $catalog['items'][] = [
        'id' => sprintf('%016x', $i), 'title' => "Example $i", 'slug' => "model-$i",
        'sku' => "ITEM-$i", 'stock' => 'order', 'images' => $photos,
    ];
}
$times = [];
for ($i = 0; $i < 7; ++$i) {
    $start = hrtime(true);
    $out = productClean($catalog, $site);
    $times[] = (hrtime(true) - $start) / 1e6;
    if (count($out['items']) !== 500 || $out['items'][499]['images'] !== $photos) {
        throw new LogicException('Catalog changed');
    }
}
sort($times);
$catalog['items'][0]['images'] = [$photos[0], $photos[0]];
if (productClean($catalog, $site)['items'][0]['images'] !== [$photos[0]]) {
    throw new LogicException('Duplicate image retained');
}
array_pop($site['media']);
try {
    productClean($catalog, $site);
    throw new LogicException('Accepted a missing photo');
} catch (RuntimeException $e) {
    if (!str_contains($e->getMessage(), 'медиатеке')) throw $e;
}
printf("500 products, last 8 of 1500 images, median %.2f ms, validation OK\n", $times[3]);
