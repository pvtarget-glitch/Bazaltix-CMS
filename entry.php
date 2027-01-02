<?php
declare(strict_types=1);
// public/index.php must remain byte-identical across in-place updates.
// exit() is common on cache hits, redirects and API responses.
if (isset($releaseGate) && is_resource($releaseGate)) {
    register_shutdown_function(static function () use ($releaseGate): void {
        if (is_resource($releaseGate)) {
            flock($releaseGate, LOCK_UN);
            fclose($releaseGate);
        }
    });
}
require __DIR__ . "/bootstrap.php";
$requestStarted = hrtime(true);
ini_set("display_errors", "0");
securityHeaders();
deploymentGuard();
$path = rtrim(parse_url($_SERVER["REQUEST_URI"], PHP_URL_PATH) ?: "/", "/") ?: "/";
$isAdmin = $path === "/admin" || isset($_GET["admin"]);
if ($path==='/admin' && ($_GET['bazaltix-icon']??null)==='1' && in_array($_SERVER['REQUEST_METHOD'],['GET','HEAD'],true)) {
    header('Content-Type: image/svg+xml');
    header('Cache-Control: public, max-age=86400');
    echo '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="16" fill="#122540"/><path fill="#66e3c3" d="M14 12h26l10 9v6l-7 5H30l8-7v-2H25v6H14z"/><path fill="#fff" d="M14 32h12v10h13v-2l-7-6h13l7 6v5l-10 8H14z"/></svg>';
    exit;
}
if (!$isAdmin && $path === "/" && isset($_GET["cms-image"])) serveImageCopy($_GET["cms-image"]);
$route = null;
try {
    if (!$isAdmin) {
        header("X-Service-Cache: BYPASS");
        $route = cacheProbe($path, $requestStarted);
    }
    require_once ROOT . "/core.php";
    if(!$isAdmin&&$path==='/'&&isset($_GET['cms-event']))statsEndpoint();
    require_once ROOT . "/render.php";
    if ($isAdmin) {
        require_once ROOT . "/api.php";
    }
    // Start the compact editor snapshot only after acquiring the session lock.
    $compactRead = $isAdmin && $_SERVER['REQUEST_METHOD'] === 'GET'
        && ($_GET['api'] ?? '') === 'state' && compactApi() && !isset($_GET['industryPreview']);
    $d = $compactRead ? null : ($isAdmin ? readActiveSite() : readPublicSite());
    if (!$isAdmin && db()?->inTransaction()) {
        db()->commit();
    }
} catch (Throwable $e) {
    logCmsFailure('storage', $e);
    http_response_code(503);
    echo "Bazaltix CMS: проверьте PHP PDO SQLite, хранилище и инструкцию по обновлению.";
    exit();
}
if (!$isAdmin && $path === "/" && isset($_GET["submit-form"])) {
    handleRequestPost();
}
if ($isAdmin) {
    header("Cache-Control: no-store");
    if (adminLocked()) {
        header("X-Robots-Tag: noindex, nofollow");
        http_response_code(503);
        if (isset($_GET["api"])) {
            reply(["error" => "Административный доступ временно заблокирован."], 503);
        }
        exit("Административный доступ временно заблокирован. Обратитесь к владельцу хостинга.");
    }
    header("X-Robots-Tag: noindex, nofollow");
    sessionConfig();
    if (isset($_GET["admin"]) && $path !== "/admin") {
        header("Location: /admin", true, 302);
        exit();
    }
    if ($path === '/admin' && ($_GET['hub'] ?? '') === 'search' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        header('Cache-Control: no-store');
        require_once ROOT . '/hub-login.php';
        $auth = $_SERVER['HTTP_AUTHORIZATION'] ?? '';
        try {
            $query = json_decode(file_get_contents('php://input', false, null, 0, 2048), true)['query'] ?? null;
            $actor = str_starts_with($auth, 'Bearer ') ? hubActor($d, substr($auth, 7),
                (string)getenv('BAZALTIX_HUB_ORIGIN'), (string)getenv('BAZALTIX_HUB_KEY'),
                ROOT . '/storage/hub-tickets.sqlite', false, true) : null;
            if ($actor !== null && is_string($query) && preg_match('/^.{2,100}$/uD', trim($query))) {
                $results = hubSearch($d, $actor, trim($query));
                if ($results !== null) reply(['results'=>$results]);
            }
        } catch (Throwable $e) {
            logCmsFailure('hub-search', $e);
        }
        reply(['error'=>'Поиск недоступен'], 403);
    }
    if ($path === '/admin' && ($_GET['hub'] ?? '') === 'inbox' && $_SERVER['REQUEST_METHOD'] === 'GET') {
        require_once ROOT . '/hub-login.php';
        $auth = $_SERVER['HTTP_AUTHORIZATION'] ?? '';
        try {
            $actor = str_starts_with($auth, 'Bearer ') ? hubActor($d, substr($auth, 7),
                (string)getenv('BAZALTIX_HUB_ORIGIN'), (string)getenv('BAZALTIX_HUB_KEY'),
                ROOT . '/storage/hub-tickets.sqlite', true) : null;
            if ($actor !== null) reply(['events'=>hubInbox($d, $actor)]);
        } catch (Throwable $e) {
            logCmsFailure('hub-inbox', $e);
        }
        reply(['error'=>'Доступ к ленте закрыт'], 403);
    }
    session_start();
    if ($compactRead) {
        try {
            $snapshotDb = db();
            $snapshotDb?->beginTransaction();
            $d = readActiveSite();
        } catch (Throwable $e) {
            if (isset($snapshotDb) && $snapshotDb->inTransaction()) $snapshotDb->rollBack();
            apiFailure('snapshot', $e, 'Не удалось прочитать данные сайта.', 503);
        }
    }
    if (
        !empty($_SESSION["ok"]) &&
        (($_SESSION["hubUntil"] ?? PHP_INT_MAX) <= time() || !(($_GET["api"] ?? "") === "requests-count" ? validAdminSession($d) : touchAdminSession($d)))
    ) {
        forgetAdminSession();
        $_SESSION = [];
    }
    if ($path === '/admin' && ($_GET['hub'] ?? '') === '1' && $_SERVER['REQUEST_METHOD'] === 'POST') {
        require_once ROOT . '/hub-login.php';
        try {
            $verified = readActiveSite();
            $actor = hubActor($verified, $_POST['ticket'] ?? '', (string)getenv('BAZALTIX_HUB_ORIGIN'),
                (string)getenv('BAZALTIX_HUB_KEY'), ROOT . '/storage/hub-tickets.sqlite');
            if ($actor !== null) {
                $GLOBALS['loginActor'] = $actor;
                $verified = verifySecondFactor($verified, '');
                forgetAdminSession();
                $_SESSION = [];
                if (!session_regenerate_id(true)) throw new RuntimeException();
                registerAdminSession($verified);
                $_SESSION['hubUntil'] = time() + 900;
                auditEvent('login');
                header('Location: /admin', true, 303);
                exit();
            }
        } catch (Throwable $e) {
            logCmsFailure('hub-login', $e);
        }
        http_response_code(403);
        exit('<meta charset="utf-8">Вход через Hub недоступен. <a href="/admin">Войти локально</a>');
    }
    $_SESSION["csrf"] ??= bin2hex(random_bytes(32));
    if(isset($_GET['industryPreview']) && $_SERVER['REQUEST_METHOD']==='GET'){
        $setup=empty($d['auth'])&&(!empty($d['installToken'])||fileInstallCode()!=='');
        if(!$setup&& (empty($_SESSION['ok'])||actorName()!=='owner')){http_response_code(403);exit;}
        previewIndustry(s($_GET['industryPreview']),s($_GET['section']??''));
    }
    if (isset($_GET["api"])) {
        runApi($compactRead ? $d : null);
    }
    $err = "";
    if ($_SERVER["REQUEST_METHOD"] === "POST") {
        if (!hash_equals($_SESSION["csrf"], s($_POST["csrf"] ?? ""))) {
            http_response_code(403);
            exit("Недействительный запрос");
        }
        try {
            $action = s($_POST["action"] ?? "");
            if ($action === "logout") {
                if (!empty($_SESSION["ok"])) {
                    auditEvent("logout");
                }
                endAdminSession();
                header("Location: /admin", true, 303);
                exit();
            }
            if (!in_array($action, ["install", "login"], true)) {
                throw new RuntimeException("Недействительная операция.");
            }
            umask(0077);
            $lock = fopen(ROOT . "/storage/login.lock", "c+");
            if (!$lock || !flock($lock, LOCK_EX)) {
                if (is_resource($lock)) fclose($lock);
                throw new RuntimeException("Не удалось проверить вход.");
            }
            try {
                $buckets = json_decode(stream_get_contents($lock, 262144) ?: "{}", true) ?: [];
                $now = time();
                $buckets = array_filter($buckets, fn($b) => is_array($b) && ($b["until"] ?? 0) > $now);
                $peer = hash_hmac("sha256", $_SERVER["REMOTE_ADDR"] ?? "unknown", authFingerprint($d));
                if (!isset($buckets[$peer]) && count($buckets) >= 2048) {
                    throw new RuntimeException("Слишком много попыток. Повторите через несколько минут.");
                }
                $attempt = $buckets[$peer] ?? ["count" => 0, "until" => $now + 300];
                if ($attempt["count"] >= 10) {
                    throw new RuntimeException("Слишком много попыток. Повторите через несколько минут.");
                }
                $attempt["count"]++;
                $buckets[$peer] = $attempt;
                writeAttemptState($lock, $buckets);
                if ($action === "install") {
                    install(
                        is_string($_POST["password"] ?? null) ? $_POST["password"] : "",
                        s($_POST["token"] ?? ""),
                        $_POST,
                    );
                    if (is_file(ROOT . "/storage/install-code.txt")) {
                        @unlink(ROOT . "/storage/install-code.txt");
                    }
                    $verified = readActiveSite();
                } else {
                    // Release the pre-lock page tree before rechecking credentials under the lock.
                    $d = array_intersect_key($d, array_flip(["auth", "staff", "twoFactor", "installToken"]));
                    $verified = readActiveSite();
                    $d = $verified;
                    $login = $_POST["login"] ?? "";
                    $login = is_string($login) ? strtolower(trim($login)) : "!";
                    if ($login === "") {
                        $login = "owner";
                    }
                    $candidate = $login === "owner" ? $verified : $verified["staff"][$login] ?? [];
                    if (
                        !$verified["auth"] ||
                        !is_string($_POST["password"] ?? null) ||
                        strlen($_POST["password"]) > 72 ||
                        !password_verify($_POST["password"], $candidate["auth"] ?? $verified["auth"]) ||
                        empty($candidate["auth"]) ||
                        !empty($candidate["blocked"])
                    ) {
                        auditEvent("login-failed");
                        throw new RuntimeException("Неверный пароль.");
                    }
                    $GLOBALS["loginActor"] = $login;
                    $verified = verifySecondFactor($verified, s($_POST["code"] ?? "", 32));
                }
                unset($buckets[$peer]);
                writeAttemptState($lock, $buckets);
                forgetAdminSession();
                $_SESSION = [];
                if (!session_regenerate_id(true)) {
                    throw new RuntimeException("Не удалось создать сессию.");
                }
                registerAdminSession($verified);
                auditEvent($action === "install" ? "install" : "login");
                $edit = s($_GET["edit"] ?? "");
                header(
                    "Location: /admin" . (preg_match('/^[a-f0-9]{16}$/D', $edit) ? "?edit=" . $edit : ""),
                    true,
                    303,
                );
                exit();
            } finally {
                flock($lock, LOCK_UN);
                fclose($lock);
            }
        } catch (PDOException | JsonException $e) {
            logCmsFailure('authentication', $e);
            $err = 'Не удалось выполнить вход. Проверьте хранилище сайта.';
        } catch (RuntimeException $e) {
            $err = $e->getMessage();
        } finally {
            unset($GLOBALS["loginActor"]);
        }
    }
    echo '<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><meta name="csrf-token" content="' .
        e($_SESSION["csrf"]) .
        '"><title>Bazaltix CMS · Управление</title><link rel="icon" type="image/svg+xml" href="/admin?bazaltix-icon=1"><link rel="stylesheet" href="/assets/admin.css?v=' .
        e(VERSION) .
        '"></head><body>';
    if (empty($_SESSION["ok"])) {
        echo '<main class="login"><div class="auth-brand"><span class="mark" aria-hidden="true"></span><h1>Bazaltix CMS</h1><small>v' . e(VERSION) . '</small></div><p class="auth-title">' .
            ($d["auth"] ? "Вход в панель управления" : "Первичная установка") .
            "</p>";
        if ($err) {
            echo '<div class="error" role="alert">' . e($err) . "</div>";
        }
        if (!$d["auth"] && !$d["installToken"] && !fileInstallCode()) {
            echo '<h2>Подготовьте вход владельца</h2><p>Для первого запуска нужен одноразовый код. Если сайт настраивает специалист, запросите код у него.</p>
                <p>Если у вас есть терминал, выполните в папке CMS <code>php setup.php --web</code>. Сохраните выданный код и обновите эту страницу.</p>
                <details><summary>Установка через файловый менеджер</summary><p>Создайте файл <code>storage/install-code.txt</code> за пределами папки public. Запишите в него одну строку из 32–64 случайных символов 0–9 и a–f. Обновите страницу. Подробности в docs/user/USER-GUIDE.md.</p></details>
                <a class="auth-back" href="/admin">Проверить готовность</a>';
        } else {
            echo '<form method="post"><input type="hidden" name="csrf" value="' .
                e($_SESSION["csrf"]) .
                '"><input type="hidden" name="action" value="' .
                ($d["auth"] ? "login" : "install") .
                '">';
            if (!$d["auth"]) {
                installationFields();
                $view = ($_POST['wizard'] ?? '') === 'full' ? 'full' : 'steps';
                echo '<input type="hidden" name="wizard" value="' . $view . '">
                    <label>Одноразовый код установки<input name="token" type="password" autocomplete="off" required aria-describedby="code-help"></label>
                    <p id="code-help">Вставьте код из терминала или файла install-code.txt. Он нужен только для установки.</p>';
            }
            if ($d["auth"]) {
                echo '<label>Логин<input name="login" placeholder="owner" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="32"></label>';
            }
            echo '<label>Пароль<input name="password" type="password" required autocomplete="' .
                ($d["auth"] ? "current-password" : "new-password") .
                '"></label>' .
                (secondFactorEnabled($d) || !empty($d["staff"])
                    ? '<label>Код приложения или резервный код (если включена 2FA)<input name="code" autocomplete="one-time-code" maxlength="32"></label>'
                    : "") .
                '<button class="primary">' .
                ($d["auth"] ? "Войти" : "Установить") .
                "</button></form>";
        }
        echo '<a class="auth-back" href="/">← Вернуться на сайт</a></main></body></html>';
        exit();
    }
    // Only authenticated admin HTML receives the browser recovery key.
    $recoveryKey = base64_encode(
        hash_hmac("sha256", "service-cms:local-page-recovery:v1", authFingerprint($d), true),
    );
    echo '<meta name="page-recovery" content="' .
        e($recoveryKey) .
        '"><div id="app" data-form-catalog="' . e(json_encode(bzFormsCatalog()['forms'], JSON_THROW_ON_ERROR)) . '"></div><noscript>Для редактора нужен JavaScript.</noscript><script src="/assets/admin.js?v=' .
        e(VERSION) .
        '-forms1" defer></script></body></html>';
    exit();
}
if ($_SERVER["REQUEST_METHOD"] !== "GET" && $_SERVER["REQUEST_METHOD"] !== "HEAD") {
    http_response_code(405);
    header("Allow: GET, HEAD");
    exit();
}
if ($path === "/robots.txt") {
    header("Content-Type: text/plain; charset=utf-8");
    echo $d["settings"]["live"]
        ? "User-agent: *\nDisallow: /admin\n" .
            ($d["settings"]["baseUrl"] ? "Sitemap: " . $d["settings"]["baseUrl"] . "/sitemap.xml" . "\n" : "")
        : "User-agent: *\nDisallow: /\n";
    exit();
}
if ($path === "/sitemap.xml") {
    header("Content-Type: application/xml; charset=utf-8");
    echo '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">';
    if ($d["settings"]["live"] && $d["settings"]["baseUrl"]) {
        foreach (publicPages($d) as $p) {
            if (!empty($p["noindex"])) continue;
            echo "<url><loc>" . e($d["settings"]["baseUrl"] . pagePath($p, $d)) . "</loc></url>";
        }
        echo "<url><loc>" . e($d["settings"]["baseUrl"] . "/legal") . "</loc></url>";
    }
    echo "</urlset>";
    exit();
}
if ($path === "/legal" || ($path === "/" && ($_GET["page"] ?? "") === "legal")) {
    renderPage(page("Правовая информация", "legal", "", []), $d, false, true);
    exit();
}
$page = null;
if (isset($_GET["page"])) {
    if ($path === "/") {
        foreach (publicPages($d) as $p) {
            if ($p["slug"] === s($_GET["page"])) {
                header("Location: " . pagePath($p, $d), true, 301);
                exit();
            }
        }
    }
} elseif ($route) {
    $page = $d["pages"][$route["position"]]["published"] ?? null;
    if (!$page || pagePath($page, $d) !== $path) {
        $route = null;
        $page = null;
    }
}
if (!$page && !isset($_GET["page"])) {
    foreach (publicPages($d) as $p) {
        if (pagePath($p, $d) === $path) {
            $page = $p;
            break;
        }
    }
}
if ($page) {
    header("Vary: Cookie");
    $adminToolbar = publicAdminSession($d);
    if (isset($route["epoch"]) && !$adminToolbar) {
        ob_start();
        renderPage($page, $d);
        $html = ob_get_clean();
        cachePut($route, $html, $requestStarted);
        echo $html;
    } else {
        renderPage($page, $d, false, false, $adminToolbar);
    }
    exit();
}
if (!isset($_GET["page"]) && ($target = redirectTarget($d, $path)) !== null) {
    header("Location: " . $target, true, 301);
    exit();
}
http_response_code(404);
head("Страница не найдена");
echo '<main class="wrap"><h1>Страница не найдена</h1><a href="/">На главную</a></main></body></html>';
