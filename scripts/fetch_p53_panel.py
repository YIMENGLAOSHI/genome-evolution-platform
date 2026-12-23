#!/usr/bin/env python3
"""跨物种 TP53 家族代表性面板抓取 (Sprint 0→1 首次真实公网抓取)

目标：6 个有 TP53 同源的脊椎/无脊椎动物物种，
  调 UniProt REST API 抓 reviewed p53 家族蛋白，
  并调 NCBI E-utilities Taxonomy ESummary 抓物种元数据。

不下载序列文件；只抓 metadata。每条输出都带 provenance（source URL、
content SHA256、retrieved_at、license_note、access_class）。

幂等：--out-dir 已存在且 --overwrite 未指定时跳过。
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 6 个代表物种：跨脊椎动物 + 一个无脊椎动物，都有 TP53 家族同源
DEFAULT_PANEL = [
    {"taxon_namespace_id": "NCBI:9606", "scientific_name": "Homo sapiens", "gene_focus": "TP53"},
    {"taxon_namespace_id": "NCBI:10090", "scientific_name": "Mus musculus", "gene_focus": "Tp53"},
    {
        "taxon_namespace_id": "NCBI:10116",
        "scientific_name": "Rattus norvegicus",
        "gene_focus": "Tp53",
    },
    {"taxon_namespace_id": "NCBI:9031", "scientific_name": "Gallus gallus", "gene_focus": "TP53"},
    {"taxon_namespace_id": "NCBI:7955", "scientific_name": "Danio rerio", "gene_focus": "tp53"},
    {
        "taxon_namespace_id": "NCBI:7227",
        "scientific_name": "Drosophila melanogaster",
        "gene_focus": "dmp53",
    },
]


def http_get(url: str, timeout: int = 30) -> tuple[bytes, int, dict]:
    """纯 stdlib GET，返回 body/status/headers 简化 dict。"""
    req = urllib.request.Request(
        url, headers={"User-Agent": "genome-evolution-platform/0.2.1 (academic)"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return body, resp.status, dict(resp.headers.items())
    except urllib.error.HTTPError as e:
        return e.read(), e.code, dict(e.headers.items())
    except urllib.error.URLError as e:
        raise RuntimeError(f"network error for {url}: {e}") from e


def fetch_uniprot_p53_family(taxid: int, max_records: int = 50) -> list[dict]:
    """UniProt REST: reviewed proteins of p53 family for one taxon."""
    q = f"reviewed:true AND family:p53 AND organism_id:{taxid}"
    url = f"https://rest.uniprot.org/uniprotkb/search?query={urllib.parse.quote(q)}&format=json&size={max_records}"
    body, status, _ = http_get(url)
    if status != 200:
        raise RuntimeError(f"UniProt REST {taxid}: HTTP {status}")
    d = json.loads(body)
    out = []
    for x in d.get("results", []):
        genes = x.get("genes") or []
        gname = genes[0].get("geneName", {}).get("value", "") if genes else ""
        out.append(
            {
                "source": "UniProtKB/Swiss-Prot REST",
                "query": q,
                "accession": x.get("primaryAccession"),
                "uniProtkbId": x.get("uniProtkbId"),
                "taxon_id": x.get("organism", {}).get("taxonId"),
                "organism_scientific_name": x.get("organism", {}).get("scientificName"),
                "gene_symbol": gname,
                "protein_length": x.get("sequence", {}).get("length"),
                "entry_version": x.get("entryVersion"),
                "protein_existence": x.get("proteinExistence"),
                "annotation_score": x.get("annotationScore"),
                "entry_type": x.get("entryType"),
            }
        )
    return out


def fetch_ncbi_taxonomy(taxid: int) -> dict:
    url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=taxonomy&id={taxid}&retmode=json"
    body, status, _ = http_get(url)
    if status != 200:
        raise RuntimeError(f"NCBI Taxonomy ESummary {taxid}: HTTP {status}")
    d = json.loads(body)
    return d.get("result", {}).get(str(taxid), {})


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "p53_panel_2026-12-17"))
    ap.add_argument("--max-per-source", type=int, default=50)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument(
        "--panel-csv",
        default=None,
        help="CSV with columns: taxon_namespace_id,scientific_name,gene_focus",
    )
    a = ap.parse_args()

    out = Path(a.out_dir)
    if out.exists() and not a.overwrite:
        print(f"OUT_EXISTS: {out}  (re-run with --overwrite to replace)", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    if a.panel_csv:
        with open(a.panel_csv, encoding="utf-8-sig", newline="") as fh:
            panel = list(csv.DictReader(fh))
    else:
        panel = DEFAULT_PANEL

    tax_records = []
    protein_records = []
    provenance = []  # 每一次 HTTP 调用的 provenance entry

    retrieved_at = datetime.now(timezone.utc).isoformat()
    manifest = {
        "run_id": f"fetchrun:p53_panel_{retrieved_at}",
        "run_type": "live_public_metadata_harvest",
        "panel": panel,
        "retrieved_at": retrieved_at,
        "python_version": sys.version.split()[0],
        "source_versions": {
            "UniProtKB/Swiss-Prot": "current release (unversioned REST; retrieved live)",
            "NCBI Taxonomy E-utilities ESummary": "current (unversioned; retrieved live)",
        },
        "license_notes": {
            "UniProtKB": "UniProt states that database copyrightable parts are CC BY 4.0; "
            "components may have different licenses.",
            "NCBI E-utilities": "Public records. NCBI accession-based data usage policy applies.",
        },
        "access_class": "open",
        "records": {},
    }

    for row in panel:
        tid = int(row["taxon_namespace_id"].split(":", 1)[1])
        name = row.get("scientific_name", "")
        focus = row.get("gene_focus", "")

        # --- 1. NCBI Taxonomy summary ---
        try:
            t_body, t_status, _ = http_get(
                f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=taxonomy&id={tid}&retmode=json"
            )
            t_sha = sha256_bytes(t_body)
            t_data = json.loads(t_body)
            ts = t_data.get("result", {}).get(str(tid), {})
            ts_entry = {
                "taxon_id": tid,
                "scientific_name": ts.get("scientificname", name),
                "common_name": ts.get("commonname", ""),
                "rank": ts.get("rank", ""),
                "division": ts.get("division", ""),
                "genetic_code": ts.get("geneticcode", ""),
                "source": "NCBI Taxonomy ESummary",
                "source_url": f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=taxonomy&id={tid}&retmode=json",
                "response_sha256": t_sha,
                "http_status": t_status,
                "retrieved_at": retrieved_at,
            }
            tax_records.append(ts_entry)
            provenance.append(
                {
                    "kind": "taxonomy_lookup",
                    "taxon_id": tid,
                    "source": "NCBI Taxonomy ESummary",
                    "url": ts_entry["source_url"],
                    "http_status": t_status,
                    "response_sha256": t_sha,
                    "response_bytes": len(t_body),
                }
            )
        except Exception as e:
            provenance.append(
                {
                    "kind": "taxonomy_lookup",
                    "taxon_id": tid,
                    "source": "NCBI Taxonomy ESummary",
                    "error": str(e),
                    "retrieved_at": retrieved_at,
                }
            )

        # --- 2. UniProt p53 family reviewed proteins ---
        try:
            ps = fetch_uniprot_p53_family(tid, max_records=a.max_per_source)
            # 每条补 provenance
            q = f"reviewed:true AND family:p53 AND organism_id:{tid}"
            url = f"https://rest.uniprot.org/uniprotkb/search?query={urllib.parse.quote(q)}&format=json&size={a.max_per_source}"
            p_body, p_status, _ = http_get(url)
            p_sha = sha256_bytes(p_body)
            for p in ps:
                p["provenance"] = {
                    "source": "UniProtKB/Swiss-Prot REST",
                    "query": q,
                    "source_url": url,
                    "response_sha256": p_sha,
                    "http_status": p_status,
                    "retrieved_at": retrieved_at,
                }
                protein_records.append(p)
            provenance.append(
                {
                    "kind": "uniprot_search",
                    "taxon_id": tid,
                    "source": "UniProtKB/Swiss-Prot REST",
                    "url": url,
                    "http_status": p_status,
                    "response_sha256": p_sha,
                    "response_bytes": len(p_body),
                    "proteins_returned": len(ps),
                }
            )
            print(
                f"  [UniProt] {name:30s} ({tid:>6})  p53 family: {len(ps)} proteins  focus={focus}"
            )
        except Exception as e:
            provenance.append(
                {
                    "kind": "uniprot_search",
                    "taxon_id": tid,
                    "source": "UniProtKB/Swiss-Prot REST",
                    "error": str(e),
                    "retrieved_at": retrieved_at,
                }
            )
            print(f"  [UniProt] {name:30s} ({tid:>6})  ERROR: {e}", file=sys.stderr)

    # --- 写入 ---
    tax_path = out / "taxonomy.jsonl"
    prot_path = out / "p53_family_proteins.jsonl"
    prov_path = out / "provenance.jsonl"

    with tax_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in tax_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with prot_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in protein_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with prov_path.open("w", encoding="utf-8", newline="\n") as f:
        for r in provenance:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    manifest["records"] = {
        "taxonomy": {
            "count": len(tax_records),
            "path": str(tax_path),
            "sha256": sha256_bytes(tax_path.read_bytes()),
        },
        "p53_family_proteins": {
            "count": len(protein_records),
            "path": str(prot_path),
            "sha256": sha256_bytes(prot_path.read_bytes()),
        },
        "provenance_entries": {
            "count": len(provenance),
            "path": str(prov_path),
            "sha256": sha256_bytes(prov_path.read_bytes()),
        },
    }
    (out / "harvest_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"\nWrote to: {out}")
    print(f"  taxonomy records: {len(tax_records)}")
    print(f"  p53 family proteins: {len(protein_records)}")
    print(f"  provenance entries: {len(provenance)}")
    print(f"  manifest: {out / 'harvest_manifest.json'}")

    failed = [p for p in provenance if "error" in p]
    if failed:
        print(f"\nWARNING: {len(failed)} provenance entries have errors", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
