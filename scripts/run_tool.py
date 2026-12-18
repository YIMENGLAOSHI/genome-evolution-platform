#!/usr/bin/env python3
"""Auditable non-shell runner for a preinstalled upstream bioinformatics command."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from genome_evolution.workflows.provenance_runner import run_external_tool

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--run-dir", required=True)
p.add_argument("--cwd", default=None)
p.add_argument("--input", action="append", default=[])
p.add_argument("--timeout", type=int, default=3600)
p.add_argument("--software-id", default="unknown")
p.add_argument("--software-version", default="unknown")
p.add_argument("command", nargs=argparse.REMAINDER, help="command argv after --")
a = p.parse_args()
command = a.command[1:] if a.command and a.command[0] == "--" else a.command
manifest = run_external_tool(
    command,
    run_dir=a.run_dir,
    cwd=a.cwd,
    input_files=a.input,
    timeout_seconds=a.timeout,
    software_id=a.software_id,
    software_version=a.software_version,
)
print(json.dumps(manifest, ensure_ascii=False, indent=2))
if manifest["exit_code"] not in (0, None):
    raise SystemExit(manifest["exit_code"])
if manifest["timed_out"]:
    raise SystemExit(124)
