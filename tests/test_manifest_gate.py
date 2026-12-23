"""G8 清单门的自证测试：在临时目录里造一个含 .git/ 的假仓库，验证
① 生成器不把 VCS/缓存路径写进清单；② 文件被改动后 --check 必须失败。

不依赖真实仓内容，因此在任何机器上结论一致。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "make_file_manifest.py"


def run(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )


def test_repo_manifest_is_consistent():
    """已提交清单必须与磁盘一致（否则 G8 门形同虚设）。"""
    r = run(SCRIPT, "--check")
    assert r.returncode == 0, r.stdout + r.stderr


def test_manifest_order_is_posix_case_sensitive():
    """清单顺序必须是 posix 相对路径的严格字典序。

    CI run #67 的教训：旧实现 `sorted(ROOT.rglob("*"))` 排的是 Path 对象，而
    Windows 的 PurePath 比较走 normcase（大小写不敏感），Linux 大小写敏感。
    实测本仓 463 条里两种顺序有 **334 个位置不同**，于是 Windows 生成的清单在
    Linux 上逐条哈希全对（缺失 0、不匹配 0）却整体字节不同 → --check 报漂移。
    这条断言在 Windows 上也能抓住它，因为它检查的是"顺序等于严格字典序"这个
    跨机不变的性质，而不是"和本机生成的顺序一致"。
    """
    man = json.loads((ROOT / "FILE_MANIFEST.json").read_text(encoding="utf-8"))
    paths = [f["path"] for f in man["files"]]
    assert paths, "清单为空"
    assert all("\\" not in p for p in paths), "清单路径含反斜杠"
    assert paths == sorted(paths), (
        "清单未按 posix 严格字典序排列（Windows 大小写不敏感序会在此暴露）："
        + str([p for p, q in zip(paths, sorted(paths), strict=True) if p != q][:4])
    )
    # 顺带锁住"条目唯一"，重复条目会让顺序断言失去意义
    assert len(set(paths)) == len(paths), "清单存在重复路径"


def test_excludes_vcs_and_detects_drift(tmp_path):
    d = tmp_path / "proj"
    (d / "scripts").mkdir(parents=True)
    (d / ".git" / "objects").mkdir(parents=True)
    (d / ".ruff_cache").mkdir()
    (d / "src").mkdir()
    shutil.copy(SCRIPT, d / "scripts" / "make_file_manifest.py")
    (d / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    (d / ".git" / "objects" / "ab.txt").write_text("x", encoding="utf-8")
    (d / ".ruff_cache" / "0.17.6").write_text("cache", encoding="utf-8")
    (d / "__pycache__").mkdir()
    (d / "__pycache__" / "junk.pyc").write_text("j", encoding="utf-8")
    (d / "src" / "a.py").write_text("print(1)\n", encoding="utf-8")
    (d / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "9.9.9"\n', encoding="utf-8"
    )

    g = run(d / "scripts" / "make_file_manifest.py")
    assert g.returncode == 0, g.stdout + g.stderr

    man = json.loads((d / "FILE_MANIFEST.json").read_text(encoding="utf-8"))
    paths = [f["path"] for f in man["files"]]

    # ① VCS / 缓存一个都不许进
    bad = [
        x
        for x in paths
        if x.split("/")[0] in {".git", ".ruff_cache", "__pycache__", ".pytest_cache"}
    ]
    assert not bad, f"清单仍混入 VCS/缓存路径: {bad}"
    assert "src/a.py" in paths

    # ② 版本从 pyproject 读，而不是硬编码
    assert man["version"] == "9.9.9", man["version"]

    # ③ 清单自身不进清单（否则永远自相矛盾）
    assert "FILE_MANIFEST.json" not in paths and "SHA256SUMS.txt" not in paths

    # ④ 改动文件后，--check 必须报漂移
    (d / "src" / "a.py").write_text("print(2)\n", encoding="utf-8")
    c = run(d / "scripts" / "make_file_manifest.py", "--check")
    assert c.returncode != 0, "文件已改动但 --check 仍然通过 → 门禁无效"
    assert "不匹配" in (c.stdout + c.stderr) or "不一致" in (c.stdout + c.stderr)


# --- 换行符确定性（2026-12-23 加入）-----------------------------------------
# 实测教训：scripts/ 曾有 55 处文本写入未指定 newline，Windows 上 Path.write_text
# 默认把 \n 展开成 \r\n，于是同一份脚本在 Linux 与 Windows 产出的字节不同，
# 而本仓对外声明「字节级可复现」。修完后单次生成即自洽；下面三测锁死这个性质。


def _text_write_calls_without_newline(src: str) -> list[int]:
    """AST 扫描：返回缺少 newline= 实参的文本写入调用行号。"""
    import ast
    import re

    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    offsets = [0]
    for ln in lines:
        offsets.append(offsets[-1] + len(ln))

    def call_end(open_paren: int) -> int:
        depth, i, quote = 0, open_paren, None
        while i < len(src):
            ch = src[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch in "\"'":
                if src.startswith(('"""', "'''"), i):
                    q = src[i : i + 3]
                    j = src.find(q, i + 3)
                    i = len(src) if j == -1 else j + 3
                    continue
                quote = ch
                i += 1
                continue
            if ch == "#":
                j = src.find("\n", i)
                i = len(src) if j == -1 else j
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return i
            i += 1
        return -1

    missing: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or node.func.end_lineno is None:
            continue
        name = getattr(node.func, "attr", None)
        if name is None and isinstance(node.func, ast.Name):
            name = node.func.id
        if name not in ("write_text", "open"):
            continue
        func_end = offsets[node.func.end_lineno - 1] + node.func.end_col_offset
        paren = src.find("(", func_end)
        if paren == -1:
            continue
        end = call_end(paren)
        if end == -1:
            continue
        if name == "open":  # 只管文本写模式；读与二进制不算产物写入
            if not node.args:
                continue
            a0 = node.args[0]
            if not (isinstance(a0, ast.Constant) and isinstance(a0.value, str)):
                continue
            mode = a0.value
            if "b" in mode or ("w" not in mode and "a" not in mode):
                continue
        if not re.search(r"\bnewline\s*=", src[paren : end + 1]):
            missing.append(node.func.lineno)
    return missing


def test_scripts_declare_explicit_newline():
    """脚本的每个文本写入都必须显式 newline，否则产物字节随平台变。"""
    offenders = []
    for p in sorted((ROOT / "scripts").glob("*.py")):
        for ln in _text_write_calls_without_newline(p.read_text(encoding="utf-8")):
            offenders.append(f"{p.name}:{ln}")
    assert not offenders, f"这些写入未指定 newline（产物字节会随平台变化）: {offenders}"


def test_release_metadata_is_lf_only():
    """本仓自产的清单/发布元数据必须纯 LF，且与 Git 存的内容一致。"""
    targets = [
        "FILE_MANIFEST.json",
        "SHA256SUMS.txt",
        "results/release.json",
        "results/INDEX.json",
        "results/LEGACY_MAP.json",
    ]
    targets += [
        str(p.relative_to(ROOT))
        for pat in (
            "phase*/R-*/release.json",
            "phase*/R-*/run_manifest.json",
            "phase*/R-*/checksums.sha256",
        )
        for p in ROOT.glob(f"results/{pat}")
    ]
    cr = [t for t in targets if b"\r" in (ROOT / t).read_bytes()]
    assert not cr, f"自产元数据含 CR（平台相关字节）: {cr}"
    assert len(targets) >= 20, f"待检元数据文件异常少: {len(targets)}"


def test_generators_are_idempotent():
    """连跑两遍生成器，产物必须逐字节相同；否则「可复现」不成立。"""
    import hashlib

    gen = [
        "results/release.json",
        "results/INDEX.json",
        "results/LEGACY_MAP.json",
        "FILE_MANIFEST.json",
        "SHA256SUMS.txt",
    ]
    gen += [
        str(p.relative_to(ROOT))
        for pat in (
            "phase*/R-*/release.json",
            "phase*/R-*/run_manifest.json",
            "phase*/R-*/checksums.sha256",
        )
        for p in ROOT.glob(f"results/{pat}")
    ]

    def once() -> dict[str, str]:
        for script in ("build_results_release.py", "make_file_manifest.py"):
            r = run(ROOT / "scripts" / script)
            assert r.returncode == 0, r.stdout + r.stderr
        return {g: hashlib.sha256((ROOT / g).read_bytes()).hexdigest() for g in gen}

    first, second = once(), once()
    drift = [g for g in first if first[g] != second[g]]
    assert not drift, f"生成器不幂等，同一输入两遍产出不同: {drift}"
    # 且必须与磁盘清单自洽
    assert run(ROOT / "scripts" / "make_file_manifest.py", "--check").returncode == 0
