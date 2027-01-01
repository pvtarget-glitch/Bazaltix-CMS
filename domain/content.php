<?php
declare(strict_types=1);
function types(): array
{
    return [
        "hero" => "Первый экран",
        "heading" => "Заголовок",
        "text" => "Текст",
        "image" => "Изображение",
        "split" => "Текст и фото",
        "gallery" => "Фотогалерея",
        "columns" => "Колонки с фото",
        "cards" => "Карточки услуг",
        "price" => "Прайс-лист",
        "faults" => "Неисправности",
        "promo" => "Акция",
        "warranty" => "Гарантии",
        "call" => "Призыв к звонку",
        "steps" => "Этапы работы",
        "benefits" => "Преимущества",
        "brands" => "Производители",
        "faq" => "Вопросы и ответы",
        "team" => "Мастера",
        "reviews" => "Отзывы",
        "areas" => "Районы работы",
        "contacts" => "Контакты",
        "articles" => "Статьи",
        "errors" => "Коды ошибок",
        "divider" => "Разделитель",
        "space" => "Отступ",
        "form" => "Форма заявки",
    ];
}
function block(string $type, string $title = "", string $text = "", array $items = []): array
{
    return [
        "id" => id(),
        "type" => $type,
        "title" => $title,
        "text" => $text,
        "items" => $items,
        "image" => "",
        "alt" => "",
        "bg" => "default",
        "columns" => 3,
        "spacing" => "normal",
        "width" => "normal",
        "priceIds" => [],
        "visible" => true,
        "variant" => "standard",
        "catalog" => false,
        "catalogCategory" => "",
        "layout" => "default",
        "titleSize" => "auto",
        "textSize" => "auto",
        "textAlign" => "auto",
        "titleColor" => "",
        "textColor" => "",
        "buttonLabel" => "",
        "heroArt" => "none",
    ];
}
function page(string $title, string $slug, string $cat, array $blocks, bool $nav = false): array
{
    return [
        "id" => id(),
        "title" => $title,
        "slug" => $slug,
        "category" => $cat,
        "nav" => $nav,
        "seo" => $title,
        "description" => "",
        "blocks" => $blocks,
    ];
}
function cleanBlock(array $b): array
{
    checkBlockLimits($b);
    $type = s($b["type"] ?? "");
    if (!isset(types()[$type]) && !extensionType($type)) {
        throw new RuntimeException("Неизвестный тип блока.");
    }
    $out = block($type, s($b["title"] ?? "", 500), s($b["text"] ?? ""));
    $out["id"] = preg_match('/^[a-f0-9]{16}$/D', s($b["id"] ?? "")) ? $b["id"] : id();
    $out["image"] = imagePath($b["image"] ?? "");
    $out["alt"] = s($b["alt"] ?? "", 300);
    foreach (
        [
            "bg" => ["default", "soft", "accent", "white"],
            "spacing" => ["compact", "normal", "large"],
            "width" => ["normal", "wide", "narrow"],
        ]
        as $k => $values
    ) {
        $out[$k] = in_array($b[$k] ?? null, $values, true) ? $b[$k] : $out[$k];
    }
    $out["columns"] = max(1, min(4, (int) ($b["columns"] ?? 3)));
    $out["visible"] = ($b["visible"] ?? true) === true;
    foreach (array_slice(is_array($b["items"] ?? null) ? $b["items"] : [], 0, 100) as $r) {
        if (!is_array($r)) {
            continue;
        }
        $item = [
            "title" => s($r["title"] ?? "", 500),
            "text" => s($r["text"] ?? "", 5000),
            "link" => localLink($r["link"] ?? ""),
            "image" => imagePath($r["image"] ?? ""),
            "alt" => s($r["alt"] ?? "", 300),
        ];
        $out["items"][] = $item + inlineFields($r,$item);
    }
    $out["priceIds"] = array_values(
        array_filter(
            array_slice(is_array($b["priceIds"] ?? null) ? $b["priceIds"] : [], 0, 200),
            fn($x) => is_string($x) && preg_match('/^[a-f0-9]{16}$/D', $x),
        ),
    );
    $out["variant"] = in_array(
        $b["variant"] ?? "",
        ["standard", "outline", "minimal", "feature", "soft", "flat"],
        true,
    )
        ? $b["variant"]
        : "standard";
    $out["catalog"] = ($b["catalog"] ?? false) === true;
    $out["catalogCategory"] = preg_match('/^[a-f0-9]{16}$/D', s($b["catalogCategory"] ?? ""))
        ? $b["catalogCategory"]
        : "";
    $out["layout"] = in_array($b["layout"] ?? "", ["default", "reverse", "center", "list"], true)
        ? $b["layout"]
        : "default";
    foreach (
        [
            "titleSize" => ["auto", "small", "medium", "large"],
            "textSize" => ["auto", "small", "medium", "large"],
            "textAlign" => ["auto", "left", "center", "right"],
        ]
        as $k => $allowed
    ) {
        $out[$k] = in_array($b[$k] ?? null, $allowed, true) ? $b[$k] : "auto";
    }
    foreach (["titleColor", "textColor"] as $k) {
        $out[$k] = preg_match('/^#[a-f0-9]{6}$/iD', s($b[$k] ?? "")) ? $b[$k] : "";
    }
    $out["buttonLabel"] = s($b["buttonLabel"] ?? "", 100);
    $out["heroArt"] = $type === "hero" && is_string($b['heroArt']??null) && ($b['heroArt']==='washer'||isset(industries()[$b['heroArt']])) ? $b['heroArt'] : 'none' ;
    if ($type === "form") {
        if (isset($b['formsId']) && $b['formsId']!=='') {
            if (!is_string($b['formsId']) || !preg_match('/^[a-f0-9]{32}$/D',$b['formsId']))
                throw new RuntimeException('Выберите форму из каталога Bazaltix Forms.');
            $out['formsId']=$b['formsId'];
        }
        $out["formName"] = ($b["formName"] ?? false) === true;
        $out["formMessage"] = ($b["formMessage"] ?? false) === true;
    }
    if (preg_match('/^[a-f0-9]{16}$/D', s($b["globalId"] ?? ""))) {
        $out["globalId"] = $b["globalId"];
    }
    if(in_array($type,['hero','promo','call','contacts'],true)&&($href=localLink($b['buttonHref']??'')))$out['buttonHref']=$href;
    return $out + cleanBuilder($b) + inlineFields($b,$out);
}
function cleanPage(array $p, array $d, string $id): array
{
    checkPageLimits($p);
    $cat = s($p["category"] ?? "");
    if ($cat !== "" && !byId($d["categories"], $cat)) {
        throw new RuntimeException("Категория не найдена.");
    }
    $title = s($p["title"] ?? "", 240);
    if (!$title) {
        throw new RuntimeException("Введите название страницы.");
    }
    $raw = s($p["slug"] ?? "");
    $sl = $raw === "" && $cat === "" ? "" : slug($raw);
    if (
        $cat === "" &&
        in_array($sl, ["admin", "legal", "assets", "uploads", "robots", "sitemap", "favicon"], true)
    ) {
        throw new RuntimeException("Служебный адрес.");
    }
    $out = [
        "id" => $id,
        "title" => $title,
        "slug" => $sl,
        "category" => $cat,
        "nav" => ($p["nav"] ?? false) === true,
        "seo" => s($p["seo"] ?? "", 240),
        "description" => s($p["description"] ?? "", 500),
        "blocks" => [],
    ];
    if (($p["noindex"]??false)===true) $out["noindex"]=true;
    foreach (["shareTitle"=>240,"shareDescription"=>500] as $key=>$limit) {
        $value = s($p[$key] ?? "", 4*$limit+4);
        if (preg_match_all('/./us',$value)>$limit) throw new RuntimeException("Сократите текст карточки ссылки до ".$limit." символов.");
        if ($value !== "") $out[$key] = $value;
    }
    if ($image = imagePath($p["shareImage"] ?? "")) {
        if (!in_array($image, array_column($d["media"],"path"),true)) throw new RuntimeException("Выберите обложку из медиатеки.");
        $out["shareImage"] = $image;
    }
    foreach (array_slice(is_array($p["blocks"] ?? null) ? $p["blocks"] : [], 0, 80) as $b) {
        if (is_array($b)) {
            $clean = cleanBlock($b);
            if (isset($clean["globalId"]) && !byId($d["globalBlocks"] ?? [], $clean["globalId"])) {
                throw new RuntimeException("Общий блок не найден.");
            }
            $out["blocks"][] = $clean;
        }
    }
    $seen = [];
    foreach ($out["blocks"] as &$b) {
        if (isset($seen[$b["id"]])) {
            $b["id"] = id();
        }
        $seen[$b["id"]] = true;
    }
    unset($b);
    return $out;
}
