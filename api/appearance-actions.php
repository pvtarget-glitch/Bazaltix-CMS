<?php
function applyAppearanceAction(array &$d, string $action, string $rid, array $v): void
{
    switch ($action) {
        case "extension-change":
            changeExtension($d,$rid,$v);
            break;
        case "theme-import":
            $d["designThemes"]=cleanThemes([...$d["designThemes"],importTheme($v)]);
            break;
        case "theme-save":
            $themes = $d["designThemes"];
            $themes[] = [
                "id" => id(),
                "title" => s($v["title"] ?? "", 120),
                "design" => themeSubset($v["design"] ?? []),
            ];
            $d["designThemes"] = cleanThemes($themes);
            break;
        case "theme-delete":
            $d["designThemes"] = array_values(array_filter($d["designThemes"], fn($r) => $r["id"] !== $rid));
            break;
        case "category-design":
            $i = idx($d["categories"], $rid);
            if ($i < 0) {
                throw new RuntimeException("Категория не найдена.");
            }
            $d["categories"][$i]["design"] = designSubset($v);
            break;
        case "settings":
            $x = normalizedSettingsUpdate($d["settings"], $v);
            if(!moduleOn($d,"requests")) $x["formsEnabled"]="no";
            assertStepAtWrite("settings", contactSettingsChanged($d["settings"], $x));
            $d["settings"] = $x;
            break;

        default:
            throw new RuntimeException("Неизвестная операция.");
    }
}
