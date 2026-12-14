<?php
function applyEditorAction(array &$d, string $action, string $rid, array $v, ?string &$savedId): void
{
    match ($action) {
        "extension-change", "theme-import", "theme-save", "theme-delete", "category-design", "settings" => applyAppearanceAction(
            $d,
            $action,
            $rid,
            $v,
        ),
        "global-save",
        "global-publish",
        "category-publish",
        "category-seo",
        "page-save",
        "page-publish",
        "page-delete",
        "page-restore",
        "page-purge",
        "page-unpublish",
        "template-save",
        "template-delete"
            => applyPagesAction($d, $action, $rid, $v, $savedId),
        "kit-install", "category-save", "category-delete" => applyCategoriesAction($d, $action, $rid, $v),
        "price-save", "price-delete", "catalog-save", "catalog-page", "catalog-delete" => applyCatalogAction(
            $d,
            $action,
            $rid,
            $v,
        ),
        "category-menu-generate",
        "category-menu-sync",
        "category-menu-save",
        "menu-save",
        "redirect-add", "redirect-delete"
            => applyNavigationAction($d, $action, $rid, $v),
        "library-install", "media-save" => applyMediaAction($d, $action, $rid, $v),
        default => throw new RuntimeException("Неизвестная операция."),
    };
}
