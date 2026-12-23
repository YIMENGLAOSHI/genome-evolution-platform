#!/usr/bin/env python3
"""Bounded, resumable NCBI Datasets CLI metadata harvest for representative TaxIDs.

No sequence files are downloaded. Existing outputs are not overwritten. Use --all only
for a deliberately selected taxon after capacity, license and rate-limit review.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--limit", type=int, default=100, help="maximum assembly records per taxon; default 100"
    )
    ap.add_argument(
        "--all",
        action="store_true",
        help="request all records for each selected taxon (potentially very large)",
    )
    ap.add_argument("--taxa-file", default=str(ROOT / "config" / "representative_taxa.csv"))
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "raw" / "ncbi_datasets_cli"))
    ap.add_argument(
        "--include-viruses",
        action="store_true",
        help="include Virus Taxa; CLI syntax may differ by Datasets release",
    )
    a = ap.parse_args()
    exe = shutil.which("datasets")
    if not exe:
        print(
            "ERROR: NCBI Datasets CLI not found. See https://www.ncbi.nlm.nih.gov/datasets/docs/v2/download-and-install/",
            file=sys.stderr,
        )
        return 2
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with Path(a.taxa_file).open(encoding="utf-8-sig", newline="") as fh:
        taxa = list(csv.DictReader(fh))
    manifest = []
    for row in taxa:
        ns = row.get("taxon_namespace_id", "")
        if not ns.startswith("NCBI:"):
            continue
        taxid = ns.split(":", 1)[1]
        domain = row.get("domain", "")
        if domain == "Virus" and not a.include_viruses:
            manifest.append({"taxid": taxid, "status": "skipped_virus_default"})
            continue
        slug = "".join(c if c.isalnum() else "_" for c in row.get("scientific_name", taxid)).strip(
            "_"
        )
        dest = out / f"{taxid}_{slug}.jsonl"
        if dest.exists():
            manifest.append(
                {
                    "taxid": taxid,
                    "status": "already_exists",
                    "path": str(dest),
                    "sha256": sha256(dest),
                }
            )
            continue
        limit = "all" if a.all else str(a.limit)
        cmd = [exe, "summary", "genome", "taxon", taxid, "--limit", limit, "--as-json-lines"]
        if __import__("os").environ.get("NCBI_API_KEY"):
            cmd += ["--api-key", __import__("os").environ["NCBI_API_KEY"]]
        tmp = dest.with_suffix(".jsonl.part")
        with tmp.open("wb") as outfh:
            cp = subprocess.run(cmd, stdout=outfh, stderr=subprocess.PIPE, check=False)
        if cp.returncode:
            tmp.unlink(missing_ok=True)
            manifest.append(
                {
                    "taxid": taxid,
                    "status": "failed",
                    "returncode": cp.returncode,
                    "stderr": cp.stderr.decode("utf-8", "replace")[-2000:],
                }
            )
            continue
        tmp.replace(dest)
        manifest.append(
            {
                "taxid": taxid,
                "scientific_name": row.get("scientific_name"),
                "status": "downloaded_metadata_only",
                "limit": limit,
                "path": str(dest),
                "size_bytes": dest.stat().st_size,
                "sha256": sha256(dest),
                "command": " ".join(cmd),
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    mpath = out / "harvest_manifest.json"
    mpath.write_text(
        json.dumps(
            {"generated_at": datetime.now(timezone.utc).isoformat(), "records": manifest},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote metadata manifest: {mpath}; taxa={len(manifest)}")
    return 0 if all(x.get("status") not in {"failed"} for x in manifest) else 1


if __name__ == "__main__":
    raise SystemExit(main())
