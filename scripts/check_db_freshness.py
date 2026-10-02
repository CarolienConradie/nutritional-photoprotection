"""Report whether the database still matches the pipeline inputs and reports beside it.

Exits 1 on drift, so it can gate a regeneration:

    python3 scripts/check_db_freshness.py && python3 scripts/generate_prisma.py

The comparison logic lives in src/integrity/freshness.py and is unit-tested there. This
script only gathers the live counts.

It is deliberately not a pytest test. CI loads the small fixtures rather than the real
2,117-record corpus, so against CI's database every one of these checks would correctly
report drift. data/corpus_screened.json is also a re-fetchable derived artifact and is
gitignored, so on a fresh clone it is absent until the discovery pipeline has run; the
corpus checks are then skipped and say so, rather than failing for the wrong reason.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

import psycopg2

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.integrity.freshness import (
    compare,
    corpus_expectations,
    prisma_expectations,
    report,
    stale,
)

CORPUS = pathlib.Path("data/corpus_screened.json")
PRISMA = pathlib.Path("reports/generated/prisma_phase1.json")

RELOAD = "python3 src/ingestion/load_discovery.py  (prunes dropped records, refreshes terms)"
REGEN = "python3 scripts/generate_prisma.py  (after confirming the database is the intended one)"


def live_counts(cur) -> dict[str, int]:
    cur.execute("SELECT count(*) FROM lit.records")
    records, = cur.fetchone()
    cur.execute("""SELECT count(*) FROM lit.screening_decisions
                    WHERE stage = 'title_abstract' AND evidence_terms <> '{}'::jsonb""")
    with_terms, = cur.fetchone()
    cur.execute("""SELECT
                     count(*) FILTER (WHERE decision = 'include'),
                     count(*) FILTER (WHERE decision <> 'include')
                   FROM lit.screening_decisions WHERE stage = 'title_abstract'""")
    included, excluded = cur.fetchone()
    return {
        "records": records,
        "records_with_evidence_terms": with_terms,
        "included": included,
        "excluded": excluded,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    a = ap.parse_args()

    with psycopg2.connect(a.dsn) as conn, conn.cursor() as cur:
        actual = live_counts(cur)

    checks = []
    if CORPUS.exists():
        corpus = json.loads(CORPUS.read_text())
        checks += compare(corpus_expectations(corpus), actual, source=str(CORPUS), remedy=RELOAD)
    else:
        print(f"note: {CORPUS} is not present, so corpus checks were skipped")

    if PRISMA.exists():
        prisma = json.loads(PRISMA.read_text())
        # `records` is already covered against the corpus, which is the pipeline input and
        # therefore the authority. Checking it twice would report one drift as two.
        expected = {k: v for k, v in prisma_expectations(prisma).items() if k != "records"}
        checks += compare(expected, actual, source=str(PRISMA), remedy=REGEN)
    else:
        print(f"note: {PRISMA} is not present, so PRISMA checks were skipped")

    print(report(checks))
    return 1 if (stale(checks) or not checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
