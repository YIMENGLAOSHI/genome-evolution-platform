#!/usr/bin/env python3
"""G7 数据与许可门：按三维矩阵判定「这批产物能不能公开/再分发」。

矩阵单一真相：`schemas/license_matrix.json`（license × access_class × use_scope）。
本门只**读**矩阵与既有产物，不改写任何数据。

判定口径
--------
- **default deny**：许可或 access_class 未命中任何规则 → 三个 scope 全 false。
- **controlled 直接拒收**：患者级 / 受控访问数据连仓内研究都不允许。
- **OMA 系**：`OMA-research-use` 仅 `in_repo_research` 为 true；release 若声明
  `release_scope: public`，其 OMA 产物判 `PRODUCT_LICENSE_BLOCKED`。
- **product 级**：以 `run_manifest.json.artifacts[].provenance_ref` 为粒度，
  `REDISTRIBUTION_OVERCLAIM` 也从 G4（记录级）迁到本门（产物级）。

退出码：0 = 通过；1 = 有违规；2 = 环境错误（矩阵缺失等）。

用法
----
    python3 scripts/data_policy_gate.py --strict
    python3 scripts/data_policy_gate.py --strict --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MATRIX_PATH = ROOT / "schemas" / "license_matrix.json"
REGISTRY = ROOT / "data" / "registry"
RESULTS = ROOT / "results"

GATE_ID = "G7_data_policy"


def canonical_json(payload: object) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")


def fingerprint(result: dict) -> str:
    return hashlib.sha256(canonical_json(result)).hexdigest()


def load_matrix(root: pathlib.Path = ROOT) -> dict:
    path = root / "schemas" / "license_matrix.json"
    if not path.is_file():
        raise SystemExit(f"missing {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def license_ids(matrix: dict) -> set[str]:
    ids = set(matrix.get("license_aliases", {}).values())
    for rule in matrix["rules"]:
        ids.update(i for i in rule["license_ids"] if i != "*")
    return ids


def normalize_license(text: str | None, matrix: dict) -> str:
    """把 provenance 里的自由文本许可归一到矩阵 id；无法识别返回 "unknown"。"""
    if not text:
        return "unknown"
    raw = str(text).strip()
    alias = matrix.get("license_aliases", {})
    if raw in alias:
        return alias[raw]
    folded = raw.casefold()
    for key, value in alias.items():
        if key.casefold() == folded:
            return value
    for known in sorted(license_ids(matrix)):
        if known.casefold() == folded:
            return known
    return "unknown"


def decide(matrix: dict, license_id: str, access_class: str, use_scope: str) -> dict:
    """返回 {allowed, reason, conditions, noncommercial_only, matched}。默认拒绝。"""
    for rule in matrix["rules"]:
        if license_id not in rule["license_ids"] and "*" not in rule["license_ids"]:
            continue
        if access_class not in rule["access_classes"] and "*" not in rule["access_classes"]:
            continue
        allow = rule["allow"].get(use_scope, False) is True
        return {
            "allowed": allow,
            "reason": rule.get("reason"),
            "conditions": rule.get("conditions", []),
            "noncommercial_only": bool(rule.get("noncommercial_only")),
            "matched": True,
        }
    return {
        "allowed": False,
        "reason": "default deny：无匹配规则",
        "conditions": [],
        "noncommercial_only": False,
        "matched": False,
    }


def read_provenance(root: pathlib.Path) -> dict[str, dict]:
    path = root / "data" / "registry" / "provenance.jsonl"
    records: dict[str, dict] = {}
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            records[record["record_id"]] = record
    return records


def forbidden_hits(payload: dict, forbidden: set[str]) -> list[str]:
    hits = []
    for key in payload:
        if str(key).casefold() in forbidden:
            hits.append(str(key))
    return hits


def scan_release(
    release_dir: pathlib.Path,
    matrix: dict,
    provenance: dict[str, dict],
    scope_override: str | None = None,
) -> tuple[list[dict], dict]:
    phase = release_dir.parent.name
    violations: list[dict] = []
    release_path = release_dir / "release.json"
    manifest_path = release_dir / "run_manifest.json"
    if not release_path.is_file() or not manifest_path.is_file():
        raise SystemExit(f"missing release/manifest in {release_dir}")
    release = json.loads(release_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    scope = scope_override or release.get("release_scope")
    if scope not in ("in_repo_only", "public"):
        violations.append(
            {
                "code": "MISSING_RELEASE_SCOPE",
                "release": phase,
                "detail": f"release_scope={scope!r}，必须是 in_repo_only 或 public",
            }
        )
        scope = "in_repo_only"
    use_scope = "public_release" if scope == "public" else "in_repo_research"
    forbidden = {k.casefold() for k in matrix.get("forbidden_keys", [])}
    commercial = bool(release.get("commercial_use"))

    licenses: dict[str, int] = {}
    blocked = 0
    checked = 0
    for artifact in manifest.get("artifacts") or []:
        path = artifact.get("path", "")
        if any(k in path.casefold() for k in forbidden):
            violations.append(
                {
                    "code": "FORBIDDEN_KEY",
                    "release": phase,
                    "artifact": path,
                    "detail": "产物名含受限键",
                }
            )
        ref = artifact.get("provenance_ref")
        if not ref:
            violations.append(
                {
                    "code": "MISSING_PROVENANCE_REF",
                    "release": phase,
                    "artifact": path,
                    "detail": "无 provenance_ref",
                }
            )
            continue
        record = provenance.get(ref)
        if record is None:
            violations.append(
                {
                    "code": "UNKNOWN_LICENSE",
                    "release": phase,
                    "artifact": path,
                    "detail": f"provenance_ref {ref} 不存在",
                }
            )
            continue
        checked += 1
        for key in forbidden_hits(record, forbidden):
            violations.append(
                {
                    "code": "FORBIDDEN_KEY",
                    "release": phase,
                    "artifact": path,
                    "detail": f"provenance 记录含受限键 {key}",
                }
            )
        license_id = normalize_license(record.get("license"), matrix)
        licenses[license_id] = licenses.get(license_id, 0) + 1
        access = record.get("access_class") or "unknown"
        verdict = decide(matrix, license_id, access, use_scope)
        if access == "controlled":
            violations.append(
                {
                    "code": "PRODUCT_LICENSE_BLOCKED",
                    "release": phase,
                    "artifact": path,
                    "detail": f"controlled 数据拒收（{license_id}）",
                }
            )
            blocked += 1
            continue
        if not verdict["allowed"]:
            violations.append(
                {
                    "code": "PRODUCT_LICENSE_BLOCKED",
                    "release": phase,
                    "artifact": path,
                    "detail": f"{license_id}/{access} 在 {use_scope} 不允许"
                    + (f"：{verdict['reason']}" if verdict["reason"] else ""),
                }
            )
            blocked += 1
        if verdict["noncommercial_only"] and commercial:
            violations.append(
                {
                    "code": "NONCOMMERCIAL_ONLY_VIOLATION",
                    "release": phase,
                    "artifact": path,
                    "detail": f"{license_id} 仅限非商业，但 release 声明 commercial_use=true",
                }
            )
        if (
            record.get("redistribution_allowed") is True
            and not decide(matrix, license_id, access, "redistribution")["allowed"]
        ):
            violations.append(
                {
                    "code": "REDISTRIBUTION_OVERCLAIM",
                    "release": phase,
                    "artifact": path,
                    "detail": (
                        f"{ref} 声明 redistribution_allowed=true，但 {license_id} 矩阵判定 false"
                    ),
                }
            )

    stats = {
        "phase": phase,
        "release_scope": scope,
        "use_scope": use_scope,
        "artifacts": len(manifest.get("artifacts") or []),
        "checked": checked,
        "blocked": blocked,
        "licenses": dict(sorted(licenses.items())),
    }
    return violations, stats


def run_gate(root: pathlib.Path = ROOT, scope_override: str | None = None) -> dict:
    matrix = load_matrix(root)
    provenance = read_provenance(root)
    results_dir = root / "results"
    violations: list[dict] = []
    releases: list[dict] = []
    for release_dir in sorted(results_dir.glob("phase*/R-2026-12-17.1")):
        found, stats = scan_release(release_dir, matrix, provenance, scope_override)
        violations.extend(found)
        releases.append(stats)
    codes: dict[str, int] = {}
    for violation in violations:
        codes[violation["code"]] = codes.get(violation["code"], 0) + 1
    if not releases:
        return {
            "gate_id": GATE_ID,
            "status": "skip",
            "matrix_version": matrix.get("matrix_version"),
            "releases": [],
            "counts": {},
            "violations": [],
        }
    return {
        "gate_id": GATE_ID,
        "status": "pass" if not violations else "fail",
        "matrix_version": matrix.get("matrix_version"),
        "releases": releases,
        "counts": dict(sorted(codes.items())),
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G7 数据与许可门")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--strict", action="store_true", help="有违规即非零退出")
    parser.add_argument("--json", action="store_true", help="输出机器可读结果")
    args = parser.parse_args(argv)

    result = run_gate(pathlib.Path(args.root).resolve())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        summary = ", ".join(
            f"{r['phase']}={r['blocked']}/{r['artifacts']} blocked" for r in result["releases"]
        )
        print(f"{result['status'].upper()}: {GATE_ID} {summary} codes={result['counts']}")
    if args.strict and result["status"] == "fail":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
