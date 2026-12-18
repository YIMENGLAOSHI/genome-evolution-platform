import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
manifest = []
for p in sorted(ROOT.rglob("*")):
    if (
        not p.is_file()
        or p.name in {"FILE_MANIFEST.json", "SHA256SUMS.txt"}
        or ".pytest_cache" in p.parts
        or "__pycache__" in p.parts
    ):
        continue
    b = p.read_bytes()
    manifest.append(
        {
            "path": p.relative_to(ROOT).as_posix(),
            "size_bytes": len(b),
            "sha256": hashlib.sha256(b).hexdigest(),
        }
    )
(ROOT / "FILE_MANIFEST.json").write_text(
    json.dumps(
        {"project": "genome-evolution-platform", "version": "0.2.1", "files": manifest},
        ensure_ascii=False,
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
(ROOT / "SHA256SUMS.txt").write_text(
    "".join(f"{x['sha256']}  {x['path']}\n" for x in manifest), encoding="utf-8"
)
print(f"manifested {len(manifest)} files")
