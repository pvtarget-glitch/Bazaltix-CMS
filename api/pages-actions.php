<?php
function applyPagesAction(array &$d, string $action, string $rid, array $v, ?string &$savedId): void
{
    switch ($action) {
        case "global-save":
        case "global-publish":
            $d = saveSharedBlock($d, $rid, $v, $action === "global-publish");
            break;
        case "category-publish":
            $d = publishCategoryDrafts($d, $rid, $v);
            break;
        case "category-seo":
            $d = categorySeoDrafts($d, $rid, $v);
            break;
        case "page-save":
        case "page-publish":
            $i = idx($d["pages"], $rid);
            if ($rid !== "" && $i < 0) {
                throw new RuntimeException("Страница не найдена.");
            }
            if ($i < 0) {
                $rid = id();
            }
            $p = cleanPage($v, $d, $rid);
            checkPath($p, $d, $rid);
            if ($i >= 0 && isHome($d["pages"][$i]) && ($p["slug"] !== "" || $p["category"] !== "")) {
                throw new RuntimeException("Адрес главной менять нельзя.");
            }
            if ($i < 0) {
                $d["pages"][] = ["id" => $rid, "draft" => $p, "published" => null, "history" => []];
                $i = count($d["pages"]) - 1;
            } else {
                $old = $d["pages"][$i]["draft"];
                if ($old !== $p) {
                    array_unshift($d["pages"][$i]["history"], ["at" => gmdate("c"), "page" => $old]);
                    $d["pages"][$i]["history"] = array_slice($d["pages"][$i]["history"], 0, 15);
                }
                $d["pages"][$i]["draft"] = $p;
            }
            if ($action === "page-publish") {
                $d["pages"][$i]["published"] = $p;
            }
            $savedId = $rid;
            break;
        case "page-delete":
            $d = trashPage($d, $rid);
            break;
        case "page-restore":
            $d = restoreTrashedPage($d, $rid, array_key_exists("slug", $v) ? s($v["slug"], 100) : null);
            break;
        case "page-purge":
            $i = idx($d["trash"], $rid);
            if ($i < 0) {
                throw new RuntimeException("Страница не найдена в корзине.");
            }
            array_splice($d["trash"], $i, 1);
            break;
        case "page-unpublish":
            $i = idx($d["pages"], $rid);
            if ($i < 0 || isHome($d["pages"][$i])) {
                throw new RuntimeException("Главную нельзя снять с публикации.");
            }
            $d["pages"][$i]["published"] = null;
            break;
        case "template-save":
            $title = s($v["title"] ?? "", 200);
            if (!$title) {
                throw new RuntimeException("Введите название шаблона.");
            }
            $p = cleanPage($v["page"] ?? [], $d, id());
            $d["templates"][] = ["id" => id(), "title" => $title, "blocks" => $p["blocks"]];
            break;
        case "template-delete":
            $d["templates"] = array_values(array_filter($d["templates"], fn($r) => $r["id"] !== $rid));
            break;

        default:
            throw new RuntimeException("Неизвестная операция.");
    }
}
