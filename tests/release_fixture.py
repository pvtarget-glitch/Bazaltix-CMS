"""Expected version from the shipped manifest, independent of the PHP response."""
import json
from pathlib import Path

release_version = json.loads((Path(__file__).resolve().parents[1] / 'INTEGRITY.json').read_bytes())['version']
