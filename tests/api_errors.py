"""API diagnostics must not copy exception messages, traces or request data."""
import json
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    log = Path(tmp) / 'php.log'
    for kind, label in [('PDOException', 'database'), ('TypeError', 'internal'),
                        ('JsonException', 'json'), ('RuntimeException', 'runtime')]:
        code = """
        require 'bootstrap.php';
        require 'domain/helpers.php';
        require 'api.php';
        register_shutdown_function(static function () {
            if (http_response_code() !== 500) exit(3);
        });
        function auditRead(): array { throw new KIND("test-private-value\\nsecond-line"); }
        serveApiRead('audit', null);
        """.replace('KIND', kind)
        result = subprocess.run(['php', '-d', 'log_errors=1', '-d', 'error_log='+str(log),
                                 '-r', code], cwd=root, text=True, capture_output=True, check=True)
        assert json.loads(result.stdout) == {'error': 'Журнал недоступен.'} and not result.stderr
        lines = log.read_text().splitlines()
        assert len(lines) == 1 and lines[0].endswith('Bazaltix CMS: audit failed ('+label+')'), lines
        log.unlink()
print('API status, JSON and log redaction OK')
