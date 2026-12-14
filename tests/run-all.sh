#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mode="${1:-}"
if [[ "$mode" == "--release" ]]; then
  if [[ "${SERVICE_CMS_STORAGE:-}" == "json" ]]; then
    echo 'Release check refuses JSON: unset SERVICE_CMS_STORAGE to test PDO SQLite.' >&2; exit 2
  fi
  php -r 'if(version_compare(PHP_VERSION,"8.2.0","<") || !in_array("sqlite",PDO::getAvailableDrivers(),true) || !extension_loaded("gd") || !function_exists("imagewebp") || !function_exists("imagecreatefromstring") || !class_exists("DOMDocument") || !class_exists("XMLReader") || !class_exists("ZipArchive") || !function_exists("sodium_crypto_sign_verify_detached") || !function_exists("token_get_all") || !class_exists("finfo")) {fwrite(STDERR,"Release check requires PHP 8.2+, PDO SQLite, GD/WebP, ZIP, DOM, XMLReader, Tokenizer, Sodium and Fileinfo.\n");exit(2);} echo "Required PHP extensions: OK\n";'
  command -v node >/dev/null || { echo 'Node.js required for JS syntax checks (development only).' >&2; exit 2; }
  python3 -c 'import requests; import playwright.sync_api'
  echo 'Strict release checks: real SQLite, GD, ZIP and browser. Optional PHPMailer is checked separately in CI.'
elif [[ -n "$mode" && "$mode" != "--browser" ]]; then
  echo 'Usage: tests/run-all.sh [--browser|--release]' >&2; exit 2
fi
python3 tools/build-admin.py --check
python3 tools/release_files.py
php tests/release_cleanup.php
php tests/catalog_media.php
python3 tests/release_gate.py
python3 tests/storage_recovery.py
python3 tests/api_errors.py
if [[ "$mode" == "--release" ]]; then python3 tests/release_build.py; fi
php tests/inline240.php
php tests/media250.php
php tests/advice260.php
php tests/look270.php
php tests/geometry280.php
php tests/social2100.php
php tests/extensions2110.php
find . -maxdepth 2 -name '*.php' -print0 | xargs -0 -n1 php -l
if command -v node >/dev/null; then node --check public/assets/admin.js; node --check public/assets/site.js; node tests/search-regression.js; fi
for suite in release_version smoke install_web demo kits category_menu shared_toolbar_bulk navigation_security account_security two_factor usability design94 stage_update readiness95 audit_rc1 storage_rc3 admin_rc4 offline_backup forms102 notifications104 sessions105 notifications106 integrity106 profiles107 smtp108 editor109 performance130; do
  echo "=== $suite ==="
  python3 "tests/$suite.py"
done
browser=false
if [[ "$mode" == "--browser" || "$mode" == "--release" ]]; then
  browser=true
  for suite in browser conflict109 editor120 cache_ui130; do python3 "tests/$suite.py"; done
fi
options=()
if $browser; then options+=(--browser); fi
python3 tests/users140.py "${options[@]}"
if $browser || [[ "${SERVICE_CMS_STORAGE:-}" != "json" ]]; then
  for suite in crm150 analytics160 products170 batch190 modules200 industries210; do
    python3 "tests/$suite.py" "${options[@]}"
  done
fi
if $browser; then
  for suite in builder220 guide230 studio230 canvas240 cards240 workspace250 assistant260 \
      look270 geometry280 images290 social2100 extensions2110 content2120 updates2120 modes2130 unified2131; do
    python3 "tests/$suite.py"
  done
  python3 tests/updates2120.py --github
fi
if [[ "$mode" == "--release" ]]; then printf "Bazaltix CMS %s acceptance suite passed (target host and legal review still required).\n" "$(php -r 'require "core.php"; echo VERSION;')"; fi
