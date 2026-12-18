"""ENA Portal API paged metadata search; raw sequence files are not fetched."""

from __future__ import annotations

import csv
import io
import time
import urllib.parse
import urllib.request
from collections.abc import Iterator

BASE = "https://www.ebi.ac.uk/ena/portal/api/search"
DEFAULT_READ_RUN_FIELDS = (
    "run_accession",
    "sample_accession",
    "study_accession",
    "tax_id",
    "scientific_name",
    "library_strategy",
    "library_source",
    "library_selection",
    "platform",
    "instrument_model",
    "first_public",
)


def parse_ena_tsv(text: str) -> list[dict]:
    return [
        {str(k): v for k, v in row.items()}
        for row in csv.DictReader(io.StringIO(text), delimiter="\t")
    ]


def iter_ena_metadata(
    result: str,
    query: str,
    *,
    fields: tuple[str, ...] = DEFAULT_READ_RUN_FIELDS,
    page_size: int = 1000,
    max_records: int | None = 10000,
    delay_seconds: float = 0.15,
) -> Iterator[dict]:
    if not result or not query.strip():
        raise ValueError("ENA result and query are required")
    if not fields or any(not x.replace("_", "").isalnum() for x in fields):
        raise ValueError("invalid ENA field")
    if not 1 <= page_size <= 100000:
        raise ValueError("page_size must be 1..100000")
    if max_records is not None and max_records < 1:
        raise ValueError("max_records must be positive or None")
    offset = 0
    yielded = 0
    while max_records is None or yielded < max_records:
        limit = page_size if max_records is None else min(page_size, max_records - yielded)
        params = {
            "result": result,
            "query": query,
            "fields": ",".join(fields),
            "format": "tsv",
            "limit": str(limit),
            "offset": str(offset),
        }
        url = BASE + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "GenomeEvolutionPlatform/0.1.0",
                "Accept": "text/tab-separated-values",
            },
        )
        with urllib.request.urlopen(req, timeout=90) as response:
            body = response.read().decode("utf-8")
        rows = parse_ena_tsv(body)
        if not rows:
            return
        for row in rows:
            yield row
            yielded += 1
            if max_records is not None and yielded >= max_records:
                return
        offset += len(rows)
        if len(rows) < limit:
            return
        if delay_seconds:
            time.sleep(delay_seconds)


def search_ena_metadata(result: str, query: str, **kwargs) -> list[dict]:
    return list(iter_ena_metadata(result, query, **kwargs))
