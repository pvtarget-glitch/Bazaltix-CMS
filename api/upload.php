<?php
function serveUpload(): never
{
    $f = $_FILES["image"] ?? null;
    if (!$f || $f["error"] !== UPLOAD_ERR_OK || !is_uploaded_file($f["tmp_name"]) || $f["size"] > 5_000_000) {
        throw new RuntimeException("Изображение до 5 МБ.");
    }
    $mime = (new finfo(FILEINFO_MIME_TYPE))->file($f["tmp_name"]);
    $ext = ["image/jpeg" => "jpg", "image/png" => "png", "image/webp" => "webp"][$mime] ?? null;
    $size = @getimagesize($f["tmp_name"]);
    if (!$ext || !$size || !safeImageDimensions($size) || ($size["mime"] ?? "") !== $mime) {
        throw new RuntimeException("JPEG, PNG или WebP, до 16 Мп.");
    }
    $name = bin2hex(random_bytes(16)) . "." . $ext;
    $target = ROOT . "/public/uploads/" . $name;
    if (function_exists("imagewebp") && function_exists("imagecreatefromstring")) {
        assertImageMemory($size, (int) $f["size"]);
        $im = @imagecreatefromstring(file_get_contents($f["tmp_name"]));
        if (!$im) {
            throw new RuntimeException("Не удалось декодировать изображение.");
        }
        $ratio = min(1, 2400 / max($size[0], $size[1]));
        $w = max(1, (int) round($size[0] * $ratio));
        $h = max(1, (int) round($size[1] * $ratio));
        if ($ratio < 1) {
            $scaled = imagescale($im, $w, $h);
            if (!$scaled) {
                throw new RuntimeException("Ошибка масштабирования.");
            }
            $im = $scaled;
            unset($scaled);
        }
        if (!imageistruecolor($im)) {
            imagepalettetotruecolor($im);
        }
        imagealphablending($im, false);
        imagesavealpha($im, true);
        $name = bin2hex(random_bytes(16)) . ".webp";
        $target = ROOT . "/public/uploads/" . $name;
        $encoded = imagewebp($im, $target, 85);
        unset($im);
        if (!$encoded || !is_file($target) || filesize($target) === 0) {
            @unlink($target);
            throw new RuntimeException("Ошибка WebP.");
        }
        $size = [$w, $h];
    } elseif (!localDevelopment()) {
        throw new RuntimeException("Для загрузки изображений требуется GD с WebP.");
    } elseif (!move_uploaded_file($f["tmp_name"], $target)) {
        throw new RuntimeException("Не удалось сохранить файл.");
    }
    chmod($target, 0644);
    $entry = [
        "id" => id(),
        "path" => "/uploads/" . $name,
        "title" => s($f["name"], 200),
        "width" => $size[0],
        "height" => $size[1],
        "folder" => s($_POST["folder"] ?? "", 100),
    ];
    try {
        $d = mutate(
            function ($d) use ($entry) {
                if (!validAdminSession($d)) {
                    throw new RuntimeException("Сессия устарела. Войдите заново.");
                }
                assertStepAtWrite("upload");
                $d["media"][] = $entry;
                return $d;
            },
            compactApi() ? [] : null,
        );
    } catch (Throwable $e) {
        unlink($target);
        throw $e;
    }
    if ($entry["width"] > 480 && imageCapabilities()["webp"]) {
        try { buildImageCopies($entry["path"]); }
        catch (Throwable $e) { error_log("Bazaltix CMS: image variants unavailable, using base file"); }
    }
    auditEvent("upload");
    reply(["media" => $entry, "state" => editorState($d)]);
}
