<?php
require __DIR__ . "/core.php";
if (PHP_SAPI !== "cli") {
    exit(1);
}
try {
    if (readSite()["auth"]) {
        throw new RuntimeException("CMS уже установлена.");
    }
    if (in_array("--web", $argv, true)) {
        $token = bin2hex(random_bytes(16));
        mutate(function ($d) use ($token) {
            $d["installToken"] = hash("sha256", $token);
            return $d;
        });
        echo "Откройте /admin и введите одноразовый код: $token\n";
        exit();
    }
    echo "Придумайте пароль администратора (12–72 байта; ввод будет виден): ";
    $pass = rtrim(fgets(STDIN) ?: "", "\r\n");
    $options = getopt("", ["clean", "starter", "profile:", "theme:", "name:", "modules:", "industry:"]);
    if (isset($options["modules"])) {
        $options["modules"] = array_values(array_filter(explode(",", $options["modules"])));
        $options["profile"] = "custom";
    }
    if ($options) {
        $options["content"] = isset($options["industry"])
            ? "industry"
            : (isset($options["starter"])
                ? "starter"
                : "clean");
    }
    install($pass, null, $options ?: null);
    auditEvent("install");
    if (is_file(ROOT . "/storage/install-code.txt")) {
        @unlink(ROOT . "/storage/install-code.txt");
    }
    echo "Bazaltix CMS " . VERSION . " установлена. Запустите: php -S 127.0.0.1:8080 -t public router.php\n";
} catch (Throwable $e) {
    fwrite(STDERR, $e->getMessage() . "\n");
    exit(1);
}
