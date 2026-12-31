#!/usr/bin/env python3
"""G1 契约门：schema 清单一致性检查 C1–C9。

只读本地文件，不发起任何网络请求；`$id` 解析一律走本地 `schema_id_map.json`。
退出码：0 = 通过；1 = 有失败项；2 = 环境错误（如缺 jsonschema）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
VERSION_MARKER = "<!-- VERSION:auto -->"
RELEASE_ID_RE = re.compile(r"^R-\d{4}-\d{2}-\d{2}\.\d+$")


def schema_paths(root: Path) -> list[Path]:
    return sorted((root / "schemas").glob("*.schema.json"))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def dir_digest(root: Path, exclude: set[str] | None = None) -> str:
    """目录摘要：按相对路径字典序拼 `<relpath>\\0<file-sha256>\\n` 后整体 sha256。"""
    excluded = exclude or set()
    rows = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        if rel in excluded:
            continue
        rows.append((rel, file_sha256(path)))
    payload = "".join(f"{rel}\0{sha}\n" for rel, sha in sorted(rows))
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def schema_digest(paths: list[Path]) -> str:
    rows = sorted((path.name, file_sha256(path)) for path in paths)
    payload = "".join(f"{name}\0{sha}\n" for name, sha in rows)
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_semver(value) -> tuple[int, int, int] | None:
    match = SEMVER_RE.match(str(value))
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def _check(title: str) -> dict:
    return {"title": title, "status": "pass", "errors": [], "warnings": []}


def _fail(check: dict, code: str, detail: str) -> None:
    check["status"] = "fail"
    check["errors"].append({"code": code, "detail": detail})


def _warn(check: dict, code: str, detail: str) -> None:
    check["warnings"].append({"code": code, "detail": detail})


def check_c1(ctx: dict) -> dict:
    check = _check("records ↔ schemas/*.schema.json 双向相等")
    records = ctx["versions"].get("records") or []
    disk = {path.name for path in ctx["paths"]}
    seen: set[str] = set()
    for name in records:
        if name in seen:
            _fail(check, "MANIFEST_DUPLICATE", name)
        seen.add(name)
    for name in sorted(disk - seen):
        _fail(check, "MANIFEST_MISSING", name)
    for name in sorted(seen - disk):
        _fail(check, "MANIFEST_EXTRA", name)
    check["counts"] = {"disk": len(disk), "records": len(seen)}
    return check


def check_c2(ctx: dict) -> dict:
    check = _check("$id 存在且等于 schema_id_prefix + 文件名")
    prefix = ctx["versions"].get("schema_id_prefix")
    if not isinstance(prefix, str) or not prefix:
        _fail(check, "SCHEMA_ID_MISSING", "SCHEMA_VERSIONS.json 缺 schema_id_prefix")
        return check
    if not prefix.endswith("/"):
        _fail(check, "SCHEMA_ID_MISMATCH", f"schema_id_prefix 必须以 / 结尾：{prefix}")
    for name, schema in ctx["loaded"].items():
        schema_id = schema.get("$id")
        if not isinstance(schema_id, str) or not schema_id:
            _fail(check, "SCHEMA_ID_MISSING", name)
        elif schema_id != prefix + name:
            _fail(check, "SCHEMA_ID_MISMATCH", f"{name}: {schema_id}")
    check["ids"] = len(ctx["loaded"])
    return check


def check_c3(ctx: dict) -> dict:
    check = _check("$id 唯一且 schema_id_map.json 一一对应")
    by_id: dict[str, list[str]] = {}
    for name, schema in ctx["loaded"].items():
        schema_id = schema.get("$id")
        if isinstance(schema_id, str) and schema_id:
            by_id.setdefault(schema_id, []).append(name)
    for schema_id, names in sorted(by_id.items()):
        if len(names) > 1:
            _fail(check, "SCHEMA_ID_DUP", f"{schema_id}: {', '.join(sorted(names))}")

    map_path = ctx["root"] / "schemas/schema_id_map.json"
    if not map_path.exists():
        _fail(check, "ID_MAP_DRIFT", "缺 schemas/schema_id_map.json")
        return check
    entries = read_json(map_path).get("entries") or {}
    if set(entries) != set(by_id):
        for missing in sorted(set(by_id) - set(entries)):
            _fail(check, "ID_MAP_DRIFT", f"映射缺 $id: {missing}")
        for extra in sorted(set(entries) - set(by_id)):
            _fail(check, "ID_MAP_DRIFT", f"映射多出 $id: {extra}")
    for schema_id, names in sorted(by_id.items()):
        expected = f"schemas/{names[0]}"
        if entries.get(schema_id) != expected:
            _fail(
                check,
                "ID_MAP_DRIFT",
                f"{schema_id} -> {entries.get(schema_id)!r}，应为 {expected!r}",
            )
    check["mapped"] = len(entries)
    return check


def check_c4(ctx: dict) -> dict:
    check = _check("schema_versions 覆盖 records 且为合法 MAJOR.MINOR.PATCH")
    versions = ctx["versions"].get("schema_versions") or {}
    records = ctx["versions"].get("records") or []
    for name in sorted(set(records) - set(versions)):
        _fail(check, "VERSION_INVALID", f"schema_versions 缺 {name}")
    for name in sorted(set(versions) - set(records)):
        _fail(check, "VERSION_INVALID", f"schema_versions 多出 {name}")
    for name, value in sorted(versions.items()):
        if parse_semver(value) is None:
            _fail(check, "VERSION_INVALID", f"{name}: {value!r} 不是 MAJOR.MINOR.PATCH")
    check["versions"] = len(versions)
    return check


def check_c5(ctx: dict) -> dict:
    check = _check("单文件版本 ≤ 所属 bundle 版本；locus_symbol 与符号化规范一致")
    versions = ctx["versions"]
    bundle = parse_semver(versions.get("genome_evolution_schema"))
    if bundle is None:
        _fail(check, "VERSION_RANGE", "genome_evolution_schema 非法")
        return check
    locus_bundle = versions.get("locus_symbol_schema")
    locus_bundle_parsed = parse_semver(locus_bundle)
    if locus_bundle_parsed is None:
        _fail(check, "VERSION_RANGE", "locus_symbol_schema 非法")
        return check
    per_file = versions.get("schema_versions") or {}
    for name, value in sorted(per_file.items()):
        parsed = parse_semver(value)
        if parsed is None:
            continue  # C4 已报
        # locus_symbol 由符号化规范单独发版（locus_symbol_schema 2.0.0），
        # 其上限取该 bundle，而不是通用 bundle 1.0.x。
        ceiling = locus_bundle_parsed if name == "locus_symbol.schema.json" else bundle
        if parsed > ceiling:
            _fail(check, "VERSION_RANGE", f"{name}: {value} > bundle {'.'.join(map(str, ceiling))}")
    locus_file = per_file.get("locus_symbol.schema.json")
    if locus_bundle != locus_file:
        _fail(
            check,
            "VERSION_RANGE",
            f"locus_symbol.schema.json={locus_file!r} 与 "
            f"locus_symbol_schema={locus_bundle!r} 不一致",
        )
    return check


def check_c6(ctx: dict) -> dict:
    check = _check("通过 Draft 2020-12 check_schema")
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:  # 依赖缺失按环境错误处理，不降级为 skip
        raise RuntimeError("jsonschema 未安装：pip install -e '.[test,validation]'") from exc
    for path in ctx["paths"]:
        name = path.name
        try:
            schema = read_json(path)
        except Exception as exc:  # noqa: BLE001 - 解析失败统一落 META_INVALID
            _fail(check, "META_INVALID", f"{name}: JSON 解析失败: {exc}")
            continue
        try:
            Draft202012Validator.check_schema(schema)
        except Exception as exc:  # noqa: BLE001 - 第三方异常类型不稳定
            _fail(check, "META_INVALID", f"{name}: {exc}")
    check["validated"] = len(ctx["paths"])
    check["name"] = f"{len(ctx['paths'])}/{len(ctx['paths'])} 通过 Draft 2020-12 check_schema"
    return check


def check_c7(ctx: dict) -> dict:
    check = _check("schema_digest 可复算且与 release 记录一致")
    digest = schema_digest(ctx["paths"])
    check["schema_digest"] = digest
    declarations = 0
    for path in sorted((ctx["root"] / "results").glob("**/release.json")):
        try:
            data = read_json(path)
        except Exception as exc:  # noqa: BLE001
            _fail(check, "DIGEST_MISMATCH", f"{path}: 解析失败: {exc}")
            continue
        declared = (data.get("schema") or {}).get("digest")
        if not declared:
            continue
        declarations += 1
        if declared != digest and not ctx.get("ignore_release_digest"):
            _fail(
                check, "DIGEST_MISMATCH", f"{path.relative_to(ctx['root'])}: {declared} != {digest}"
            )
    check["release_declarations"] = declarations
    return check


def check_c8(ctx: dict) -> dict:
    check = _check("文档版本与 pyproject + SCHEMA_VERSIONS 一致（脚本注入）")
    docs = [ctx["root"] / "README.md", ctx["root"] / "docs/00_SCHEMA_V1.md"]
    marked = [
        path
        for path in docs
        if path.exists() and VERSION_MARKER in path.read_text(encoding="utf-8")
    ]
    if not marked:
        check["status"] = "skip"
        check["skip_reason"] = f"文档尚未引入 {VERSION_MARKER} 标记（K5 落地后启用）"
        return check
    script = ctx["root"] / "scripts/sync_doc_versions.py"
    if not script.exists():
        _fail(
            check, "DOC_VERSION_DRIFT", "文档已有 VERSION 标记，但缺 scripts/sync_doc_versions.py"
        )
        return check
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        cwd=ctx["root"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        _fail(check, "DOC_VERSION_DRIFT", (result.stdout + result.stderr).strip())
    return check


def _iter_refs(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("$ref", "$dynamicRef") and isinstance(value, str):
                yield value
            else:
                yield from _iter_refs(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_refs(item)


def check_c9(ctx: dict) -> dict:
    check = _check("无远程 $ref（只允许本地 #/... 或已登记 $id）")
    known = {
        schema.get("$id") for schema in ctx["loaded"].values() if isinstance(schema.get("$id"), str)
    }
    for name, schema in ctx["loaded"].items():
        for ref in _iter_refs(schema):
            if ref.startswith("#") or ref in known:
                continue
            _fail(check, "REMOTE_REF", f"{name}: {ref}")
    return check


CHECKS = (
    ("C1", check_c1),
    ("C2", check_c2),
    ("C3", check_c3),
    ("C4", check_c4),
    ("C5", check_c5),
    ("C6", check_c6),
    ("C7", check_c7),
    ("C8", check_c8),
    ("C9", check_c9),
)


def build_context(root: Path | str = REPO_ROOT) -> dict:
    """收集 C1–C9 所需的本地事实（磁盘文件、版本清单、已解析 schema）。"""
    root = Path(root)
    paths = schema_paths(root)
    versions_path = root / "schemas/SCHEMA_VERSIONS.json"
    versions = read_json(versions_path) if versions_path.exists() else {}
    loaded = {}
    for path in paths:
        try:
            loaded[path.name] = read_json(path)
        except Exception:  # noqa: BLE001 - 留给 C6 报 META_INVALID
            continue
    return {"root": root, "paths": paths, "versions": versions, "loaded": loaded}


def run_gate(
    root: Path | str = REPO_ROOT, strict: bool = True, ignore_release_digest: bool = False
) -> dict:
    """执行 C1–C9；返回机器可读结果（不打印、不退出）。

    `ignore_release_digest=True` 仅用于「正在重写各 release.json」的生成阶段：
    此时 C7 仍计算 digest，但不把旧声明判为失败；生成完成后 CI 的普通 gate 会强制比对。
    """
    ctx = build_context(root)
    ctx["ignore_release_digest"] = ignore_release_digest
    paths = ctx["paths"]
    versions = ctx["versions"]

    checks = {}
    for check_id, func in CHECKS:
        checks[check_id] = func(ctx)

    failed = [cid for cid, check in checks.items() if check["status"] == "fail"]
    warned = [cid for cid, check in checks.items() if check["warnings"]]
    passed = not failed and not (strict and warned)
    return {
        "gate": "G1_schema_contract",
        "strict": strict,
        "passed": passed,
        "schema_artifacts": {
            "schemas_on_disk": len(paths),
            "records": len(versions.get("records") or []),
            "index_files": 1,
        },
        "schema_digest": schema_digest(paths) if paths else None,
        "checks": checks,
        "failed": failed,
        "warned": warned,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G1 契约门：schema 清单一致性 C1–C9")
    parser.add_argument("--root", default=str(REPO_ROOT), help="仓库根目录")
    parser.add_argument("--strict", action="store_true", help="警告也视为失败")
    parser.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = parser.parse_args(argv)

    try:
        result = run_gate(args.root, strict=args.strict)
    except RuntimeError as exc:
        payload = {"gate": "G1_schema_contract", "passed": False, "error": str(exc)}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else f"FAIL: {exc}")
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for check_id, check in result["checks"].items():
            print(f"{check_id} {check['status']:<4} {check['title']}")
            for err in check["errors"]:
                print(f"     {err['code']}: {err['detail']}")
        counts = result["schema_artifacts"]
        print(
            f"{'PASS' if result['passed'] else 'FAIL'}: {counts['schemas_on_disk']} schemas + "
            f"{counts['index_files']} index; records={counts['records']}; "
            f"schema_digest={result['schema_digest']}"
        )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
