import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_catalogs_have_unique_ids_and_expected_seed_coverage():
    p = subprocess.run(
        [sys.executable, str(ROOT / "scripts/validate_catalogs.py")], capture_output=True, text=True
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert "data_sources.csv=28" in p.stdout
    assert "software.csv=16" in p.stdout
