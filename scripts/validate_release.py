#!/usr/bin/env python3
"""契约校验入口。

默认（无参数）做仓级检查：G1（C1–C9）+ gene fixtures 规范化 + catalogs 非空。
`--release <dir>` 校验单个 release 目录；`--verify-only` 只做只读复算
（checksums.sha256 与 schema digest），任一漂移即失败。
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import data_policy_gate  # noqa: E402
import interface_gate  # noqa: E402  (同目录模块，需先插入 sys.path)
import ledger_gate  # noqa: E402
import recompute_gate  # noqa: E402
import schema_gate  # noqa: E402

CHECKSUM_LINE_RE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")


def repo_errors(root: Path) -> tuple[list[str], dict]:
    """仓级检查；返回 (错误列表, G1 结果)。"""
    errors: list[str] = []
    try:
        gate = schema_gate.run_gate(root, strict=True)
    except RuntimeError as exc:
        return [str(exc)], {}
    for check_id, check in gate["checks"].items():
        for err in check["errors"]:
            errors.append(f"{check_id} {err['code']}: {err['detail']}")
        for warn in check["warnings"]:
            errors.append(f"{check_id} {warn['code']}: {warn['detail']} (strict)")

    sys.path.insert(0, str(root / "src"))
    from genome_evolution.ingestion.normalize import normalize_gene_record

    fixture = root / "examples/genes.synthetic.jsonl"
    for line_no, line in enumerate(fixture.read_text(encoding="utf-8").splitlines(), 1):
        try:
            normalize_gene_record(json.loads(line))
        except Exception as exc:  # noqa: BLE001 - 汇总所有 fixture 错误
            errors.append(f"gene fixture line {line_no}: {exc}")

    catalogs = (
        "catalogs/data_sources.csv",
        "catalogs/software.csv",
        "config/representative_taxa.csv",
        "config/benchmark_panels.csv",
    )
    for rel in catalogs:
        try:
            with (root / rel).open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            if not rows:
                errors.append(f"empty catalog: {rel}")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rel}: {exc}")
    return errors, gate


def _load_checksums(release_dir: Path) -> dict[str, str]:
    path = release_dir / "checksums.sha256"
    if not path.exists():
        raise FileNotFoundError(f"{path} 不存在")
    entries: dict[str, str] = {}
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        match = CHECKSUM_LINE_RE.match(line)
        if not match:
            raise ValueError(f"checksums.sha256 第 {line_no} 行格式非法：{line!r}")
        entries[match.group(2)] = match.group(1)
    return entries


def g4_errors(root: Path, release: dict) -> list[str]:
    """G4/G6 联动：复算账本门指纹，与 release.json.gates 的声明逐字比对。"""
    ledger_dir = root / "data" / "registry"
    if not ledger_dir.is_dir():
        return ["G4 复算失败：data/registry 不存在"]
    result = ledger_gate.run_gate(ledger_dir, root=root, check_nv=False)
    current = ledger_gate.fingerprint(result)
    declared = {
        gate.get("gate_id"): gate.get("output_sha256") for gate in release.get("gates") or []
    }.get("G4_ledger")
    if declared is None:
        return ["gates 缺少 G4_ledger 条目"]
    if declared != current:
        return [f"G4 指纹漂移：声明 {declared[:12]}… 复算 {current[:12]}…"]
    return []


def g7_errors(root: Path, release: dict) -> list[str]:
    """G7/G6 联动：复算许可门指纹，并强制 release 声明 release_scope。"""
    if release.get("release_scope") not in ("in_repo_only", "public"):
        return [f"release_scope 缺失或非法：{release.get('release_scope')!r}"]
    result = data_policy_gate.run_gate(root)
    current = data_policy_gate.fingerprint(result)
    declared = {
        gate.get("gate_id"): gate.get("output_sha256") for gate in release.get("gates") or []
    }.get("G7_data_policy")
    if declared is None:
        return ["gates 缺少 G7_data_policy 条目"]
    if declared != current:
        return [f"G7 指纹漂移：声明 {declared[:12]}… 复算 {current[:12]}…"]
    return []


def g5_errors(root: Path, release: dict) -> list[str]:
    """G5/G6 联动：复算门状态必须与 release.json.gates 的声明一致。"""
    result = recompute_gate.run_gate(root)
    current = recompute_gate.fingerprint(result)
    declared = {
        gate.get("gate_id"): gate.get("output_sha256") for gate in release.get("gates") or []
    }.get("G5_recompute")
    if declared is None:
        return ["gates 缺少 G5_recompute 条目"]
    if declared != current:
        return [f"G5 指纹漂移：声明 {declared[:12]}… 复算 {current[:12]}…"]
    return []


def g6_errors(root: Path, release: dict) -> list[str]:
    """G6/G6 联动：接口门指纹必须与 release.json.gates 的声明一致。"""
    result = interface_gate.run_gate(root)
    current = interface_gate.fingerprint(result)
    declared = {
        gate.get("gate_id"): gate.get("output_sha256") for gate in release.get("gates") or []
    }.get("G6_interface")
    if declared is None:
        return ["gates 缺少 G6_interface 条目"]
    if declared != current:
        return [f"G6 指纹漂移：声明 {declared[:12]}… 复算 {current[:12]}…"]
    return []


def provenance_link_errors(root: Path, release_dir: Path) -> tuple[list[str], int, int]:
    """产物级 provenance 关联校验（只看关联，不做许可判定）。

    返回 (错误列表, 已关联数, 总数)。缺失记 MISSING_PROVENANCE_REF，
    指向不存在的记录记 DANGLING_PROVENANCE。
    """
    manifest_path = release_dir / "run_manifest.json"
    if not manifest_path.is_file():
        return [f"缺少 {manifest_path.name}"], 0, 0
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list):
        return ["run_manifest.json 缺少 artifacts[]"], 0, 0
    known = set()
    provenance_path = root / "data" / "registry" / "provenance.jsonl"
    if provenance_path.is_file():
        for line in provenance_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                known.add(json.loads(line)["record_id"])
    errors: list[str] = []
    listed = {a["path"] for a in artifacts}
    on_disk = {f["path"] for f in manifest.get("files") or []}
    if listed != on_disk:
        extra = sorted(listed - on_disk)
        absent = sorted(on_disk - listed)
        errors.append(f"artifacts[] 与 files[] 不一致：多 {extra} 缺 {absent}")
    linked = 0
    for artifact in artifacts:
        ref = artifact.get("provenance_ref")
        if not ref:
            errors.append(f"MISSING_PROVENANCE_REF: {artifact['path']}")
        elif ref not in known:
            errors.append(f"DANGLING_PROVENANCE: {artifact['path']} -> {ref}")
        else:
            linked += 1
    return errors, linked, len(artifacts)


def verify_release(root: Path, release_dir: Path, verify_only: bool = False) -> list[str]:
    """单个 release 的校验；`verify_only=True` 时只做只读复算。"""
    errors: list[str] = []
    release_dir = release_dir.resolve()
    if not release_dir.is_dir():
        return [f"release 目录不存在：{release_dir}"]
    release_path = release_dir / "release.json"
    if not release_path.exists():
        return [f"缺 release.json：{release_dir}"]

    try:
        release = json.loads(release_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"release.json 解析失败：{exc}"]

    if not verify_only:
        try:
            from jsonschema import Draft202012Validator
        except ImportError as exc:
            raise RuntimeError("jsonschema 未安装：pip install -e '.[test,validation]'") from exc
        schema = json.loads((root / "schemas/release.schema.json").read_text(encoding="utf-8"))
        for err in sorted(
            Draft202012Validator(schema).iter_errors(release), key=lambda e: list(e.path)
        ):
            errors.append(f"release.json 不符合 release.schema.json：{err.message}")

    # 0) gates 必须包含 G1–G4 且全部 passed（G4 由 ledger_gate 产出）
    declared_gates = {
        gate.get("gate_id"): gate.get("passed") for gate in release.get("gates") or []
    }
    for gate_id in ("G1_schema", "G2_tests", "G3_static", "G4_ledger"):
        if declared_gates.get(gate_id) is not True:
            errors.append(f"gates 缺少 {gate_id} 或未通过")

    errors.extend(g4_errors(root, release))
    errors.extend(g7_errors(root, release))
    errors.extend(g5_errors(root, release))
    errors.extend(g6_errors(root, release))

    # 0a) 产物级 provenance 关联（本组只做关联校验，许可判定留给 G7）
    link_errors, linked, total = provenance_link_errors(root, release_dir)
    errors.extend(link_errors)

    # 0b) not_verified 的 id 必须在 NV 登记册中（G4 双向校验的 release 侧）
    nv_path = root / "data" / "registry" / "not_verified.jsonl"
    registered = set()
    if nv_path.exists():
        for line in nv_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                if record.get("id"):
                    registered.add(record["id"])
    for item in release.get("not_verified") or []:
        nv_id = item.get("id") if isinstance(item, dict) else item
        if nv_id and nv_id not in registered:
            errors.append(f"not_verified 引用了未登记的 NV：{nv_id}")

    # 1) checksums.sha256 全量比对
    try:
        declared = _load_checksums(release_dir)
    except (FileNotFoundError, ValueError) as exc:
        errors.append(str(exc))
        declared = {}
    for rel, expected in sorted(declared.items()):
        target = release_dir / rel
        if not target.is_file():
            errors.append(f"checksums 列出但文件缺失：{rel}")
        elif schema_gate.file_sha256(target) != expected:
            errors.append(f"checksums 漂移：{rel}")
    listed = set(declared)
    for path in sorted(release_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(release_dir).as_posix()
        if rel != "checksums.sha256" and rel not in listed:
            errors.append(f"文件未被 checksums 覆盖：{rel}")

    # 2) 目录摘要：与 results/INDEX.json 登记值比对（INDEX 是目录摘要的唯一来源）
    computed = schema_gate.dir_digest(release_dir, exclude={"checksums.sha256", "release.json"})
    index_path = root / "results/INDEX.json"
    if index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))
        matched = [
            entry
            for entry in index.get("releases", [])
            if entry.get("phase") == release.get("phase")
            and entry.get("release_id") == release.get("release_id")
        ]
        if not matched:
            errors.append(f"INDEX.json 未登记 release：{release.get('phase')}")
        elif matched[0].get("digest") != computed:
            errors.append(f"release 目录摘要漂移：{computed} != {matched[0].get('digest')}")
    else:
        errors.append("缺 results/INDEX.json")

    # 3) schema.digest 与仓内 schema 复算一致
    declared_schema_digest = (release.get("schema") or {}).get("digest")
    if declared_schema_digest:
        actual = schema_gate.schema_digest(schema_gate.schema_paths(root))
        if declared_schema_digest != actual:
            errors.append(f"schema.digest 漂移：{declared_schema_digest} != {actual}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="仓级契约校验 / 单个 release 只读复算")
    parser.add_argument("--root", default=str(ROOT), help="仓库根目录（默认本仓）")
    parser.add_argument("--release", help="release 目录（如 results/phase3_ctdna_panel）")
    parser.add_argument(
        "--verify-only", action="store_true", help="只做只读复算（checksums + digest）"
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    if args.release:
        try:
            errors = verify_release(root, root / args.release, verify_only=args.verify_only)
        except RuntimeError as exc:
            print(f"FAIL: {exc}")
            return 2
        if errors:
            print("FAIL\n" + "\n".join(errors))
            return 1
        _, linked, total = provenance_link_errors(root, root / args.release)
        print(
            f"PASS: release {args.release} checksums / digest / G4+G5+G6+G7 指纹一致；"
            f"provenance 关联 {linked}/{total}"
        )
        return 0

    errors, gate = repo_errors(root)
    if errors:
        print("FAIL\n" + "\n".join(errors))
        return 1
    counts = gate["schema_artifacts"]
    print(
        f"PASS: {counts['schemas_on_disk']} schema files "
        f"({counts['schemas_on_disk']} meta-validated + {counts['index_files']} version index); "
        f"C1–C9 pass; gene fixtures normalize; catalogs non-empty; "
        f"schema_digest={gate['schema_digest']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
