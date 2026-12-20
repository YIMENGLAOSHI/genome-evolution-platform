#!/usr/bin/env python3
"""G6 接口门：校验 `exports/ctdna_contract_v1/` 五文件的字段、指纹与清单一致性。

判据（全部以退出码判定）
------------------------
- `MISSING_FIELD` / `EXTRA_FIELD` / `TYPE_MISMATCH`：
  `locus_context` 行与 `prior_bundle` 条目字段不全 / 越界 / 类型错。
- `FORBIDDEN_FIELD`：出现 `contract.json.forbidden_keys` 或架构 §3.6 的禁用键。
- `FINGERPRINT_DRIFT`：`schema_fingerprint` 与 `schema_gate` 实算值不符。
- `CONTRACT_VERSION_STALE`：结构指纹与 `scripts/contract_registry.json` 登记值不符
  （结构变了没升版本）。
- `VERSION_MISMATCH`：`pkg_version` / `schema_version` / `release_id` 与仓库现状不符。
- `MANIFEST_MISMATCH`：逐文件 sha256 或记录数与内容不符，或缺文件。
- `PRIOR_INCOMPLETE` / `GRADE_OVER_CAP`：先验缺 `not_valid_for` / `strength.method`，
  或等级超字段上限。
- 架构 §3.6 第 6 条 consumer pin 只警告不阻断：
  `CONSUMER_PIN_UNKNOWN`（缺 token / 404 / 网络 → HEAD 不可解析）
  `CONSUMER_PIN_STALE`（consumer 实际 HEAD != min_consumer_commit）
  `CONSUMER_PIN_MISSING`（contract.json 缺 min_consumer_id / min_consumer_commit）

编号映射：架构 §5 把接口门记为 G5；本仓 G5 已是复算门，故接口门用 `G6_interface`
（架构的 G6「发布门」由 `validate_release.py` 承担，未占 `gate_id`）。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import pathlib
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
GATE_ID = "G6_interface"
CONTRACT_DIR = ROOT / "exports" / "ctdna_contract_v1"
REGISTRY = ROOT / "scripts" / "contract_registry.json"

ARCH_FORBIDDEN = [
    "clone",
    "chip",
    "clonality",
    "copy_number",
    "multiplicity",
    "chromatin",
    "alt_reads",
    "depth",
    "vaf",
    "day",
    "patient",
]


def resolve_consumer_head(repo: str, branch: str = "main") -> str | None:
    """向 GitHub API 询问 consumer 仓库 HEAD（短 SHA 12 位）。

    缺 token / 404 / 网络异常统一返回 None——上层据此产出 CONSUMER_PIN_UNKNOWN 警告，
    按架构 §3.6 第 6 条不阻断 gate pass。
    """
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        return None
    url = f"https://api.github.com/repos/{repo}/commits/{branch}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    sha = (data.get("sha") or "")[:12]
    return sha or None


def fingerprint(result: dict) -> str:
    """G6 契约指纹。

    排除 `warnings` 字段——它是运行时环境（有没有 GH_TOKEN 能打 GitHub API）相关的
    诊断信息，不影响契约本身。如果把它算进指纹，就会出现 "CI 不带 token 存的 fp"
    和 "本地带 token 跑的 fp" 对不上的漂移（M4-G2 修复中踩过这个坑）。
    """
    payload = {k: v for k, v in result.items() if k != "warnings"}
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def type_ok(value: object, spec: str) -> bool:
    if value is None:
        return spec.endswith("|null")
    if spec.startswith("string"):
        return isinstance(value, str)
    if spec.startswith("number"):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if spec.startswith("integer"):
        return isinstance(value, int) and not isinstance(value, bool)
    return True


def check_contract(contract: dict, problems: list[str]) -> None:
    required = {
        "contract_version": str,
        "contract_structure_fingerprint": str,
        "pkg_version": str,
        "schema_version": str,
        "release_id": str,
        "generated_run_id": str,
        "min_consumer_commit": str,
        "schema_fingerprint": str,
        "locus_fields": list,
        "locus_types": dict,
        "evidence_columns": list,
        "prior_fields": list,
        "field_policy": list,
        "forbidden_keys": list,
        "files": list,
    }
    for key, expect in required.items():
        if key not in contract:
            problems.append(f"MISSING_FIELD: contract.json:{key}")
        elif not isinstance(contract[key], expect):
            problems.append(f"TYPE_MISMATCH: contract.json:{key} 应为 {expect.__name__}")

    # 三版本号必须与仓库现状一致
    sys.path.insert(0, str(ROOT / "scripts"))
    import schema_gate  # noqa: E402

    actual_pkg = None
    for line in (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines():
        if line.startswith("version"):
            actual_pkg = line.split("=", 1)[1].strip().strip('"')
            break
    actual_schema = json.loads(
        (ROOT / "schemas" / "SCHEMA_VERSIONS.json").read_text(encoding="utf-8")
    )["genome_evolution_schema"]
    actual_release = json.loads((ROOT / "results" / "release.json").read_text(encoding="utf-8"))[
        "release_id"
    ]
    for key, actual in (
        ("pkg_version", actual_pkg),
        ("schema_version", actual_schema),
        ("release_id", actual_release),
    ):
        if contract.get(key) != actual:
            problems.append(
                f"VERSION_MISMATCH: {key} 声明 {contract.get(key)!r} != 实际 {actual!r}"
            )

    # schema 指纹实算比对
    actual_fingerprint = schema_gate.schema_digest(schema_gate.schema_paths(ROOT))
    if contract.get("schema_fingerprint") != actual_fingerprint:
        problems.append("FINGERPRINT_DRIFT: schema_fingerprint 与实算不一致")

    # 结构指纹 vs 登记表（结构变了必须升 contract_version）
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    version = contract.get("contract_version")
    registered = registry.get("versions", {}).get(version)
    if registered is None:
        problems.append(f"CONTRACT_VERSION_STALE: 未登记的 contract_version {version!r}")
    elif registered != contract.get("contract_structure_fingerprint"):
        actual_structure = contract.get("contract_structure_fingerprint")
        problems.append(
            f"CONTRACT_VERSION_STALE: {version} 结构指纹 {actual_structure} "
            f"与登记 {registered} 不符"
        )


def check_locus(payload: bytes, contract: dict, problems: list[str]) -> int:
    fields = contract.get("locus_fields") or []
    types = contract.get("locus_types") or {}
    forbidden = {k.casefold() for k in contract.get("forbidden_keys") or []}
    forbidden |= {k.casefold() for k in ARCH_FORBIDDEN}
    count = 0
    for line in payload.decode("utf-8").splitlines():
        if not line.strip():
            continue
        count += 1
        row = json.loads(line)
        for key in fields:
            if key not in row:
                problems.append(f"MISSING_FIELD: locus_context:{key}")
        for key in row:
            if key not in fields:
                problems.append(f"EXTRA_FIELD: locus_context:{key}")
            if key.casefold() in forbidden:
                problems.append(f"FORBIDDEN_FIELD: locus_context:{key}")
        for key, spec in types.items():
            if key in row and not type_ok(row[key], spec):
                problems.append(f"TYPE_MISMATCH: locus_context:{key} 应为 {spec}")
    return count


def check_evidence(payload: bytes, contract: dict, problems: list[str]) -> int:
    text = payload.decode("utf-8")
    if not text.strip():
        problems.append("MISSING_FIELD: evidence_projection.csv 缺表头")
        return 0
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    expected = contract.get("evidence_columns") or []
    if header != expected:
        problems.append(f"MISSING_FIELD: evidence_projection.csv 列名不符：{header} != {expected}")
    return sum(1 for row in reader if row)


def check_priors(payload: bytes, contract: dict, problems: list[str]) -> int:
    data = json.loads(payload.decode("utf-8"))
    fields = contract.get("prior_fields") or []
    caps = {p["name"]: p["grade_cap"] for p in contract.get("field_policy") or []}
    levels = ["source_reported", "computed", "independently_reproduced", "externally_validated"]
    priors = data.get("priors") or []
    for prior in priors:
        prior_id = prior.get("prior_id", "<no-id>")
        for key in fields:
            if key not in prior:
                problems.append(f"MISSING_FIELD: prior:{prior_id}:{key}")
        if not (prior.get("not_valid_for") or []):
            problems.append(f"PRIOR_INCOMPLETE: prior:{prior_id}:not_valid_for 为空")
        strength = prior.get("strength") or {}
        if not strength.get("method"):
            problems.append(f"PRIOR_INCOMPLETE: prior:{prior_id}:strength.method 缺失")
        grade = prior.get("grade")
        if grade == "externally_validated":
            problems.append(f"GRADE_OVER_CAP: prior:{prior_id}:externally_validated 默认禁止")
        cap = caps.get("prior_bundle", "computed")
        if grade in levels and levels.index(grade) > levels.index(cap):
            problems.append(f"GRADE_OVER_CAP: prior:{prior_id}:{grade} > {cap}")
    return len(priors)


def check_manifest(files: dict[str, bytes], counts: dict[str, int], problems: list[str]) -> None:
    manifest = json.loads(files["manifest.json"].decode("utf-8"))
    listed = {entry["path"]: entry for entry in manifest.get("files") or []}
    expected = [
        "contract.json",
        "locus_context.jsonl",
        "evidence_projection.csv",
        "prior_bundle.json",
        "manifest.json",
    ]
    for name in expected:
        if name not in listed:
            problems.append(f"MANIFEST_MISMATCH: manifest 缺 {name}")
    for name, entry in listed.items():
        if name not in files:
            problems.append(f"MANIFEST_MISMATCH: manifest 列了不存在的 {name}")
            continue
        if entry.get("sha256") is None:
            if name not in ("contract.json", "manifest.json"):
                problems.append(f"MANIFEST_MISMATCH: {name} 缺 sha256")
            continue
        actual = sha256_bytes(files[name])
        if entry["sha256"] != actual:
            problems.append(f"MANIFEST_MISMATCH: {name} sha256 不符")
        if name in counts and entry.get("records") != counts[name]:
            problems.append(
                f"MANIFEST_MISMATCH: {name} 记录数 {entry.get('records')} != {counts[name]}"
            )


def consumer_pin_warnings(contract: dict) -> list[str]:
    """根据 contract.json + consumer_pins.json 比对 consumer 仓库 HEAD，产出 warnings。

    架构 §3.6 第 6 条只警告不阻断，所以调用方不把 warnings 计入 fail 判定。
    """
    warnings: list[str] = []
    consumer_id = contract.get("min_consumer_id")
    min_commit = contract.get("min_consumer_commit")
    if not consumer_id or not min_commit:
        warnings.append(
            "CONSUMER_PIN_MISSING: contract.json 缺 min_consumer_id/min_consumer_commit"
        )
        return warnings
    pins_path = ROOT / "scripts" / "consumer_pins.json"
    if not pins_path.is_file():
        warnings.append(f"CONSUMER_PIN_MISSING: consumer_pins.json 不存在，无法比对 {consumer_id}")
        return warnings
    pins = json.loads(pins_path.read_text(encoding="utf-8"))
    pin = pins.get("consumers", {}).get(consumer_id, {})
    repo = pin.get("repo", "")
    branch = pin.get("branch", "main")
    if not repo:
        warnings.append(f"CONSUMER_PIN_MISSING: consumer_pins.json 缺 {consumer_id!r} 的 repo 字段")
        return warnings
    actual = resolve_consumer_head(repo, branch)
    if actual is None:
        warnings.append(
            f"CONSUMER_PIN_UNKNOWN: {consumer_id} HEAD 不可解析（缺 token / 网络 / 404）；"
            f"期望 >= {min_commit}"
        )
    elif actual != min_commit:
        warnings.append(
            f"CONSUMER_PIN_STALE: {consumer_id} HEAD {actual} != min_consumer_commit {min_commit}"
        )
    return warnings


def run_gate(root: pathlib.Path = ROOT) -> dict:
    contract_dir = root / "exports" / "ctdna_contract_v1"
    problems: list[str] = []
    warnings: list[str] = []
    files: dict[str, bytes] = {}
    names = [
        "contract.json",
        "locus_context.jsonl",
        "evidence_projection.csv",
        "prior_bundle.json",
        "manifest.json",
    ]
    for name in names:
        path = contract_dir / name
        if not path.is_file():
            problems.append(f"MANIFEST_MISMATCH: 缺文件 {name}")
        else:
            files[name] = path.read_bytes()
    if problems:
        return {
            "gate_id": GATE_ID,
            "status": "fail",
            "counts": {"MANIFEST_MISMATCH": len(problems)},
            "warnings": warnings,
            "records": {},
            "problems": problems,
        }

    contract = json.loads(files["contract.json"].decode("utf-8"))
    check_contract(contract, problems)
    warnings = consumer_pin_warnings(contract)

    counts = {
        "locus_context.jsonl": check_locus(files["locus_context.jsonl"], contract, problems),
        "evidence_projection.csv": check_evidence(
            files["evidence_projection.csv"], contract, problems
        ),
        "prior_bundle.json": check_priors(files["prior_bundle.json"], contract, problems),
    }
    check_manifest(files, counts, problems)

    codes: dict[str, int] = {}
    for problem in problems:
        code = problem.split(":", 1)[0]
        codes[code] = codes.get(code, 0) + 1
    return {
        "gate_id": GATE_ID,
        "status": "pass" if not problems else "fail",
        "contract_version": contract.get("contract_version"),
        "counts": dict(sorted(codes.items())),
        "warnings": warnings,
        "records": {
            "contract.json": 1,
            "locus_context.jsonl": counts["locus_context.jsonl"],
            "evidence_projection.csv": counts["evidence_projection.csv"],
            "prior_bundle.json": counts["prior_bundle.json"],
            "manifest.json": 1,
        },
        "problems": problems,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G6 接口门")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = run_gate(pathlib.Path(args.root).resolve())
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    else:
        records = ", ".join(f"{k}={v}" for k, v in result["records"].items())
        warning_text = (
            f" warnings={len(result.get('warnings') or [])}" if result.get("warnings") else ""
        )
        head = f"{result['status'].upper()}: {GATE_ID} {records}"
        tail = f"{warning_text} codes={result['counts']}"
        print(f"{head}{tail}")
    if args.strict and result["status"] == "fail":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
