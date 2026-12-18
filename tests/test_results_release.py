"""results/ 布局与清单一致性（CI 漂移检测）。

不做网络访问：只校验已提交的 results/<phase>/ 目录与 run_manifest.json / release.json 是否一致。
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def test_results_manifests_match_disk():
    proc = subprocess.run(
        [sys.executable, "scripts/build_results_release.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS:" in proc.stdout


def test_every_phase_has_manifest_and_release_lists_it():
    release = json.loads((RESULTS / "release.json").read_text(encoding="utf-8"))
    listed = {p["phase"] for p in release["phases"]}
    on_disk = {d.name for d in RESULTS.iterdir() if d.is_dir() and d.name.startswith("phase")}
    assert listed == on_disk
    for phase in release["phases"]:
        manifest = RESULTS / phase["manifest"]
        assert manifest.is_file(), f"missing {manifest}"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        assert data["phase"] == phase["phase"]
        assert data["data_files"] == len(data["files"])
        assert data["files"], f"{phase['phase']} has no files"


def test_release_totals_are_consistent():
    release = json.loads((RESULTS / "release.json").read_text(encoding="utf-8"))
    assert release["totals"]["phases"] == len(release["phases"])
    assert release["totals"]["data_files"] == sum(p["data_files"] for p in release["phases"])
