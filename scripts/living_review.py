"""Re-run the pre-registered search and report what PubMed has added since last time.

Designed for an unattended monthly run:

    python3 scripts/living_review.py                 # search, screen, write the report
    python3 scripts/living_review.py --dry-run       # search and screen, write nothing
    python3 scripts/living_review.py --offline FILE  # replay a saved search, no network

Exit codes are the signal the workflow branches on:

    0  ran, nothing new            -- no pull request
    2  ran, new records found      -- open a pull request
    3  NCBI unreachable            -- try again next month, do not fail the run
    1  anything genuinely wrong

Cost: 20 ESearch calls return ids only, and abstracts are fetched just for PMIDs the
baseline has not seen -- so a month with nothing new costs ~20 requests, not a re-fetch of
the whole corpus.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sys

from _ncbi import request_interval, tool_params

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.screening.living import build_records, candidates, new_pmids, render
from src.screening.pubmed import NcbiUnavailable, esearch_ids, fetch_records
from src.screening.queries import ALL_QUERIES
from src.screening.rules import screen_abstract_record

BASELINE = pathlib.Path("data/metadata/living_review_baseline.json")
REPORT = pathlib.Path("reports/generated/LIVING_REVIEW.md")

EXIT_NOTHING_NEW = 0
EXIT_NEW_RECORDS = 2
EXIT_NCBI_UNAVAILABLE = 3


def load_baseline() -> dict:
    if not BASELINE.exists():
        raise SystemExit(
            f"{BASELINE} does not exist. Create it from the screened corpus first:\n"
            "    python3 scripts/living_review.py --init")
    return json.loads(BASELINE.read_text())


def write_baseline(pmids: list[str], *, run_date: str, note: str) -> None:
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    BASELINE.write_text(json.dumps({
        "updated": run_date,
        "note": note,
        "query_count": len(ALL_QUERIES),
        "pmid_count": len(pmids),
        # Sorted numerically so the diff of a monthly update is a short, readable block
        # rather than a reshuffle of 2,000 lines.
        "pmids": sorted(pmids, key=int),
    }, indent=1) + "\n")


def init_from_corpus() -> int:
    """Seed the baseline from the already-screened corpus, so run one is not a flood."""
    corpus = pathlib.Path("data/corpus_screened.json")
    if not corpus.exists():
        raise SystemExit(f"{corpus} not found -- run the discovery pipeline first "
                         "(see README, Phase 1).")
    pmids = [r["pmid"] for r in json.loads(corpus.read_text())]
    write_baseline(pmids, run_date=datetime.datetime.now(datetime.UTC).date().isoformat(),
                   note=f"seeded from {corpus} -- the corpus already screened in Phase 1")
    print(f"baseline seeded with {len(pmids):,} PMIDs from {corpus}")
    return 0


def search_all(tool: dict[str, str], pause: float) -> tuple[dict[str, list[str]], dict[str, int]]:
    found: dict[str, list[str]] = {}
    totals: dict[str, int] = {}
    for qid, term in ALL_QUERIES.items():
        ids, total = esearch_ids(term, tool=tool, pause=pause)
        found[qid] = ids
        totals[qid] = total
        shortfall = "" if len(ids) >= total else f"  (capped: {len(ids)} of {total})"
        print(f"  {qid:28s} {len(ids):5d} ids{shortfall}", file=sys.stderr)
    return found, totals


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--init", action="store_true",
                    help="seed the baseline from data/corpus_screened.json and exit")
    ap.add_argument("--dry-run", action="store_true",
                    help="report to stdout without writing the report or the baseline")
    ap.add_argument("--offline", metavar="FILE",
                    help="replay saved ESearch results instead of querying NCBI")
    ap.add_argument("--save-search", metavar="FILE",
                    help="write this run's raw ESearch results for later --offline replay")
    a = ap.parse_args()

    if a.init:
        return init_from_corpus()

    run_date = datetime.datetime.now(datetime.UTC).date().isoformat()
    baseline = load_baseline()
    known: list[str] = baseline["pmids"]
    tool, pause = tool_params(), request_interval()

    replay: dict = {}
    if a.offline:
        replay = json.loads(pathlib.Path(a.offline).read_text())
        found, totals = replay["found"], replay.get("totals", {})
        print(f"replaying {len(found)} saved queries from {a.offline}", file=sys.stderr)
    else:
        print(f"re-running {len(ALL_QUERIES)} queries against PubMed", file=sys.stderr)
        try:
            found, totals = search_all(tool, pause)
        except NcbiUnavailable as e:
            # An outage at NCBI is not a defect here. Say so and leave everything alone.
            print(f"NCBI unavailable: {e}", file=sys.stderr)
            return EXIT_NCBI_UNAVAILABLE

    if a.save_search:
        pathlib.Path(a.save_search).write_text(
            json.dumps({"found": found, "totals": totals}, indent=1) + "\n")

    fresh = new_pmids(found, known)
    print(f"\n{len(fresh)} PMID(s) not in the baseline of {len(known):,}", file=sys.stderr)

    records: dict = {}
    if fresh:
        if "records" in replay:
            records = replay["records"]
        else:
            try:
                records = fetch_records(fresh, tool=tool, retrieved=run_date, pause=pause)
            except NcbiUnavailable as e:
                print(f"NCBI unavailable while fetching abstracts: {e}", file=sys.stderr)
                return EXIT_NCBI_UNAVAILABLE

    decisions = {p: screen_abstract_record(r) for p, r in records.items()}
    new = build_records(fresh, records, decisions, found)
    report = render(new, run_date=run_date, baseline_size=len(known),
                    searched=len(found), total_hits=totals)

    if a.dry_run:
        print(report)
        print("[dry run] nothing written", file=sys.stderr)
    else:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(report)
        print(f"wrote {REPORT}", file=sys.stderr)
        if new:
            # Only record PMIDs that were actually screened. A PMID that ESearch returned
            # but EFetch could not describe stays unknown, so the next run retries it
            # instead of silently never looking at it again.
            write_baseline(known + [r.pmid for r in new], run_date=run_date,
                           note=f"{len(new)} record(s) added by the living review on {run_date}")
            print(f"baseline now {len(known) + len(new):,} PMIDs", file=sys.stderr)

    n_cand = len(candidates(new))
    print(f"\n{len(new)} new, {n_cand} candidate(s)", file=sys.stderr)
    return EXIT_NEW_RECORDS if new else EXIT_NOTHING_NEW


if __name__ == "__main__":
    raise SystemExit(main())
