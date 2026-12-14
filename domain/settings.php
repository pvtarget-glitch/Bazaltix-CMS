<?php
declare(strict_types=1);
function phone(array $settings): string
{
    return preg_replace("/[^0-9+]/", "", $settings["phone"]);
}
function ready(array $x): bool
{
    foreach (["name", "phone", "provider", "status", "city", "hours", "address", "terms", "privacy"] as $k) {
        if (empty($x[$k])) {
            return false;
        }
    }
    if (!preg_match('/^\+?[0-9]{10,15}$/D', phone($x))) {
        return false;
    }
    if (in_array($x["status"], ["ИП", "ООО"], true) && (!$x["registration"] || !$x["inn"])) {
        return false;
    }
    return true;
}
function baseUrl(string $v): string
{
    $v = rtrim($v, "/");
    return preg_match('~^https?://[a-z0-9.-]+(?::[0-9]{1,5})?$~iD', $v) ? $v : "";
}

function upgradeState(array $d): array
{
    $d["version"] = VERSION;
    $d["trash"] ??= [];
    $d["designThemes"] ??= [];
    foreach ($d["categories"] as &$category) {
        $category["design"] = designSubset($category["design"] ?? []);
    }
    unset($category);
    $d["settings"] = legalDefaults(cleanDesign($d["settings"]));
    $d["menu"] ??= null;
    $d["categoryMenus"] ??= [];
    $d["globalBlocks"] ??= [];
    $d["catalog"] ??= [];
    $d["redirects"] ??= [];
    $d["demoContent"] ??= false;
    foreach (["headerNote", "footerNote", "favicon", "ogImage", "demoReview"] as $k) {
        $d["settings"][$k] ??= "";
    }
    $d["settings"]["headerLayout"] ??= "default";
    $d["settings"]["footerLayout"] ??= "default";
    foreach ($d["media"] as &$m) {
        $m["folder"] ??= "";
    }
    unset($m);
    return $d;
}
function cleanDesign(array $x): array
{
    $x=studioSettings($x,$x);
    $choices = [
        "siteWidth" => ["standard", "wide", "narrow"],
        "bodySize" => ["standard", "small", "large"],
        "density" => ["standard", "compact", "airy"],
        "buttonShape" => ["inherit", "square", "pill"],
        "headerPhone" => ["show", "hide"],
        "headerSubtitle" => ["show", "hide"],
        "footerHours" => ["show", "hide"],
    ];
    foreach ($choices as $key => $values) {
        $x[$key] = in_array($x[$key] ?? null, $values, true) ? $x[$key] : $values[0];
    }
    $x["headerOrder"] = slotOrder($x["headerOrder"] ?? null, ["brand", "menu", "phone"]);
    $x["footerOrder"] = slotOrder($x["footerOrder"] ?? null, ["identity", "legal"]);
    return $x;
}

function contactMessengers(array $settings, array $input): array
{
    foreach (
        ["telegramContact" => '/^[a-zA-Z][a-zA-Z0-9_]{4,31}$/D', "whatsappContact" => '/^[1-9][0-9]{9,14}$/D']
        as $key => $pattern
    ) {
        $value = trim((string) ($input[$key] ?? ($settings[$key] ?? "")));
        if ($value === "") {
            unset($settings[$key]);
            continue;
        }
        if (!preg_match($pattern, $value)) {
            throw new RuntimeException(
                "Укажите имя Telegram без @ и номер WhatsApp из 10–15 цифр без плюса.",
            );
        }
        $settings[$key] = $value;
    }
    return $settings;
}

function studioChoices(): array
{
    return [
        'fontPair'=>['classic','editorial','modern','book'],
        'cardLook'=>['classic','lift','line','plain'],
        'photoLook'=>['classic','round','straight','frame'],
        'autoInk'=>['off','on'],
        'headerTone'=>['classic','paper','ink','soft'],
        'headerNav'=>['classic','tabs','line'],
        'footerTone'=>['classic','paper','ink','soft'],
        'surfaceDepth'=>['classic','flat','soft','raised'],
        'cornerStyle'=>['classic','sharp','small','round'],
        'mobileMenu'=>['classic','open'],
        'mobileBrand'=>['classic','compact','center'],
        'mobileSpacing'=>['classic','compact','airy'],
        'tabletSpacing'=>['classic','compact','airy'],
        'tabletColumns'=>['classic','one','two','three'],
        'mobileFooter'=>['classic','left','center'],
    ];
}
function studioSettings(array $settings,array $input): array
{
    foreach (studioChoices() as $key=>$values) {
        $value=$input[$key]??$settings[$key]??null;
        if(in_array($value,$values,true)) $settings[$key]=$value;
        else unset($settings[$key]);
    }
    return $settings;
}
function studioClasses(array $x): string
{
    $result='';
    foreach(studioChoices() as $key=>$values){
        if(in_array($x[$key]??null,$values,true)&&$x[$key]!==$values[0]) $result.=' '.$key.'-'.$x[$key];
    }
    return $result;
}
function studioInk(string $hex): string
{
    if(!preg_match('/^#[a-f0-9]{6}$/iD',$hex))return '#ffffff';
    $light=0;
    foreach([0.2126,0.7152,0.0722] as $i=>$factor){
        $v=hexdec(substr($hex,1+$i*2,2))/255;
        $light+=$factor*($v<=0.04045?$v/12.92:(($v+0.055)/1.055)**2.4);
    }
    return $light>sqrt(0.0525)-0.05?'#000000':'#ffffff';
}
