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
sys.path.insert(0, str(ROOT / "scripts"))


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


# ── Gate fingerprint 回归保护（P0 修复：改 gate 脚本必须同步刷新 release.json）────
#
# 关键原则：**校验器的 gate fingerprint 算法必须和 build_results_release.py 完全一致**。
# 这里直接 import build_results_release 模块的 _section / gates_block 来算 G1-G3，
# G4-G7 各自有独立的 fingerprint() 函数直接 import。

import build_results_release  # noqa: E402


def _compute_gate_fingerprint(gate_id: str) -> str:
    """用 build_results_release.gates_block() 的真实算法算每个 gate 的契约指纹。"""
    # 直接让 gates_block() 算一遍——和 release.json 生成时用的算法一字不差
    all_gates = build_results_release.gates_block()
    for g in all_gates:
        if g["gate_id"] == gate_id:
            return g["output_sha256"]
    raise KeyError(f"未知 gate_id: {gate_id}")


def test_gate_fingerprints_in_release_json_match_live_compute():
    """遍历所有 phase 的 release.json，每个 gate 的 output_sha256 必须等于实算值。

    M4-G2 修复前 interface_gate.fingerprint() 把 `warnings` 字段算进了契约指纹，
    但 build_results_release.py（CI 里不带 GH_TOKEN）生成的 fp 和本地带 token 跑
    validate_release --verify-only 复算的 fp 不一致——这条测试就是要在下次改 gate
    脚本时立刻把漂移炸出来，而不是等用户跑到 release.json 才发现。
    """
    release_paths = sorted(RESULTS.glob("phase*/**/release.json"))
    assert release_paths, "没找到 phase 的 release.json"

    # 每个 gate_id 只实算一次，避免反复跑同一脚本
    cache: dict[str, str] = {}
    drift: list[str] = []
    for path in release_paths:
        release = json.loads(path.read_text(encoding="utf-8"))
        for gate in release.get("gates", []):
            gid = gate["gate_id"]
            computed = cache.get(gid)
            if computed is None:
                computed = _compute_gate_fingerprint(gid)
                cache[gid] = computed
            declared = gate["output_sha256"]
            if declared != computed:
                drift.append(
                    f"{path.parent.name}:{gid} 声明 {declared[:12]}… 实算 {computed[:12]}…"
                )
    assert not drift, (
        "gate fingerprint 漂移（有人改 gate 脚本但没刷新 release.json）：\n" + "\n".join(drift)
    )


def test_gate_payloads_are_platform_neutral():
    """跨机一致：写进指纹的门载荷不得含 OS 分隔符或本机绝对路径。

    上面那条只证明**同机**自洽；同机稳定 ≠ 跨机稳定。CI run #66 的 G1b 就是被
    这个差别打红的：`ledger_gate` 早先用 `str()` 输出 `data\\registry`，Linux 上
    重算成 `data/registry`，G4 指纹随之改变 → 六个 phase 的 release.json 集体
    DRIFT（Windows 本地跑却全绿）。载荷里出现绝对路径是同一类问题。
    """
    import data_policy_gate
    import interface_gate
    import ledger_gate
    import recompute_gate
    import schema_gate

    payloads = {
        "G1_schema": schema_gate.run_gate(ROOT, strict=True, ignore_release_digest=True),
        "G4_ledger": ledger_gate.run_gate(ROOT / "data" / "registry", check_nv=False),
        "G7_data_policy": data_policy_gate.run_gate(
            ROOT, scope_override=build_results_release.RELEASE_SCOPE
        ),
        "G5_recompute": recompute_gate.run_gate(ROOT),
        "G6_interface": interface_gate.run_gate(ROOT),
    }
    for gid, payload in payloads.items():
        blob = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        assert "\\" not in blob, f"{gid} 载荷含反斜杠 → 指纹被 Windows 钉死，Linux 上必 DRIFT"
        assert str(ROOT) not in blob, f"{gid} 载荷含本机绝对路径 {ROOT} → 换机器算不出同一指纹"
