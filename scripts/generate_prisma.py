"""Generate the PRISMA flow from the database, which is now the source of truth."""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib

import psycopg2


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    ap.add_argument("--out", default="reports/generated/prisma_phase1.json")
    a = ap.parse_args()
    conn = psycopg2.connect(a.dsn); cur = conn.cursor()

    # The truncated queries are listed individually below, so only the count and the hit
    # total are needed here.
    cur.execute("SELECT count(*), sum(total_hits) FROM lit.search_queries")
    n_q, hits = cur.fetchone()
    cur.execute("SELECT count(*) FROM lit.records")
    n_records, = cur.fetchone()
    cur.execute("""SELECT decision, reason_code, count(*) FROM lit.screening_decisions
                   WHERE stage='title_abstract' GROUP BY 1,2 ORDER BY 1,2""")
    inc, excl = 0, {}
    for decision, reason, n in cur.fetchall():
        if decision == "include": inc += n
        else: excl[reason] = excl.get(reason, 0) + n
    cur.execute("SELECT query_id, total_hits, retrieved FROM lit.search_queries WHERE truncated ORDER BY 1")
    truncated = [{"query_id": q, "total_hits": t, "retrieved": r} for q, t, r in cur.fetchall()]
    cur.execute("SELECT count(*) FROM mol.datasets")
    n_geo, = cur.fetchone()

    prisma = {
        "generated": datetime.datetime.now(datetime.UTC).date().isoformat(),
        "source": "PostgreSQL npi_dev (lit.search_queries, lit.records, lit.screening_decisions)",
        "identification": {"queries_executed": n_q,
                           "total_query_hits_reported_by_source": int(hits),
                           "unique_records_retrieved": n_records},
        "screening": {"records_screened_title_abstract": n_records,
                      "included": inc, "excluded": sum(excl.values()),
                      "exclusion_reasons": dict(sorted(excl.items(), key=lambda kv: -kv[1]))},
        "molecular": {"geo_series_registered": n_geo},
        "truncated_queries": truncated,
        "caveats": [
            "Query hit totals are not additive across queries (records overlap).",
            "Truncated queries listed above had a retmax cap hide results; GEO recall is partial.",
            "Screening is rule-based on title/abstract only; full-text screening has not run.",
            "No study has been finally included or excluded; the 70 are candidates.",
        ],
    }
    assert inc + sum(excl.values()) == n_records, "PRISMA does not balance"
    pathlib.Path(a.out).write_text(json.dumps(prisma, indent=2) + "\n")
    print(json.dumps(prisma["screening"], indent=2))
    print(f"balanced: {inc} + {sum(excl.values())} = {n_records}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
