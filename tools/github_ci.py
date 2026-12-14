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
        env:
          TEST_BROWSER: ${{ matrix.browser }}
      - name: Test installation archive and rollback
        if: matrix.php == '8.4' && matrix.browser == 'chromium'
        run: |
          python3 tools/github_ci.py --candidate "$RUNNER_TEMP/fixture"
          python3 tests/updates2120.py --github --package "$RUNNER_TEMP/fixture/"*.zip
  candidate:
    if: github.event_name != 'pull_request'
    needs: check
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
