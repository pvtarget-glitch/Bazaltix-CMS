"""Observe the front controller's lock after the entry.php shutdown hook."""
import subprocess
from pathlib import Path

code = """
register_shutdown_function(static function () {
    register_shutdown_function(static function () {
        global $releaseGate;
        echo is_resource($releaseGate) ? 'held' : 'released';
    });
});
$_SERVER['REQUEST_METHOD'] = 'GET';
$_SERVER['REQUEST_URI'] = '/admin?bazaltix-icon=1';
$_GET['bazaltix-icon'] = '1';
require 'public/index.php';
"""
result = subprocess.check_output(['php', '-r', code], cwd=Path(__file__).resolve().parents[1])
assert result.endswith(b'released') and b'<svg' in result, result[-120:]
print('Front controller releases the shared lock on exit: OK')
