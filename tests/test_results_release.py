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


def test_legacy_map_carries_release_pointer_semantics():
    legacy_map = json.loads((RESULTS / "LEGACY_MAP.json").read_text(encoding="utf-8"))
    assert legacy_map["map_version"] == "gep_legacy_map_v2"
    pointers = [e["pointer"] for e in legacy_map["entries"] if "pointer" in e]
    # spec §2.4 的 8 个 pointer 目标目录；registry_seed 是账本状态，不建指针。
    assert len(pointers) == 8 == legacy_map["pointer_semantics"]["entry_count"]
    for pointer in pointers:
        assert pointer["pointer_version"] == "gep_release_pointer_v1"
        assert pointer["legacy_digest"].startswith("sha256:")
        if pointer["canonical"] is not None:
            assert pointer["content_match"] is True
            assert pointer["canonical_digest"].startswith("sha256:")
        assert pointer["read_only_after"]
        assert pointer["digest_recipe"].startswith("sha256 over sorted")
    not_a_release = [e for e in legacy_map["entries"] if e["status"] == "not_a_release"]
    assert all("pointer" not in e for e in not_a_release)
