"""Paginated NCBI Taxonomy E-utilities client.

This client retrieves taxonomy metadata only; it does not download sequence data.
Respect NCBI usage policies, include contact information for production runs, cache results,
and keep the retrieval date and source release in provenance records.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections.abc import Iterator

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
USER_AGENT = "GenomeEvolutionPlatform/0.1.0 (research metadata client)"


def _get_json(url: str, timeout: int = 30, retries: int = 4) -> dict:
    delay = 1.0
    for attempt in range(retries):
        request = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.load(response)
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 2, 8.0)
    raise RuntimeError("unreachable")


def iter_taxonomy_search(
    term: str,
    *,
    email: str | None = None,
    api_key: str | None = None,
    page_size: int = 1000,
    batch_size: int = 200,
    max_records: int | None = 10000,
) -> Iterator[dict]:
    """Yield all matching taxon summaries up to an optional explicit cap.

    `max_records=None` requests the full result set and can be large. For repeatable
    research, save the query, access date, returned TaxIDs, and NCBI taxonomy release.
    """
    if not term.strip():
        raise ValueError("term must not be empty")
    if page_size < 1 or page_size > 10000 or batch_size < 1 or batch_size > 500:
        raise ValueError("page_size must be 1..10000; batch_size must be 1..500")
    if max_records is not None and max_records < 1:
        raise ValueError("max_records must be positive or None")

    rate_delay = 0.12 if api_key else 0.36
    params = {"db": "taxonomy", "term": term, "retmode": "json", "retmax": "0"}
    if email:
        params["email"] = email
    if api_key:
        params["api_key"] = api_key
    search = _get_json(BASE + "esearch.fcgi?" + urllib.parse.urlencode(params))
    result = search.get("esearchresult", {})
    total = int(result.get("count", 0))
    limit = total if max_records is None else min(total, max_records)

    for start in range(0, limit, page_size):
        p = {
            "db": "taxonomy",
            "term": term,
            "retmode": "json",
            "retstart": str(start),
            "retmax": str(min(page_size, limit - start)),
        }
        if email:
            p["email"] = email
        if api_key:
            p["api_key"] = api_key
        page = _get_json(BASE + "esearch.fcgi?" + urllib.parse.urlencode(p))
        ids = page.get("esearchresult", {}).get("idlist", [])
        for i in range(0, len(ids), batch_size):
            chunk = ids[i : i + batch_size]
            if not chunk:
                continue
            sp = {"db": "taxonomy", "id": ",".join(chunk), "retmode": "json"}
            if email:
                sp["email"] = email
            if api_key:
                sp["api_key"] = api_key
            time.sleep(rate_delay)
            summaries = _get_json(BASE + "esummary.fcgi?" + urllib.parse.urlencode(sp))
            records = summaries.get("result", {})
            for taxid in chunk:
                item = records.get(taxid, {})
                if not item:
                    continue
                yield {
                    "taxon_id": str(taxid),
                    "scientific_name": item.get("scientificname"),
                    "rank": item.get("rank"),
                    "parent_taxon_id": item.get("parenttaxid"),
                    "source": "NCBI Taxonomy E-utilities",
                    "source_uri": f"https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id={taxid}",
                }
            time.sleep(rate_delay)


def taxonomy_search(
    term: str, email: str | None = None, api_key: str | None = None, max_records: int | None = 1000
) -> list[dict]:
    """Convenience wrapper returning a list; capped at 1,000 results by default."""
    return list(iter_taxonomy_search(term, email=email, api_key=api_key, max_records=max_records))
