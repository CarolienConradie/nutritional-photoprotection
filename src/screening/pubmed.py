"""A small E-utilities client: paged ESearch, EFetch, and the record parser.

scripts/pubmed_search.py, scripts/gap_search.py and scripts/pubmed_fetch_abstracts.py each
carried their own copy of the retry loop, the paging loop and the XML parsing. The living
review needs all three and must behave identically to the original discovery run, so they
live here once.

Network access goes through an injectable `opener` so the retry and paging behaviour can be
tested without touching NCBI, and the parser is pure.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import Any

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

#: ESearch's practical page size.
PAGE = 500
#: A query matching more than this is too broad to be a useful recall check.
MAX_IDS = 5000
#: EFetch and ESummary accept a few hundred ids per call comfortably.
CHUNK = 200

Opener = Callable[[str, float], str]


class NcbiUnavailable(RuntimeError):
    """NCBI could not be reached or answered unusably after every retry.

    Distinct from a programming error on purpose: the living-review job treats this as
    "try again next month" rather than as a failure that should open a pull request or go
    red. An outage at NCBI is not a defect in this repository.
    """


def _urlopen(url: str, timeout: float) -> str:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode()


def eutil(endpoint: str, params: dict[str, Any], *, tool: dict[str, str],
          opener: Opener = _urlopen, attempts: int = 4, timeout: float = 90.0,
          backoff: float = 3.0, sleep: Callable[[float], None] = time.sleep) -> str:
    """One E-utilities call, retried on transient failure.

    Raises NcbiUnavailable rather than the underlying error so callers can distinguish an
    outage from a bug.
    """
    url = f"{BASE}/{endpoint}.fcgi?" + urllib.parse.urlencode({**tool, **params})
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return opener(url, timeout)
        except Exception as e:  # noqa: BLE001 - every transport failure is retryable here
            last = e
            if attempt < attempts - 1:
                sleep(backoff * (attempt + 1))
    raise NcbiUnavailable(f"{endpoint} failed after {attempts} attempts: {last}") from last


def esearch_ids(term: str, *, tool: dict[str, str], opener: Opener = _urlopen,
                pause: float = 0.34, page: int = PAGE, max_ids: int = MAX_IDS,
                sleep: Callable[[float], None] = time.sleep) -> tuple[list[str], int]:
    """Every PMID matching `term`, paging with retstart, plus the total hit count.

    Paging rather than one retmax request is deliberate: a single retmax=500 call silently
    capped recall at 500 of 512 for q11_reviews and 300 of 506 for g08_nutrient_med_broad.
    Returns the ids found and the total NCBI reports, so a caller can see a shortfall.
    """
    ids: list[str] = []
    while True:
        raw = eutil("esearch", {"db": "pubmed", "term": term, "retmax": page,
                                "retstart": len(ids), "retmode": "json"},
                    tool=tool, opener=opener, sleep=sleep)
        try:
            result = json.loads(raw).get("esearchresult", {})
        except json.JSONDecodeError as e:
            raise NcbiUnavailable(f"ESearch returned unparseable JSON for {term!r}") from e
        if "ERROR" in result or "idlist" not in result:
            raise NcbiUnavailable(
                f"ESearch returned no idlist for {term!r}: {result.get('ERROR', result)}")

        batch = result["idlist"]
        ids.extend(batch)
        total = int(result.get("count", len(ids)))
        if len(ids) >= total or not batch or len(ids) >= max_ids:
            return ids, total
        sleep(pause)


def chunked(items: Sequence[str], size: int = CHUNK) -> Iterator[Sequence[str]]:
    for i in range(0, len(items), size):
        yield items[i:i + size]


def efetch_xml(pmids: Sequence[str], *, tool: dict[str, str], opener: Opener = _urlopen) -> str:
    return eutil("efetch", {"db": "pubmed", "id": ",".join(pmids), "retmode": "xml",
                            "rettype": "abstract"},
                 tool=tool, opener=opener, timeout=120.0)


def parse_efetch(xml: str, *, retrieved: str) -> dict[str, dict[str, Any]]:
    """Parse an EFetch response into the record shape abstracts.json stores.

    `year` is kept exactly as PubMed gave it, including a free-text MedlineDate such as
    '2022 May-Jun 01'. This is the raw capture and stays faithful to the source; callers
    normalise it with rules.pubmed_year when they need an integer.
    """
    records: dict[str, dict[str, Any]] = {}
    for art in ET.fromstring(xml).iter("PubmedArticle"):
        pmid = art.findtext(".//PMID")
        if not pmid:
            continue
        # Structured abstracts split into labelled sections (BACKGROUND, METHODS, ...).
        # The label is prefixed so screening sees the same text a reader would.
        sections = []
        for t in art.iter("AbstractText"):
            label = t.get("Label") or ""
            body = "".join(t.itertext())
            sections.append(f"{label}: {body}" if label else body)
        abstract = " ".join(sections).strip()
        title_el = art.find(".//ArticleTitle")
        records[pmid] = {
            "pmid": pmid,
            "title": "".join(title_el.itertext()) if title_el is not None else "",
            "abstract": abstract,
            "mesh": [d.text for d in art.iter("DescriptorName")],
            "pubtypes": [p.text for p in art.iter("PublicationType")],
            "journal": art.findtext(".//Journal/Title") or "",
            "year": art.findtext(".//PubDate/Year")
                    or art.findtext(".//PubDate/MedlineDate") or "",
            "retrieval_date": retrieved,
        }
    return records


def fetch_records(pmids: Iterable[str], *, tool: dict[str, str], retrieved: str,
                  opener: Opener = _urlopen, pause: float = 0.34,
                  sleep: Callable[[float], None] = time.sleep) -> dict[str, dict[str, Any]]:
    """EFetch every PMID in chunks and parse the results into one mapping."""
    out: dict[str, dict[str, Any]] = {}
    ordered = list(pmids)
    for chunk in chunked(ordered):
        out.update(parse_efetch(efetch_xml(chunk, tool=tool, opener=opener),
                                retrieved=retrieved))
        sleep(pause)
    return out
