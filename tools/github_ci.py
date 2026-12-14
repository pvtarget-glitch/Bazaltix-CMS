"""Install the repository-only workflow or build a candidate without signing keys."""
import argparse
import hashlib
from pathlib import Path
import subprocess
from release_files import ROOT, check_inventory, write_archive

WORKFLOW = '.github/workflows/bazaltix.yml'
YAML = """name: Bazaltix CMS
on:
  pull_request:
  push:
    branches: [main]
    tags: ['v*']
  workflow_dispatch:
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        php: ['8.2', '8.3', '8.4']
        browser: [chromium]
        include:
          - php: '8.4'
            browser: firefox
          - php: '8.4'
            browser: webkit
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: shivammathur/setup-php@v2
        with:
          php-version: ${{ matrix.php }}
          extensions: pdo_sqlite, sqlite3, gd, zip, fileinfo, iconv, sodium, dom, xmlreader, tokenizer
          coverage: none
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: |
          python -m pip install requests playwright
          python -m playwright install --with-deps ${{ matrix.browser }}
      - run: |
          python3 tools/release_files.py --git
          python3 tools/build-admin.py --check
          php tools/check-integrity.php
          git ls-files -z '*.php' | xargs -0 -n1 php -l
          python3 tests/release_version.py
          python3 tests/install_web.py
          python3 tests/guide230.py
          python3 tests/release_build.py
          php tests/catalog_media.php
          python3 tests/release_gate.py
          python3 tests/storage_recovery.py
          python3 tests/smoke.py
        env:
          TEST_BROWSER: ${{ matrix.browser }}
      - name: Test installation archive and rollback
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        run: |
          python3 tests/builder220.py
          python3 tools/github_ci.py --candidate "$RUNNER_TEMP/fixture"
          python3 tests/updates2120.py --github --package "$RUNNER_TEMP/fixture/"*.zip
      - name: Check authentication, roles and storage
        if: matrix.browser == 'chromium'
        run: |
          python3 tests/storage_rc3.py
          python3 tests/admin_rc4.py
          python3 tests/api_errors.py
          python3 tests/navigation_security.py
          python3 tests/account_security.py
          python3 tests/two_factor.py
          python3 tests/sessions105.py
          python3 tests/users140.py
      - name: Exercise large SQLite site
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        run: python3 tools/scale-benchmark.py --requests 3 --memory-limit 128M
      - name: Audit optional mail dependency and build offline MIME
        if: matrix.php == '8.2'
        run: |
          export COMPOSER=composer-smtp.json
          composer validate --no-check-publish
          composer update --no-interaction --no-plugins --no-scripts --no-dev --prefer-dist
          composer audit --no-dev --no-plugins
          test -f vendor/smtp/autoload.php
          python3 tests/smtp108.py
      - uses: actions/checkout@v4
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        with:
          ref: 48d6cfa7b510f37b09a0bebf8dcf17cdccce0817
          path: previous
          persist-credentials: false
      - uses: actions/checkout@v4
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        with:
          ref: bc72c593e7427b0f5e06d421b376c18e5ad8c83f
          path: stable
          persist-credentials: false
      - uses: actions/checkout@v4
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        with:
          ref: 3f495e4648d14a2344b450f72873fa3881b4f623
          path: latest
          persist-credentials: false
      - name: Verify upgrade from 2.14.2, 2.14.1 and 2.14.0 and rollback with a disposable signature
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        run: |
          set -eu
          python3 latest/tools/github_ci.py --candidate "$RUNNER_TEMP/latest"
          python3 stable/tools/github_ci.py --candidate "$RUNNER_TEMP/stable"
          python3 previous/tools/github_ci.py --candidate "$RUNNER_TEMP/prior"
          work=$(mktemp -d)
          trap 'rm -rf "$work"' EXIT
          php tools/sign-release.php keygen "$work/test.key" > "$work/bazaltix-release.pub"
          python3 tools/build-release.py "$work/out" --previous 2.14.2 2.14.1 2.14.0 --secret "$work/test.key" --public "$work/bazaltix-release.pub"
          cp "$work/bazaltix-release.pub" "$work/out/"
          cmp "$RUNNER_TEMP/fixture/"*.zip "$work/out/"*.zip
          python3 tests/stable_upgrade.py "$RUNNER_TEMP/latest/"*.zip "$work/out"
          python3 tests/stable_upgrade.py "$RUNNER_TEMP/stable/"*.zip "$work/out"
          python3 tests/stable_upgrade.py "$RUNNER_TEMP/prior/"*.zip "$work/out"
  hosting:
    runs-on: ubuntu-24.04
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        profile: [apache82, nginx83, nginx84]
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: python3 -m pip install requests
      - run: python3 -u tests/hosting.py ${{ matrix.profile }}
  offline:
    runs-on: ubuntu-22.04
    timeout-minutes: 10
    strategy:
      matrix:
        python: ['3.8', '3.10']
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python }}
      - uses: shivammathur/setup-php@v2
        with:
          php-version: '8.2'
          extensions: pdo_sqlite, sqlite3, gd, zip, sodium
          coverage: none
      - run: |
          python3 tests/offline_backup.py
          python3 tests/stage_update.py
  candidate:
    if: github.event_name != 'pull_request'
    needs: [check, offline, hosting]
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - run: python3 tools/github_ci.py --candidate "$RUNNER_TEMP/candidate"
      - uses: actions/upload-artifact@v4
        with:
          name: bazaltix-candidate-${{ github.sha }}
          path: ${{ runner.temp }}/candidate/
          if-no-files-found: error
  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main' && github.event.head_commit.message == 'Publish Bazaltix CMS v2.14.3'
    needs: candidate
    runs-on: ubuntu-24.04
    timeout-minutes: 12
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false
      - uses: actions/download-artifact@v4
        with:
          name: bazaltix-candidate-${{ github.sha }}
          path: dist
      - uses: shivammathur/setup-php@v2
        with:
          php-version: '8.4'
          extensions: pdo_sqlite, sqlite3, gd, zip, fileinfo, iconv, sodium, dom, xmlreader, tokenizer
          coverage: none
      - name: Verify offline signature and prepare release assets
        run: |
          set -eu
          cp .github/releases/v2.14.3-from-2.14.1.json dist/release-channel-from-2.14.1.json
          cp .github/releases/v2.14.3-from-2.14.0.json dist/release-channel-from-2.14.0.json
          cp .github/releases/v2.14.3.json dist/release-channel.json
          echo 'D/nysz8Q8eNIE2fEfN4UNihZmmwDy3Ovr9lhHTch9g0=' > dist/bazaltix-release.pub
          cp tools/sign-release.php dist/
          cd dist
          sha256sum -c SHA256SUMS.txt
          sha256sum bazaltix-cms-v2.14.3.zip
          php sign-release.php verify bazaltix-release.pub release-channel.json bazaltix-cms-v2.14.3.zip
          php sign-release.php verify bazaltix-release.pub release-channel-from-2.14.1.json bazaltix-cms-v2.14.3.zip
          php sign-release.php verify bazaltix-release.pub release-channel-from-2.14.0.json bazaltix-cms-v2.14.3.zip
          sha256sum bazaltix-cms-v2.14.3.zip release-channel.json release-channel-from-2.14.1.json release-channel-from-2.14.0.json bazaltix-release.pub sign-release.php > SHA256SUMS.txt
      - uses: actions/checkout@v4
        with:
          ref: 48d6cfa7b510f37b09a0bebf8dcf17cdccce0817
          path: previous
          persist-credentials: false
      - uses: actions/checkout@v4
        with:
          ref: bc72c593e7427b0f5e06d421b376c18e5ad8c83f
          path: stable
          persist-credentials: false
      - uses: actions/checkout@v4
        with:
          ref: 3f495e4648d14a2344b450f72873fa3881b4f623
          path: latest
          persist-credentials: false
      - name: Test upgrade from compact 2.14.2, 2.14.1 and 2.14.0
        run: |
          python3 -m venv "$RUNNER_TEMP/venv"
          source "$RUNNER_TEMP/venv/bin/activate"
          pip install playwright
          python -m playwright install --with-deps chromium
          python3 latest/tools/github_ci.py --candidate "$RUNNER_TEMP/latest"
          python3 stable/tools/github_ci.py --candidate "$RUNNER_TEMP/stable"
          python3 previous/tools/github_ci.py --candidate "$RUNNER_TEMP/prior"
          python tests/stable_upgrade.py "$RUNNER_TEMP/latest/"*.zip dist
          python tests/stable_upgrade.py "$RUNNER_TEMP/stable/"*.zip dist
          python tests/stable_upgrade.py "$RUNNER_TEMP/prior/"*.zip dist
      - name: Publish signed assets
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          gh release create v2.14.3 --target "$GITHUB_SHA" --latest --title 'Bazaltix CMS 2.14.3 Stable' --notes-file .github/releases/v2.14.3.md dist/bazaltix-cms-v2.14.3.zip dist/release-channel.json dist/release-channel-from-2.14.1.json dist/release-channel-from-2.14.0.json dist/bazaltix-release.pub dist/sign-release.php dist/SHA256SUMS.txt
      - name: Verify live GitHub upgrade and rollback
        run: |
          for delay in 5 15 30; do
            sleep "$delay"
            if "$RUNNER_TEMP/venv/bin/python" tests/stable_upgrade.py "$RUNNER_TEMP/latest/"*.zip dist --live && "$RUNNER_TEMP/venv/bin/python" tests/stable_upgrade.py "$RUNNER_TEMP/stable/"*.zip dist --live && "$RUNNER_TEMP/venv/bin/python" tests/stable_upgrade.py "$RUNNER_TEMP/prior/"*.zip dist --live; then exit 0; fi
          done
          exit 1
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--install', action='store_true')
    mode.add_argument('--candidate', type=Path)
    args = parser.parse_args()
    if args.install:
        path = ROOT / WORKFLOW
        if path.resolve() != path:
            parser.error('Workflow path must not use symbolic links')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('x', encoding='utf-8') as output:
            output.write(YAML)
        return
    dest = args.candidate.resolve()
    if dest.is_relative_to(ROOT):
        parser.error('Choose a new directory outside the source tree')
    subprocess.run(['python3', 'tools/release_files.py', '--git'], cwd=ROOT, check=True)
    subprocess.run(['python3', 'tools/build-admin.py', '--check'], cwd=ROOT, check=True)
    manifest = check_inventory()
    dest.mkdir(mode=0o700, exist_ok=False)
    archive = dest / ('bazaltix-cms-v' + manifest['version'] + '.zip')
    write_archive(archive, manifest)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (dest/'SHA256SUMS.txt').write_text(f'{digest}  {archive.name}\n')


if __name__ == '__main__':
    main()
