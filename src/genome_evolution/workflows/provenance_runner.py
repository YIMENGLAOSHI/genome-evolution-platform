"""Run external bioinformatics tools without shell evaluation and capture provenance."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run_external_tool(
    command: list[str],
    *,
    run_dir: str | Path,
    cwd: str | Path | None = None,
    input_files: list[str | Path] | None = None,
    timeout_seconds: int = 3600,
    software_id: str = "unknown",
    software_version: str = "unknown",
) -> dict:
    if not command or any(not isinstance(x, str) or not x for x in command):
        raise ValueError("command must be a non-empty list of non-empty strings")
    if timeout_seconds < 1:
        raise ValueError("timeout_seconds must be positive")
    out = Path(run_dir)
    out.mkdir(parents=True, exist_ok=False)
    inputs = []
    for item in input_files or []:
        p = Path(item).resolve()
        if not p.is_file():
            raise FileNotFoundError(p)
        inputs.append({"path": str(p), "sha256": sha256_file(p), "size_bytes": p.stat().st_size})
    started = datetime.now(timezone.utc).isoformat()
    t0 = time.monotonic()
    status = "completed"
    timed_out = False
    try:
        result = subprocess.run(
            command,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        code = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except subprocess.TimeoutExpired as exc:
        status = "timeout"
        timed_out = True
        code = None
        stdout = (
            exc.stdout.decode(errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        stderr = (
            exc.stderr.decode(errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
    duration = time.monotonic() - t0
    (out / "stdout.txt").write_text(stdout, encoding="utf-8")
    (out / "stderr.txt").write_text(stderr, encoding="utf-8")
    manifest = {
        "run_id": "toolrun:" + uuid.uuid4().hex,
        "software_id": software_id,
        "software_version": software_version,
        "command_argv": command,
        "shell_used": False,
        "cwd": str(Path(cwd).resolve()) if cwd else os.getcwd(),
        "started_at": started,
        "duration_seconds": round(duration, 6),
        "status": status,
        "exit_code": code,
        "timed_out": timed_out,
        "timeout_seconds": timeout_seconds,
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "inputs": inputs,
        "stdout_sha256": sha256_file(out / "stdout.txt"),
        "stderr_sha256": sha256_file(out / "stderr.txt"),
        "stdout_path": "stdout.txt",
        "stderr_path": "stderr.txt",
    }
    (out / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest
