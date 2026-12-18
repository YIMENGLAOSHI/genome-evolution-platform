from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .ingestion.normalize import normalize_gene_record
from .models.events import assess_event
from .registry.store import RegistryStore
from .symbolizer import LocusInput, symbolize_locus


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="gep", description="Evidence-aware genome evolution research toolkit"
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate-gene-jsonl")
    v.add_argument("path")
    sj = sub.add_parser("validate-jsonl", help="Validate JSONL records against a JSON Schema")
    sj.add_argument("path")
    sj.add_argument("--schema", required=True)
    s = sub.add_parser("symbolize-locus")
    s.add_argument("--json", required=True)
    e = sub.add_parser("assess-event")
    e.add_argument("--json", required=True)
    a = sub.add_parser("register-jsonl")
    a.add_argument("collection")
    a.add_argument("path")
    a.add_argument("--db", default="data/registry")
    args = p.parse_args(argv)
    if args.cmd == "validate-gene-jsonl":
        n = 0
        for line in Path(args.path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                normalize_gene_record(json.loads(line))
                n += 1
        print(json.dumps({"valid": True, "records": n}, ensure_ascii=False))
        return 0
    if args.cmd == "validate-jsonl":
        try:
            from jsonschema import Draft202012Validator
        except ImportError:
            print("Install validation extras: pip install -e '.[validation]'", file=sys.stderr)
            return 2
        schema = json.loads(Path(args.schema).read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        count = 0
        for n, line in enumerate(Path(args.path).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                validator.validate(json.loads(line))
            except Exception as exc:
                raise ValueError(f"line {n}: {exc}") from exc
            count += 1
        print(
            json.dumps(
                {"valid": True, "records": count, "schema": str(args.schema)}, ensure_ascii=False
            )
        )
        return 0
    if args.cmd == "symbolize-locus":
        obj = json.loads(args.json)
        out = symbolize_locus(LocusInput(**obj))
        print(json.dumps(out.__dict__, ensure_ascii=False))
        return 0
    if args.cmd == "assess-event":
        print(json.dumps(assess_event(json.loads(args.json)), ensure_ascii=False))
        return 0
    if args.cmd == "register-jsonl":
        store = RegistryStore(args.db)
        added = 0
        for line in Path(args.path).read_text(encoding="utf-8").splitlines():
            if line.strip():
                added += int(store.append(args.collection, json.loads(line)))
        print(json.dumps({"appended": added}, ensure_ascii=False))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
