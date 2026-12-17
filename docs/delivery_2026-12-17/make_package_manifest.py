#!/usr/bin/env python3
"""Create a deterministic SHA-256 manifest for this delivery directory."""
from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parent
EXCLUDE = {"PACKAGE_FILE_MANIFEST.json", "PACKAGE_SHA256SUMS.txt"}
rows = []
for path in sorted(ROOT.rglob("*")):
    if not path.is_file() or path.name in EXCLUDE:
        continue
    if "__pycache__" in path.parts or ".pytest_cache" in path.parts or path.suffix == ".pyc":
        continue
    payload = path.read_bytes()
    rows.append({
        "path": path.relative_to(ROOT).as_posix(),
        "size_bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    })
manifest = {
    "package": ROOT.name,
    "manifest_version": "1.0",
    "hash_algorithm": "SHA-256",
    "file_count": len(rows),
    "total_bytes": sum(x["size_bytes"] for x in rows),
    "files": rows,
}
(ROOT / "PACKAGE_FILE_MANIFEST.json").write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
(ROOT / "PACKAGE_SHA256SUMS.txt").write_text(
    "".join(f"{x['sha256']}  {x['path']}\n" for x in rows), encoding="utf-8"
)
print(f"manifested {len(rows)} files; {manifest['total_bytes']} bytes")
