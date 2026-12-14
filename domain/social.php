<?php
declare(strict_types=1);

function socialCard(array $p, array $site): array
{
    $x = $site['settings'];
    $images = [$p['shareImage'] ?? '', ...($p['showcase']['images'] ?? []), $x['ogImage'] ?? ''];
    $description = $p['description'] ?: ($p['showcase']['text'] ?? '');
    foreach ($p['blocks'] ?? [] as $source) {
        $b = resolveSharedBlock($source, $site);
        if (!$b || !$b['visible'] || (isset(SITE_BLOCK_MODULE[$b['type']]) && !moduleOn($site, SITE_BLOCK_MODULE[$b['type']]))) continue;
        if (extensionType($b['type']) || in_array($b['type'], ['hero','split','text','image'], true)) {
            if (!$description && preg_match('/^.{1,170}/us',trim($b['text'] ?? ''),$intro)) $description = $intro[0];
            $images[] = $b['image'] ?? '';
        }
        if (extensionType($b['type']) || in_array($b['type'], ['gallery','cards','articles'], true)) {
            foreach ($b['items'] as $item) $images[] = $item['image'] ?? '';
        }
    }
    $images[] = $x['logo'] ?? '';
    $card = ['title'=>($p['shareTitle'] ?? '') ?: ($p['seo'] ?: $p['title']),
        'description'=>($p['shareDescription'] ?? '') ?: $description, 'image'=>''];
    foreach (array_unique($images) as $path) {
        $file = ROOT.'/public'.$path;
        if (!imagePath($path) || !is_file($file) || is_link($file) || !($size = @getimagesize($file))) continue;
        return array_replace($card, ['image'=>$path,'width'=>$size[0],'height'=>$size[1],'mime'=>$size['mime']]);
    }
    return $card;
}

function socialTags(string $url, array $x): string
{
    $c = $x['card'];
    $og = ['type'=>'website','url'=>$url,'site_name'=>$x['name'],'locale'=>'ru_RU',
        'title'=>$c['title'],'description'=>$c['description']];
    $tw = ['card'=>$c['image'] ? 'summary_large_image' : 'summary','title'=>$c['title'],'description'=>$c['description']];
    if ($c['image']) {
        $og['image'] = $tw['image'] = baseUrl($x['baseUrl']).$c['image'];
        $og['image:width'] = (string)$c['width'];
        $og['image:height'] = (string)$c['height'];
        $og['image:type'] = $c['mime'];
    }
    $html = '';
    foreach ($og as $key=>$v) $html .= '<meta property="og:'.$key.'" content="'.e($v).'">';
    foreach ($tw as $key=>$v) $html .= '<meta name="twitter:'.$key.'" content="'.e($v).'">';
    return $html;
}

function pageSchema(array $p, array $x, string $url): string
{
    $base = baseUrl($x['baseUrl']);
    $site = ['@type'=>'WebSite','@id'=>$base.'/#site','url'=>$base.'/','name'=>$x['name']];
    $page = ['@type'=>isset($p['showcase']) && !isset($p['showcase']['sku']) ? 'CollectionPage' : 'WebPage',
        'url'=>$url,'name'=>$p['seo'] ?: $p['title'],'isPartOf'=>['@id'=>$site['@id']],'inLanguage'=>'ru'];
    if ($p['description']) $page['description'] = $p['description'];
    if ($x['card']['image']) $page['image'] = $base.$x['card']['image'];
    if (isset($p['showcase']['sku'])) {
        $r = $p['showcase'];
        $product = ['@type'=>'Product','name'=>$r['title'],'sku'=>$r['sku'],'url'=>$url];
        if ($r['images']) $product['image'] = array_map(fn($path)=>$base.$path,$r['images']);
        if ($r['text']) $product['description'] = $r['text'];
        $page['mainEntity'] = $product;
    }
    return '<script type="application/ld+json">'.json_encode(['@context'=>'https://schema.org','@graph'=>[$site,$page]],
        JSON_UNESCAPED_UNICODE|JSON_HEX_TAG|JSON_HEX_AMP|JSON_THROW_ON_ERROR).'</script>';
}
