"""G7 数据与许可门：矩阵判定、default deny、controlled 拒收、product 级过许可。"""

from __future__ import annotations

import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import data_policy_gate as gate  # noqa: E402

MATRIX = gate.load_matrix(ROOT)
RELEASES = {d.parent.name: d for d in sorted((ROOT / "results").glob("phase*/R-2026-12-17.1"))}


def test_matrix_default_deny_and_scopes():
    assert gate.normalize_license("OMA research-use only (no redistribution)", MATRIX) == (
        "OMA-research-use"
    )
    assert gate.normalize_license("CC BY 4.0", MATRIX) == "CC-BY-4.0"
    assert gate.normalize_license("proprietary-weird", MATRIX) == "unknown"

    oma_in = gate.decide(MATRIX, "OMA-research-use", "restricted", "in_repo_research")
    oma_public = gate.decide(MATRIX, "OMA-research-use", "restricted", "public_release")
    assert oma_in["allowed"] is True
    assert oma_public["allowed"] is False

    ncbi = gate.decide(MATRIX, "NCBI-public-domain", "open", "redistribution")
    assert ncbi["allowed"] is True

    unknown = gate.decide(MATRIX, "unknown", "open", "in_repo_research")
    assert unknown["allowed"] is False

    controlled = gate.decide(MATRIX, "CC0-1.0", "controlled", "in_repo_research")
    assert controlled["allowed"] is False


def test_repository_passes_as_in_repo_only():
    result = gate.run_gate(ROOT)
    assert result["status"] == "pass"
    assert result["counts"] == {}
    assert {r["release_scope"] for r in result["releases"]} == {"in_repo_only"}
    assert sum(r["artifacts"] for r in result["releases"]) == 158


def test_public_scope_blocks_oma_artifacts():
    violations, stats = gate.scan_release(
        RELEASES["phase3_ctdna_panel"], MATRIX, gate.read_provenance(ROOT), scope_override="public"
    )
    assert stats["use_scope"] == "public_release"
    assert any(v["code"] == "PRODUCT_LICENSE_BLOCKED" for v in violations)
    assert stats["blocked"] == stats["artifacts"]


def test_controlled_access_is_rejected_even_in_repo():
    provenance = gate.read_provenance(ROOT)
    ref = "provenance:ncbi:datasets:2026-12-17"
    provenance[ref] = {**provenance[ref], "access_class": "controlled"}
    violations, _ = gate.scan_release(RELEASES["phase2c_assembly_quality"], MATRIX, provenance)
    assert any(
        v["code"] == "PRODUCT_LICENSE_BLOCKED" and "controlled" in v["detail"] for v in violations
    )


def test_redistribution_overclaim_is_product_level():
    provenance = gate.read_provenance(ROOT)
    ref = "provenance:oma:phase3:2026-12-17"
    provenance[ref] = {**provenance[ref], "redistribution_allowed": True}
    violations, _ = gate.scan_release(RELEASES["phase3_ctdna_panel"], MATRIX, provenance)
    assert any(v["code"] == "REDISTRIBUTION_OVERCLAIM" for v in violations)


def test_missing_scope_and_forbidden_key(tmp_path):
    source = RELEASES["phase2c_assembly_quality"]
    target = tmp_path / "R-2026-12-17.1"
    shutil.copytree(source, target)
    release = json.loads((target / "release.json").read_text(encoding="utf-8"))
    release.pop("release_scope")
    (target / "release.json").write_text(json.dumps(release), encoding="utf-8")
    manifest = json.loads((target / "run_manifest.json").read_text(encoding="utf-8"))
    manifest["artifacts"][0]["path"] = "patient_id.csv"
    (target / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    violations, _ = gate.scan_release(target, MATRIX, gate.read_provenance(ROOT))
    codes = {v["code"] for v in violations}
    assert "MISSING_RELEASE_SCOPE" in codes
    assert "FORBIDDEN_KEY" in codes


def test_gate_fingerprint_is_stable():
    assert gate.fingerprint(gate.run_gate(ROOT)) == gate.fingerprint(gate.run_gate(ROOT))
