<?php
/** Read-only local estimates. No HTTP probes, third-party services or mutations. */
function textLength(string $s):int{return preg_match_all('/./us',$s,$m)?:0;}
function releaseReadiness(array $d):array{
 $x=$d['settings'];$pages=publicPages($d);$titles=[];$descriptions=[];$rows=[];$assets=0;
 foreach(['site.css','site.js'] as $name)$assets+=(int)filesize(ROOT.'/public/assets/'.$name);
 $copies=[]; $routes=assistantRoutes($d);
 foreach($pages as $p){
  $title=$p['seo']?:$p['title'];$desc=$p['description'];$titles[trim($title)][]= $p['id'];if(trim($desc)!=='')$descriptions[trim($desc)][]=$p['id'];
  $issues=[];if(trim($title)==='')$issues[]='Нет заголовка';elseif(textLength($title)>65)$issues[]='Длинный Title (>65 символов)';
  if(trim($desc)==='')$issues[]='Нет Description';elseif(textLength($desc)>170)$issues[]='Длинный Description (>170 символов)';
  $card=socialCard($p,$d);
  if(!$card['image']) $issues[]='Добавьте обложку для соцсетей в параметрах страницы.';
  elseif(!empty($p['shareImage']) && $p['shareImage']!==$card['image']) $issues[]='Выбранная обложка недоступна. Замените её в параметрах страницы.';
  if(!$card['description']) $issues[]='Добавьте описание карточки ссылки.';
  $images=[];$altMissing=0;$add=function(array $b)use(&$images,&$altMissing){$path=imagePath($b['image']??'');if(!$path)return;$images[$path]=true;if(trim($b['alt']??'')==='')$altMissing++;};
  $blocks=0;
  foreach($p['blocks'] as $b){$b=resolveSharedBlock($b,$d);if(!$b||!$b['visible'])continue;$blocks++;$add($b);
   if(extensionType($b['type']) || in_array($b['type'],['gallery','cards','faults','steps','benefits','brands','team','reviews','areas','articles','errors'],true)){
    foreach($b['items'] as $item)$add($item);
    if(($b['catalog']??false)&&isset(catalogTypes()[$b['type']]))foreach($d['catalog'] as $item)if($item['type']===$b['type']&&($item['category']===''||$item['category']===(($b['catalogCategory']??'')?:$p['category'])))$add($item);
   }
  }
  if($altMissing)$issues[]='Проверьте alt у изображений: '.$altMissing.' (пустой alt допустим для декоративных)';
  if(!$blocks)$issues[]='Нет видимых блоков';
  foreach(['logo','favicon'] as $key)if($path=imagePath($x[$key]??''))$images[$path]=true;
  $bytes=$assets;$missing=0;foreach(array_keys($images) as $path){$file=ROOT.'/public'.$path;if(is_file($file)&&!is_link($file))$bytes+=(int)filesize($file);else $missing++;}
  if($missing)$issues[]='Отсутствуют локальные изображения: '.$missing;
  if($bytes>1_000_000)$issues[]='Объём локальных ресурсов выше 1 МБ';
  foreach(pageAdvice($p,$d,$routes) as $hint) {
      $msg=$hint['message'];
      if(!in_array($msg,$issues,true)) $issues[]=$msg;
      if(count($issues)>=12) break;
  }
  $fingerprint=pageCopyFingerprint($p,$d);
  if($fingerprint) $copies[$fingerprint][]=$p['id'];
  if(!empty($p['noindex'])) $issues[]='Индексация отключена в параметрах страницы';
  $rows[]=['id'=>$p['id'],'path'=>pagePath($p,$d),'title'=>$p['title'],'seoTitle'=>$title,'description'=>$desc,'issues'=>$issues,'resourceBytes'=>$bytes,'imageCount'=>count($images),'blocks'=>$blocks];
 }
 $same=[];
 foreach($copies as $group) if(count($group)>1) foreach($group as $id) $same[$id]=($group[0]===$id?$group[1]:$group[0]);
 $paths=array_column($rows,'path','id');
 foreach($rows as &$r){if(isset($same[$r['id']]))$r['issues'][]='Повтор содержимого · '.$paths[$same[$r['id']]];if(count($titles[trim($r['seoTitle'])]??[])>1)$r['issues'][]='Повторяющийся Title';if(trim($r['description'])!==''&&count($descriptions[trim($r['description'])]??[])>1)$r['issues'][]='Повторяющийся Description';}unset($r);
 usort($rows,fn($a,$b)=>strcmp($a['path'],$b['path']));
 $unpriced=count(array_filter($d['prices'],fn($p)=>trim($p['price'])===''));
 $content=contentDiagnostics($d);$base=baseUrl($x['baseUrl']);
 $check=fn($id,$title,$ok,$detail)=>compact('id','title','ok','detail');
 $steps=[
 $check('contacts','Контакты и данные исполнителя',ready($x),'Заполните телефон, реквизиты, график, условия услуг и обработки данных.'),
 $check('prices','Расценки',$unpriced===0&&count($d['prices'])>0,'Незаполненных позиций: '.$unpriced.'. Проверьте реальные условия ремонта.'),
 $check('demo','Демонстрационные сведения',!$d['demoContent']||$x['demoReview']==='ПРОВЕРЕНО','Подтверждение администратора; не автоматическая проверка достоверности.'),
 $check('content','Ссылки и содержимое',count($content)===0,'Замечаний локальной проверки: '.count($content).' (до 150).'),
 $check('seo','SEO опубликованных страниц',count(array_filter($rows,fn($r)=>count($r['issues'])>0))===0,'Рекомендации по метаданным и ресурсам; не гарантия позиций.'),
 $check('domain','Домен и HTTPS',$base!==''&&str_starts_with($base,'https://')&&isHttps(),'Для размещения на хостинге.'),
 $check('environment','Расширения PHP',db()!==null&&class_exists('ZipArchive')&&function_exists('imagewebp')&&function_exists('imagecreatefromstring'),'SQLite, ZIP и GD с WebP.'),
 $check('2fa','Защита входа',secondFactorEnabled($d),'Рекомендуется включить второй фактор.'),
 $check('legal','Правовые контакты и формы',!empty($x['ownerEmail'])&&!empty($x['privacyEmail'])&&!empty($x['logRetention'])&&(($x['formsEnabled']??'no')==='no'||(formDocumentsReady($x)&&($x['formsReview']??'')==='ПРОВЕРЕНО')),'Проверьте фактические данные оператора, сроки хранения и основания обработки; при включении форм — отдельное согласие, уведомление, локализацию и удаление.'),
 $check('live','Индексация',$x['live']===true,'Разрешайте только после ручной проверки; мастер не включает индексацию.')];
 return ['steps'=>$steps,'pages'=>$rows,'published'=>count($rows),'unpriced'=>$unpriced,'assetBytes'=>$assets,'indexing'=>$x['live']===true,'baseUrlConfigured'=>$base!==''];
}

/** One pass over published routes per report, including local redirects. */
function assistantRoutes(array $site): array
{
    $paths = oldRoutes($site);
    $links = array_fill_keys(array_values($paths), true);
    if (!empty($site['products']['enabled']) && moduleOn($site,'products')) {
        $links['/products'] = true;
        foreach ($site['products']['groups'] as $group) $links['/products/'.$group['slug']] = true;
        foreach ($site['products']['items'] as $item) {
            if ($item['published']) $links['/products/'.$item['slug']] = true;
        }
    }
    $links['/legal'] = true;
    foreach ($site['redirects'] ?? [] as $from => $id) {
        if (isset($paths[$id])) $links[$from] = true;
    }
    return $links;
}

function sampleCopy(string $value): bool
{
    return (bool)preg_match('~(?:lorem ipsum|рыба текста|демонстрационный (?:текст|пример)|пример описания|ваш (?:заголовок|текст|телефон)|введите (?:текст|заголовок)|добавьте описание|замените (?:этот )?текст|example\.com|\{\{[^}]+\}\})~iu', $value);
}

function pageAdvice(array $page, array $site, array $routes): array
{
    $issues = [];
    $visible = 0;
    $add = static function(string $message, string $field, int $block = -1, int $item = -1) use (&$issues) {
        if (count($issues) < 100) $issues[] = compact('message', 'field', 'block', 'item');
    };
    foreach (['title','seo','description'] as $field) {
        if (sampleCopy($page[$field] ?? '')) $add('Замените пример текста в настройках страницы.', $field);
    }
    foreach ($page['blocks'] as $i => $source) {
        if (!($source['visible'] ?? true)) continue;
        $b = resolveSharedBlock($source, $site);
        if (!$b) {
            $add('Общий блок ещё не опубликован.', 'visible', $i);
            continue;
        }
        $type = $b['type'];
        if (!$b['visible'] || in_array($type, ['space','divider'], true) ||
            (isset(SITE_BLOCK_MODULE[$type]) && !moduleOn($site, SITE_BLOCK_MODULE[$type]))) continue;
        $visible++;
        if (in_array($type, ['text','heading','split','hero'], true) && !trim($b['text'].$b['title']) && !$b['image']) {
            $add('Добавьте содержимое или скройте пустой блок.', 'title', $i);
        }
        if ($type === 'image' && !$b['image']) $add('Выберите изображение.', 'image', $i);
        if (in_array($type, ['gallery','cards','faq','steps','columns','benefits','reviews','team','brands','areas','articles','errors','faults'], true)
            && !$b['items'] && empty($b['catalog'])) $add('Добавьте хотя бы один элемент.', 'items', $i);
        foreach ([-1 => $b] + $b['items'] as $j => $row) {
            foreach (['title','text','buttonLabel'] as $key) {
                if (sampleCopy($row[$key] ?? '')) $add('Похоже на текст из шаблона. Замените его своим.', $key, $i, $j);
            }
            if ($j >= 0 && !trim($row['title'].$row['text']) && !$row['image']) $add('Заполните пустой элемент.', 'title', $i, $j);
            if ($j >= 0 && $type === 'gallery' && !$row['image']) $add('В галерее пропущена фотография.', 'image', $i, $j);
            $key = $j < 0 ? 'buttonHref' : 'link';
            $url = $row[$key] ?? '';
            if ($url && !isset($routes[$url]) && $url !== pagePath($page, $site)) {
                $add('Нет опубликованной страницы по адресу '.$url, $key, $i, $j);
            }
            if ($row['image'] ?? '') {
                $path = imagePath($row['image']);
                if (!$path || !is_file(ROOT.'/public'.$path) || is_link(ROOT.'/public'.$path)) {
                    $add('Файл изображения отсутствует. Выберите другой.', 'image', $i, $j);
                } elseif (trim($row['alt'] ?? '') === '') {
                    $add('Опишите фото, если оно несёт смысл. Для декора можно оставить поле пустым.', 'alt', $i, $j);
                }
            }
        }
        if (count($issues) >= 100) break;
    }
    if (!$visible) $add('Добавьте видимый блок с содержимым.', 'blocks');
    return $issues;
}

function pageCopyFingerprint(array $p,array $d): string
{
    $parts=[];
    foreach($p['blocks'] as $src) {
        $b=resolveSharedBlock($src,$d);
        if(!$b || !$b['visible'] || in_array($b['type'],['divider','space'],true) ||
           (isset(SITE_BLOCK_MODULE[$b['type']])&&!moduleOn($d,SITE_BLOCK_MODULE[$b['type']]))) continue;
        $rows=[];
        foreach ([$b,...$b['items']] as $row) {
            $rows[]=[trim(preg_replace('/\s+/u',' ',($row['title']??'').' '.($row['text']??''))),
                $row['image']??'',$row['link']??'',$row['buttonLabel']??'',$row['buttonHref']??''];
        }
        $parts[]=[$b['type'],$rows,$b['priceIds']??[],!empty($b['catalog'])?($b['catalogCategory']?:$p['category']):null];
    }
    return $parts?hash('sha256',j($parts)):'';
}
