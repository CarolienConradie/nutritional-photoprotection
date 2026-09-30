"""Phase 3 ingestion: load the Phase 1 discovery corpus into PostgreSQL.

Loads search queries, retrieved records, query->record links and the rule-based screening
decisions. After this runs, the PRISMA flow is a SQL query rather than a hand-maintained
count, and every screening decision carries the terms that triggered it.

Idempotent: re-running replaces the discovery tables without touching extracted evidence.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import pathlib
import sys

import psycopg2
from psycopg2.extras import Json, execute_values

log = logging.getLogger("npi.ingest")

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "data"

# Additional exclusion codes needed by the rule-based screener; seeded idempotently so the
# loader never fails on a fresh database that predates them.
EXTRA_REASONS = [
    ("no_human_participants", "No human participants identified", "title_abstract",
     "Neither an explicit human population nor a Humans MeSH term"),
]

# Ordered: the first matching predicate wins, mirroring the Phase 1 screening cascade.
EXCLUSION_RULES = [
    ("is_review",      lambda r: r["is_review"],            "review_article"),
    ("animal_only",    lambda r: r["animal_only"],          "animal_study"),
    ("not_human",      lambda r: not r["human"],            "no_human_participants"),
    ("no_nutrition",   lambda r: not r["nutritional"],      "no_nutritional_exposure"),
    ("no_uv_outcome",  lambda r: not r["has_med_outcome"],  "no_uv_outcome"),
    ("topical",        lambda r: r["route"] == "topical",   "topical_route"),
    ("route_unclear",  lambda r: r["route"] == "unclear",   "route_unclear"),
]

SCREENER = "rule_based_v1"


def _load(path: pathlib.Path):
    with path.open() as fh:
        return json.load(fh)


def connect(dsn: str):
    conn = psycopg2.connect(dsn)
    conn.autocommit = False
    return conn


def load_queries(cur, retrieved_at: dt.datetime) -> dict[str, str]:
    """Insert Phase 1 search queries. Returns {query_id: source}."""
    rows = []
    for q in _load(DATA / "metadata" / "pubmed_query_log.json"):
        rows.append((q["query_id"], "pubmed", q["term"], retrieved_at,
                     q["total_hits"], q["retrieved_ids"]))
    for qid, g in _load(DATA / "raw" / "pubmed" / "gap_searches.json").items():
        rows.append((qid, "pubmed", g["term"], retrieved_at, g["count"], len(g["docs"])))

    execute_values(cur, """
        INSERT INTO lit.search_queries
            (query_id, source, query_string, executed_at, total_hits, retrieved)
        VALUES %s
        ON CONFLICT (query_id) DO UPDATE SET
            query_string = EXCLUDED.query_string,
            total_hits   = EXCLUDED.total_hits,
            retrieved    = EXCLUDED.retrieved
    """, rows)
    log.info("search_queries: %d", len(rows))
    return {r[0]: r[1] for r in rows}


def prune_absent_records(cur, pubmed_ids: set[str]) -> int:
    """Delete discovery records that are no longer in the corpus. Returns the count.

    Without this the loader only ever grew: a corpus that shrank between runs left the
    superseded records in place, and because the PRISMA flow is a SQL query over
    lit.records, every identification and screening count was inflated by rows no
    current query had returned.

    Records adopted by the extraction layer are never pruned -- lit.studies.record_id has
    no ON DELETE, so extracted evidence deliberately outranks the discovery corpus.
    lit.search_results and lit.screening_decisions cascade.
    """
    cur.execute("""
        DELETE FROM lit.records r
         WHERE r.pubmed_id IS NOT NULL
           AND NOT (r.pubmed_id = ANY(%s))
           AND NOT EXISTS (SELECT 1 FROM lit.studies s WHERE s.record_id = r.record_id)
    """, (list(pubmed_ids),))
    removed = cur.rowcount
    if removed:
        log.warning("pruned %d record(s) no longer in the discovery corpus", removed)
    return removed


def load_records(cur, abstracts: dict) -> dict[str, int]:
    """Insert retrieved records. Returns {pubmed_id: record_id}."""
    rows = []
    for pmid, r in abstracts.items():
        year = r.get("year") or ""
        year_int = int(year[:4]) if year[:4].isdigit() else None
        rows.append((pmid, r.get("doi"), r.get("pmc"), r["title"][:4000] or "(no title)",
                     r.get("journal"), year_int, r.get("pubtypes") or [],
                     r.get("abstract") or None, r["retrieval_date"],
                     f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"))

    execute_values(cur, """
        INSERT INTO lit.records
            (pubmed_id, doi, pmcid, title, journal, pub_year, publication_types,
             abstract, retrieval_date, source_url)
        VALUES %s
        ON CONFLICT (pubmed_id) DO UPDATE SET
            title = EXCLUDED.title, abstract = EXCLUDED.abstract,
            doi = EXCLUDED.doi, pmcid = EXCLUDED.pmcid
    """, rows, page_size=500)

    cur.execute("SELECT pubmed_id, record_id FROM lit.records WHERE pubmed_id IS NOT NULL")
    ids = dict(cur.fetchall())
    log.info("records: %d inserted/updated, %d total in table", len(rows), len(ids))
    return ids


def load_search_results(cur, record_ids: dict[str, int]) -> int:
    """Link queries to the records they returned."""
    pairs: set[tuple[str, int]] = set()

    for qid, g in _load(DATA / "raw" / "pubmed" / "gap_searches.json").items():
        for d in g["docs"]:
            rid = record_ids.get(d["pmid"])
            if rid:
                pairs.add((qid, rid))

    # The systematic queries recorded provenance on the register rather than per query file.
    register = _load(DATA / "raw" / "pubmed" / "candidate_register.json")
    for rec in register:
        rid = record_ids.get(rec["pmid"])
        if not rid:
            continue
        for qid in rec.get("found_by", []):
            pairs.add((qid, rid))

    cur.execute("SELECT query_id FROM lit.search_queries")
    known = {r[0] for r in cur.fetchall()}
    pairs = {(q, r) for q, r in pairs if q in known}

    execute_values(cur, """
        INSERT INTO lit.search_results (query_id, record_id) VALUES %s
        ON CONFLICT DO NOTHING
    """, sorted(pairs), page_size=1000)
    log.info("search_results: %d query-record links", len(pairs))
    return len(pairs)


def load_screening(cur, record_ids: dict[str, int]) -> dict[str, int]:
    """Record one rule-based title/abstract decision per record, with its evidence."""
    corpus = _load(DATA / "corpus_screened.json")
    core = {r["pmid"] for r in _load(DATA / "core_candidates.json")}
    # Evidence terms come from the corpus itself, which consolidate_corpus.py screens in
    # full. data/interim_screening.json is written two steps earlier, before the gap-search
    # records are merged, so taking evidence from it left a third of the decisions with no
    # terms at all. It is still consulted as a fallback for anything the corpus lacks.
    screened = _load(DATA / "interim_screening.json")
    evidence = {r["pmid"]: r.get("evidence_terms", {}) for r in screened}
    for r in corpus:
        if r.get("evidence_terms"):
            evidence[r["pmid"]] = r["evidence_terms"]

    rows, counts = [], {"include": 0}
    for r in corpus:
        rid = record_ids.get(r["pmid"])
        if not rid:
            continue
        if r["pmid"] in core:
            decision, reason = "include", None
            counts["include"] += 1
        else:
            reason = next((code for _, pred, code in EXCLUSION_RULES if pred(r)), "route_unclear")
            decision = "exclude"
            counts[reason] = counts.get(reason, 0) + 1
        rows.append((rid, "title_abstract", decision, reason, SCREENER,
                     Json(evidence.get(r["pmid"], {})), None))

    execute_values(cur, """
        INSERT INTO lit.screening_decisions
            (record_id, stage, decision, reason_code, screener, evidence_terms, notes)
        VALUES %s
        ON CONFLICT (record_id, stage, screener) DO UPDATE SET
            decision = EXCLUDED.decision, reason_code = EXCLUDED.reason_code,
            evidence_terms = EXCLUDED.evidence_terms
    """, rows, page_size=500)
    log.info("screening_decisions: %d", len(rows))
    return counts


def load_geo(cur) -> int:
    """Register the human, UV-relevant GEO series discovered in Phase 1."""
    series = _load(DATA / "raw" / "geo" / "geo_series_register.json")
    rows = []
    for s in series:
        if not (s.get("uv_relevant") and s.get("human")):
            continue
        rows.append((s["accession"], "GEO", s["title"][:4000], (s.get("summary") or "")[:8000],
                     s.get("taxon"), s.get("in_vivo_skin"), s.get("platform"),
                     s.get("n_samples"), s.get("pmids") or [], s["url"],
                     s.get("retrieval_date")))
    execute_values(cur, """
        INSERT INTO mol.datasets
            (accession, source, title, summary, organism, in_vivo, platform,
             n_samples, linked_pubmed_ids, url, retrieval_date)
        VALUES %s
        ON CONFLICT (accession) DO UPDATE SET
            title = EXCLUDED.title, summary = EXCLUDED.summary,
            n_samples = EXCLUDED.n_samples
    """, rows, page_size=200)
    log.info("mol.datasets: %d", len(rows))
    return len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    ap.add_argument("--skip-geo", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    abstracts = _load(DATA / "raw" / "pubmed" / "abstracts.json")
    retrieved_at = dt.datetime.fromisoformat(
        next(iter(abstracts.values()))["retrieval_date"]).replace(tzinfo=dt.UTC)

    conn = connect(args.dsn)
    try:
        with conn.cursor() as cur:
            execute_values(cur, """
                INSERT INTO ref.exclusion_reasons (reason_code, label, stage, description)
                VALUES %s ON CONFLICT (reason_code) DO NOTHING
            """, EXTRA_REASONS)

            load_queries(cur, retrieved_at)
            record_ids = load_records(cur, abstracts)
            if prune_absent_records(cur, set(abstracts)):
                record_ids = {p: r for p, r in record_ids.items() if p in abstracts}
            load_search_results(cur, record_ids)
            counts = load_screening(cur, record_ids)
            if not args.skip_geo:
                load_geo(cur)
        conn.commit()
    except Exception:
        conn.rollback()
        log.exception("ingestion failed; database rolled back")
        return 1
    finally:
        conn.close()

    log.info("screening summary: %s", dict(sorted(counts.items(), key=lambda kv: -kv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
