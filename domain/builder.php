<?php
declare(strict_types=1);

function cleanBuilder(array $block): array
{
    if (in_array($block['type'] ?? '', ['divider','space','form'], true)) return [];
    $result = [];
    foreach ([
        'maxBody' => ['480','640','800','960','1200'],
        'tileGap' => ['0','8','16','24','32','48'],
        'phonePad' => ['8','16','24','32','48'],
        'phoneCols' => ['1','2'],
        'phoneAlign' => ['left','center','right'],
        'phoneTitle' => ['20','24','28','32'],
    ] as $key => $allowed) {
        if (in_array($block[$key] ?? null, $allowed, true)) $result[$key] = $block[$key];
    }
    foreach (['sectionWidth'=>[50,100], 'phoneWidth'=>[80,100], 'minHeight'=>[0,1200], 'phoneHeight'=>[0,1200]] as $key=>[$min,$max]) {
        $value = $block[$key] ?? null;
        if (is_string($value) && preg_match('/^(?:0|[1-9][0-9]{0,3})$/D', $value)
            && (int)$value >= $min && (int)$value <= $max) {
            $result[$key] = $value;
        }
    }
    if (is_string($block['fill'] ?? null) && preg_match('/^#[a-f0-9]{6}$/iD', $block['fill'])) {
        $result['fill'] = $block['fill'];
    }
    foreach(['padTop','padBottom'] as $key){
        if(isset($block[$key])&&is_int($block[$key])&&$block[$key]>=0&&$block[$key]<=160)$result[$key]=$block[$key];
    }
    return $result;
}

function builderStyle(array $block): string
{
    $style = '';
    foreach (cleanBuilder($block) as $key => $value) {
        $unit = match ($key) {
            'fill','phoneAlign','phoneCols' => '',
            'sectionWidth','phoneWidth' => '%',
            default => 'px',
        };
        $style .= ';--'.$key.':'.$value.$unit;
    }
    return $style;
}
