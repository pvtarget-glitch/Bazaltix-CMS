<?php
function editorScope(string $action, array $a): ?array
{
    if (!compactApi()) {
        return null;
    }
    $id = s($a["id"] ?? "");
    if (in_array($action, ["seo-save","page-save", "page-publish"], true)) {
        return ["pages" => [$id]];
    }
    if ($action === "page-delete") {
        return ["pages" => [$id], "trashAction" => "add"];
    }
    if (in_array($action, ["page-restore", "page-purge"], true)) {
        return ["pages" => [$id], "trashAction" => "remove", "trashId" => $id];
    }
    if ($action === "category-delete") {
        return ["trashAction" => "metadata"];
    }
    if ($action === "category-seo") {
        $ids = $a["data"]["ids"] ?? null;
        if (
            is_array($ids) &&
            array_is_list($ids) &&
            count($ids) <= 1500 &&
            count(array_filter($ids, "is_string")) === count($ids)
        ) {
            return ["pages" => array_values(array_unique($ids))];
        }
    }
    if (in_array($action, ["global-save", "global-publish"], true)) {
        return ["globalBlocks" => [$id]];
    }
    if (
        in_array(
            $action,
            [
                "extension-change", "theme-import",
                "theme-save",
                "theme-delete",
                "category-design",
                "library-install",
                "category-publish",
                "kit-install",
                "page-unpublish",
                "category-save",
                "price-save",
                "price-delete",
                "template-save",
                "template-delete",
                "category-menu-generate",
                "category-menu-sync",
                "category-menu-save",
                "menu-save",
                "catalog-save",
                "catalog-page",
                "catalog-delete",
                "media-save",
                "redirect-delete",
                "settings",
            ],
            true,
        )
    ) {
        return [];
    }
    return null;
}
