"""UniProtKB paged metadata search client (TSV; no sequence download by default)."""

from __future__ import annotations

import csv
import io
import re
import time
import urllib.parse
import urllib.request
from collections.abc import Iterator

BASE = "https://rest.uniprot.org/uniprotkb/search"
DEFAULT_FIELDS = (
    "accession",
    "id",
    "protein_name",
    "organism_name",
    "organism_id",
    "gene_primary",
    "length",
    "reviewed",
)


def _link_next(header: str | None) -> str | None:
    if not header:
        return None
    for part in header.split(","):
        if 'rel="next"' in part:
            m = re.search(r"<([^>]+)>", part)
            if m:
                return m.group(1)
    return None


def parse_uniprot_tsv(text: str) -> list[dict]:
    rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
    return [{str(k): v for k, v in row.items()} for row in rows]


def iter_uniprot_metadata(
    query: str,
    *,
    fields: tuple[str, ...] = DEFAULT_FIELDS,
    page_size: int = 500,
    max_records: int | None = 1000,
    delay_seconds: float = 0.1,
) -> Iterator[dict]:
    if not query.strip():
        raise ValueError("UniProt query must not be empty")
    if not fields or any(not re.fullmatch(r"[A-Za-z0-9_,.-]+", x) for x in fields):
        raise ValueError("invalid UniProt fields")
    if not 1 <= page_size <= 500:
        raise ValueError("page_size must be 1..500")
    if max_records is not None and max_records < 1:
        raise ValueError("max_records must be positive or None")
    params = {"query": query, "format": "tsv", "fields": ",".join(fields), "size": str(page_size)}
    url = BASE + "?" + urllib.parse.urlencode(params)
    yielded = 0
    while url:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "GenomeEvolutionPlatform/0.1.0",
                "Accept": "text/plain; format=tsv",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as response:
            body = response.read().decode("utf-8")
            next_url = _link_next(response.headers.get("Link"))
        rows = parse_uniprot_tsv(body)
        for row in rows:
            yield row
            yielded += 1
            if max_records is not None and yielded >= max_records:
                return
        url = next_url
        if url and delay_seconds:
            time.sleep(delay_seconds)


def search_uniprot_metadata(query: str, **kwargs) -> list[dict]:
    return list(iter_uniprot_metadata(query, **kwargs))
