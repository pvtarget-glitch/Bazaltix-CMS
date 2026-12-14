<?php
function normalizedSettingsUpdate(array $x, array $v): array
{
    foreach ($x as $k => $old) {
        if ($k !== "live") {
            $x[$k] = s($v[$k] ?? $old);
        }
    }
    $x["live"] = ($v["live"] ?? false) === true;
    $x["accent"] = preg_match('/^#[a-f0-9]{6}$/iD', $x["accent"]) ? $x["accent"] : "#245cca";
    $x["logo"] = imagePath($x["logo"]);
    $x["favicon"] = imagePath($x["favicon"]);
    $x["ogImage"] = imagePath($x["ogImage"]);
    $x["baseUrl"] = baseUrl($x["baseUrl"]);
    if (!in_array($x["theme"], ["blue", "orange", "green"], true)) {
        $x["theme"] = "blue";
    }
    foreach (["headerLayout", "footerLayout"] as $k) {
        if (!in_array($x[$k], ["default", "center", "compact"], true)) {
            $x[$k] = "default";
        }
    }
    $x = normalizeLegal($x);
    if ($x["formsEnabled"] === "yes" && db() === null) {
        throw new RuntimeException("Для приёма заявок необходима SQLite.");
    }
    return contactMessengers(cleanDesign(studioSettings($x,$v)),$v);
}
