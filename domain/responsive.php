<?php
declare(strict_types=1);

// Derivatives are disposable. No public request decodes or resizes an upload.
const IMAGE_CACHE_DIR = ROOT.'/storage/image-cache';
const IMAGE_COPY_PATTERN = '~^([a-f0-9]{32}\.(?:webp|jpg|png))-(480|960|1440|[1-9][0-9]{0,3})-([a-f0-9]{24})\.(webp|avif)$~D';

function imageCapabilities(): array
{
    $webp = function_exists('imagewebp') && function_exists('imagecreatefromstring') &&
        function_exists('imagecopyresampled') && (imagetypes() & IMG_WEBP) !== 0;
    $avif = $webp && function_exists('imageavif') && defined('IMG_AVIF') && (imagetypes() & IMG_AVIF) !== 0;
    return ['webp'=>$webp,'avif'=>$avif];
}

function serveImageCopy(mixed $key): never
{
    if (!is_string($key) || !preg_match(IMAGE_COPY_PATTERN,$key,$match) ||
        !in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true) || is_link(IMAGE_CACHE_DIR)) {
        http_response_code(404);
        exit;
    }
    $source=ROOT.'/public/uploads/'.$match[1];
    $file=IMAGE_CACHE_DIR.'/'.$key;
    if (!is_file($source) || is_link($source)) {
        http_response_code(404);
        exit;
    }
    if (!is_file($file) || is_link($file) || !is_readable($file) || !filesize($file)) {
        header('Cache-Control: no-store');
        header('Location: /uploads/'.$match[1],true,302);
        exit;
    }
    $etag='"'.$match[3].'"';
    header('Content-Type: image/'.$match[4]);
    header('Cache-Control: public, max-age=31536000, immutable');
    header('ETag: '.$etag);
    if (in_array($etag, array_map('trim',explode(',',$_SERVER['HTTP_IF_NONE_MATCH']??'')),true)) {
        http_response_code(304);
        exit;
    }
    header('Content-Length: '.filesize($file));
    if ($_SERVER['REQUEST_METHOD']==='GET') readfile($file);
    exit;
}

function imageCopies(string $path): ?array
{
    if (!imagePath($path) || is_link(IMAGE_CACHE_DIR)) return null;
    $src=ROOT.'/public'.$path;
    $file=IMAGE_CACHE_DIR.'/'.basename($path).'.json';
    if (!is_file($file) || is_link($file) || is_link($src) || !is_file($src) || filesize($file)>8192) return null;
    $info=json_decode((string)@file_get_contents($file),true);
    if (!is_array($info) || ($info['bytes']??0)!==filesize($src) || ($info['mtime']??0)!==filemtime($src) ||
        !is_array($info['copies']??null) || !is_int($info['width']??null)) return null;
    foreach ($info['copies'] as $copy) {
        $key=$copy['key']??null;
        if (!is_string($key) || !preg_match(IMAGE_COPY_PATTERN,$key,$m) || $m[1]!==basename($path) ||
            (int)$m[2]!==($copy['width']??null) || $m[4]!==($copy['format']??null) ||
            !is_file(IMAGE_CACHE_DIR.'/'.$key) || is_link(IMAGE_CACHE_DIR.'/'.$key) ||
            filesize(IMAGE_CACHE_DIR.'/'.$key)!==($copy['bytes']??null)) return null;
    }
    return $info;
}

function buildImageCopies(string $path): array
{
    $src=ROOT.'/public'.$path;
    if (!imagePath($path) || is_link($src) || !is_file($src) || is_link(IMAGE_CACHE_DIR)) {
        throw new RuntimeException('Исходное изображение недоступно.');
    }
    $cap=imageCapabilities();
    if (!$cap['webp']) throw new RuntimeException('Нужен GD с WebP.');
    if (!is_dir(IMAGE_CACHE_DIR) && !@mkdir(IMAGE_CACHE_DIR,0700) && !is_dir(IMAGE_CACHE_DIR)) {
        throw new RuntimeException('Не удалось создать кеш изображений.');
    }
    $base=IMAGE_CACHE_DIR.'/'.basename($path);
    if (is_link($base.'.lock')) throw new RuntimeException('Кеш недоступен.');
    $lock=@fopen($base.'.lock','c');
    if (!$lock || !flock($lock,LOCK_EX|LOCK_NB)) throw new RuntimeException('Обработка уже идёт или кеш недоступен.');
    $tmp=null;
    try {
        clearstatcache();
        $old=imageCopies($path);
        if ($old && (!$cap['avif'] || $old['avif'])) return $old;
        $size=@getimagesize($src);
        $bytes=filesize($src);
        if (!$size || !safeImageDimensions($size) || !$bytes || $bytes>16000000) {
            throw new RuntimeException('Проверьте размер и формат исходного файла.');
        }
        [$w,$h]=$size;
        $info=['bytes'=>$bytes,'width'=>$w,'mtime'=>filemtime($src),'avif'=>$cap['avif'],'copies'=>[]];
        if ($w>480) {
            assertImageMemory($size,$bytes);
            $im=@imagecreatefromstring((string)file_get_contents($src));
            if (!$im) throw new RuntimeException('Не удалось открыть изображение.');
            if (!imageistruecolor($im)) imagepalettetotruecolor($im);
            imagealphablending($im,false);
            imagesavealpha($im,true);
            $widths=array_filter([480,960,1440],fn($n)=>$n<$w);
            if ($cap['avif'] && max($w,$h)<=2400) $widths[]=$w;
            foreach ($widths as $width) {
                $height=max(1,(int)round($h*$width/$w));
                if ($height>2400) continue;
                if ($width===$w) $out=$im;
                else {
                    $out=imagecreatetruecolor($width,$height);
                    imagealphablending($out,false);
                    imagesavealpha($out,true);
                    if (!imagecopyresampled($out,$im,0,0,0,0,$width,$height,$w,$h)) {
                        throw new RuntimeException('Ошибка изменения размера.');
                    }
                }
                $budget=$bytes;
                foreach (['webp','avif'] as $format) {
                    if (($format==='webp' && $width===$w) || ($format==='avif' && !$cap['avif'])) continue;
                    $tmp=$base.'.'.bin2hex(random_bytes(8)).'.tmp';
                    $ok=$format==='webp'?@imagewebp($out,$tmp,80):@imageavif($out,$tmp,56,8);
                    $n=$ok && is_file($tmp)?filesize($tmp):0;
                    $check=$n?@getimagesize($tmp):false;
                    if (!$check || $check[0]!==$width || $check[1]!==$height || $check['mime']!=='image/'.$format || $n>=$budget) {
                        @unlink($tmp);
                        if (!$n && $format==='webp') throw new RuntimeException('Не удалось записать копию '.$format.'.');
                        continue;
                    }
                    $key=basename($path).'-'.$width.'-'.substr(hash_file('sha256',$tmp),0,24).'.'.$format;
                    if (!@rename($tmp,IMAGE_CACHE_DIR.'/'.$key)) throw new RuntimeException('Ошибка записи кеша.');
                    $info['copies'][]=['width'=>$width,'format'=>$format,'key'=>$key,'bytes'=>$n];
                    $budget=$n;
                }
                unset($out);
            }
        }
        $tmp=$base.'.'.bin2hex(random_bytes(8)).'.tmp';
        $json=json_encode($info,JSON_THROW_ON_ERROR);
        if (@file_put_contents($tmp,$json)!==strlen($json) || !@rename($tmp,$base.'.json')) {
            throw new RuntimeException('Проверьте свободное место и права на кеш.');
        }
        return $info;
    } finally {
        if ($tmp && is_file($tmp)) @unlink($tmp);
        fclose($lock);
    }
}

function responsiveSources(string $path,string $class): array
{
    static $cache=[];
    if (!array_key_exists($path,$cache)) $cache[$path]=imageCopies($path);
    $info=$cache[$path];
    if (empty($info['copies'])) return ['',''];
    $sizes=match($class) {
        'tile-image'=>'(max-width: 640px) 100vw, (max-width: 900px) 50vw, 420px',
        'pc-photo'=>'(max-width: 800px) 100vw, 720px',
        'logo'=>'120px',
        'section-image'=>'(max-width: 1280px) 100vw, 1280px',
        default=>'(max-width: 640px) 100vw, 50vw',
    };
    $sets=['webp'=>[],'avif'=>[]];
    foreach ($info['copies'] as $c) $sets[$c['format']][$c['width']] = '/?cms-image='.$c['key'].' '.$c['width'].'w';
    $sets['webp'][$info['width']]=$path.' '.$info['width'].'w';
    $attrs=' sizes="'.$sizes.'" srcset="'.e(implode(', ',$sets['webp'])).'"';
    if (!$sets['avif']) return ['', $attrs];
    // Use the smaller WebP or the original at widths where AVIF would be larger.
    $modern=$sets['avif']+$sets['webp'];
    ksort($modern);
    return ['<source type="image/avif" sizes="'.$sizes.'" srcset="'.e(implode(', ',$modern)).'">',$attrs];
}

function imageOverview(array $media, bool $details=false): array
{
    $summary=imageCapabilities()+['files'=>count($media),'bytes'=>0,'pending'=>0,'processed'=>0,'missing'=>0,
        'copies'=>0,'cacheBytes'=>0,'smallBytes'=>0,'avifCount'=>0];
    $rows=[];
    foreach ($media as $m) {
        $path=$m['path'];
        $file=ROOT.'/public'.$path;
        if (!imagePath($path) || is_link($file) || !is_file($file)) {
            $summary['missing']++;
            continue;
        }
        $bytes=(int)filesize($file);
        $summary['bytes']+=$bytes;
        $info=imageCopies($path);
        $pending=$summary['webp'] && $m['width']>480 && (!$info || ($summary['avif'] && !$info['avif']));
        if ($pending) $summary['pending']++;
        if ($info) $summary['processed']++;
        $small=$bytes;
        $thumb=$path;
        $formats=[];
        foreach ($info['copies']??[] as $c) {
            $summary['cacheBytes']+=$c['bytes'];
            $summary['copies']++;
            $formats[$c['format']]=true;
            if ($c['format']==='avif') $summary['avifCount']++;
            if ($c['width']===480) {
                $small=min($small,$c['bytes']);
                if ($c['format']==='webp') $thumb='/?cms-image='.$c['key'];
            }
        }
        $summary['smallBytes']+=$small;
        if ($details) $rows[$m['id']]=['bytes'=>$bytes,'small'=>$small,'thumb'=>$thumb,'pending'=>$pending,
            'formats'=>array_keys($formats),'copies'=>count($info['copies']??[])];
    }
    return $details?['summary'=>$summary,'rows'=>$rows]:$summary;
}
