"""Phase 4 驱动基因面板：覆盖率与独立复算一致性（无网络）。"""

from __future__ import annotations

import csv
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "phase4_driver_trackability" / "R-2026-12-17.1" / "artifacts"

pytestmark = pytest.mark.skipif(
    not (OUT / "trackability.csv").is_file(),
    reason="Phase 4 产物未生成（需先运行 scripts/fetch_driver_panel.py）",
)


def test_recompute_matches_summary():
    proc = subprocess.run(
        [sys.executable, "scripts/recompute_trackability.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = json.loads((OUT / "recompute_diff.json").read_text(encoding="utf-8"))
    assert report["status"] == "match"
    assert report["diffs"] == []


def test_panel_coverage_is_accounted_for():
    manifest = json.loads((OUT / "harvest_manifest.json").read_text(encoding="utf-8"))
    with (OUT / "trackability.csv").open(encoding="utf-8", newline="") as fh:
        fetched = list(csv.DictReader(fh))
    with (OUT / "not_fetched.csv").open(encoding="utf-8", newline="") as fh:
        missing = list(csv.DictReader(fh))
    assert manifest["panel_size"] == len(fetched) + len(missing)
    assert manifest["fetched_genes"] == len(fetched)
    assert manifest["not_fetched_genes"] == len(missing)
    # 未抓到的基因必须有明确原因，不能静默缺失
    assert all(r["reason"] for r in missing)


def test_matrix_dimensions():
    matrix = json.loads((OUT / "presence_absence_panel.json").read_text(encoding="utf-8"))
    with (OUT / "trackability.csv").open(encoding="utf-8", newline="") as fh:
        genes = {r["gene"] for r in csv.DictReader(fh)}
    species = matrix["model_species"]
    assert len(species) == 9
    for _tid, block in matrix["matrix"].items():
        assert set(block["genes"]) == genes
