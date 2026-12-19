"""产物级 provenance 关联（M3 第四组第一步）：只校验关联，不做许可判定。"""

from __future__ import annotations

import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_release  # noqa: E402

RELEASES = sorted((ROOT / "results").glob("phase*/R-2026-12-17.1"))


def test_every_release_links_all_artifacts():
    assert RELEASES, "没有可校验的 release"
    for release_dir in RELEASES:
        errors, linked, total = validate_release.provenance_link_errors(ROOT, release_dir)
        assert errors == [], f"{release_dir.parent.name}: {errors}"
        assert linked == total and total > 0


def test_artifacts_mirror_files():
    for release_dir in RELEASES:
        manifest = json.loads((release_dir / "run_manifest.json").read_text(encoding="utf-8"))
        assert [a["path"] for a in manifest["artifacts"]] == [f["path"] for f in manifest["files"]]
        summary = manifest["provenance_summary"]
        assert summary["linked"] == summary["total"] == manifest["data_files"]
        assert summary["unresolved"] == []


def _mutate(tmp_path: pathlib.Path, mutate) -> pathlib.Path:
    source = ROOT / "results" / "phase2c_assembly_quality" / "R-2026-12-17.1"
    target = tmp_path / "release"
    shutil.copytree(source, target)
    manifest_path = target / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    mutate(manifest)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def test_missing_ref_is_reported(tmp_path):
    def drop_ref(manifest):
        manifest["artifacts"][0]["provenance_ref"] = None

    errors, _, _ = validate_release.provenance_link_errors(ROOT, _mutate(tmp_path, drop_ref))
    assert any(error.startswith("MISSING_PROVENANCE_REF:") for error in errors)


def test_dangling_ref_is_reported(tmp_path):
    def bogus_ref(manifest):
        manifest["artifacts"][0]["provenance_ref"] = "provenance:does-not-exist"

    errors, _, _ = validate_release.provenance_link_errors(ROOT, _mutate(tmp_path, bogus_ref))
    assert any(error.startswith("DANGLING_PROVENANCE:") for error in errors)


def test_artifacts_and_files_must_agree(tmp_path):
    def drop_artifact(manifest):
        manifest["artifacts"].pop()

    errors, _, _ = validate_release.provenance_link_errors(ROOT, _mutate(tmp_path, drop_artifact))
    assert any("artifacts[] 与 files[] 不一致" in error for error in errors)
