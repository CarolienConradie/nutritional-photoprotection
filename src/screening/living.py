"""The living review: what has PubMed added since the corpus was last screened?

The synthesis is a snapshot of a literature that keeps moving. This decides what is new
and how to describe it; scripts/living_review.py does the searching and the writing.

The baseline is a committed list of every PMID the corpus has already seen. Comparing
against it is what makes the monthly job cheap: 20 ESearch calls return ids only, and
abstracts are fetched for the handful of records that are actually new rather than for the
whole corpus again.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from src.screening.rules import CANDIDATE_TIERS, Screened, pubmed_year


@dataclass(frozen=True)
class NewRecord:
    """A PMID the baseline had not seen, with its screening decision."""

    pmid: str
    title: str
    journal: str
    year: int | None
    decision: Screened
    found_by: tuple[str, ...]

    @property
    def is_candidate(self) -> bool:
        return self.decision.is_candidate

    @property
    def pubmed_url(self) -> str:
        return f"https://pubmed.ncbi.nlm.nih.gov/{self.pmid}/"


def new_pmids(found: Mapping[str, Sequence[str]], baseline: Sequence[str]) -> list[str]:
    """PMIDs present in this run's search results but absent from the baseline.

    Sorted numerically so a diff of the baseline file is stable and readable. PMIDs are
    strings everywhere else because that is what E-utilities returns.
    """
    known = set(baseline)
    fresh = {pmid for ids in found.values() for pmid in ids} - known
    return sorted(fresh, key=int)


def queries_matching(pmid: str, found: Mapping[str, Sequence[str]]) -> tuple[str, ...]:
    """Which of the 20 queries returned this record -- the audit trail for why it is here."""
    return tuple(sorted(q for q, ids in found.items() if pmid in ids))


def build_records(pmids: Sequence[str], records: Mapping[str, Mapping[str, Any]],
                  decisions: Mapping[str, Screened],
                  found: Mapping[str, Sequence[str]]) -> list[NewRecord]:
    """Pair each new PMID with its metadata and decision, candidates first.

    A PMID that ESearch returned but EFetch did not describe is skipped rather than
    reported as an untitled candidate: that happens for records withdrawn between the two
    calls, and inventing a row for one would put an empty study in the report.
    """
    out = [
        NewRecord(
            pmid=pmid,
            title=str(records[pmid].get("title") or ""),
            journal=str(records[pmid].get("journal") or ""),
            year=pubmed_year(records[pmid].get("year")),
            decision=decisions[pmid],
            found_by=queries_matching(pmid, found),
        )
        for pmid in pmids
        if pmid in records and pmid in decisions
    ]
    # Candidates first, then by tier, then newest first.
    out.sort(key=lambda r: (not r.is_candidate, r.decision.tier, -(r.year or 0)))
    return out


def summarise(records: Sequence[NewRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for r in records:
        counts[r.decision.tier] = counts.get(r.decision.tier, 0) + 1
    return dict(sorted(counts.items()))


def candidates(records: Sequence[NewRecord]) -> list[NewRecord]:
    return [r for r in records if r.is_candidate]


#: A record published more than this many years before the run was not "new since last
#: month" -- it is a record the previous search never retrieved.
BACKLOG_YEARS = 2


def split_by_recency(records: Sequence[NewRecord], *, run_year: int,
                     window: int = BACKLOG_YEARS) -> tuple[list[NewRecord], list[NewRecord]]:
    """Separate recently published records from an older retrieval backlog.

    The distinction matters because "new to the baseline" and "newly published" are not the
    same thing. Lifting the ESearch retmax cap (commit 474d682) made three queries return
    519, 507 and 308 records where they had been truncated to 500, 300 and 300 -- so the
    first run after that fix surfaces records from the 1960s. Calling those new publications
    would be wrong.

    A record with no parseable year is counted as backlog: it is certainly not demonstrably
    recent, and the conservative side of this split is the one that claims less.
    """
    recent = [r for r in records if r.year is not None and r.year >= run_year - window]
    backlog = [r for r in records if r not in recent]
    return recent, backlog


def render(records: Sequence[NewRecord], *, run_date: str, baseline_size: int,
           searched: int, total_hits: Mapping[str, int] | None = None) -> str:
    """The report the pull request body quotes.

    Deliberately states what the job did and did not do: screening is title/abstract and
    rule-based, so a candidate here is a record for a human to read, not an included study.
    """
    found_candidates = candidates(records)
    lines = [
        "# Living review — records the baseline had not screened",
        "",
        f"*Run {run_date}. {searched} queries re-executed against PubMed; "
        f"baseline held {baseline_size:,} already-screened PMIDs.*",
        "",
    ]

    if not records:
        lines += [
            "**No new records.** Every PMID the search returned was already in the baseline.",
            "",
            "The corpus is unchanged, so nothing downstream needs regenerating.",
        ]
        return "\n".join(lines) + "\n"

    lines += [
        f"**{len(records)} record(s) the baseline had not seen**, of which "
        f"**{len(found_candidates)}** reached a candidate tier and warrant a human read.",
        "",
    ]

    # "New to the baseline" is not "newly published", and conflating them would overstate
    # what this run found.
    run_year = pubmed_year(run_date)
    if run_year is not None:
        recent, backlog = split_by_recency(records, run_year=run_year)
        if backlog:
            lines += [
                f"Of those, **{len(recent)} were published in the last "
                f"{BACKLOG_YEARS} years** and **{len(backlog)} are older** — a retrieval "
                "backlog rather than new literature. An older record appears here because "
                "the search now reaches it and previously did not: lifting the ESearch "
                "retmax cap uncapped three queries, so the first run after that change "
                "surfaces records the original truncated search never retrieved.",
                "",
            ]

    if found_candidates:
        lines += ["## Candidates", "",
                  "| PMID | Year | Tier | Title | Journal | Matched by |",
                  "|---|---|---|---|---|---|"]
        for r in found_candidates:
            title = r.title.replace("|", "\\|")
            lines.append(
                f"| [{r.pmid}]({r.pubmed_url}) | {r.year or '—'} | `{r.decision.tier}` | "
                f"{title} | {r.journal.replace('|', chr(92) + '|')} | "
                f"{', '.join(r.found_by) or '—'} |")
        lines.append("")
        lines += ["### Why each was tiered", ""]
        for r in found_candidates:
            terms = "; ".join(f"**{k}**: {', '.join(v)}"
                              for k, v in sorted(r.decision.evidence_terms.items()))
            lines += [f"* **{r.pmid}** — {r.decision.reason}.", f"  {terms}", ""]

    excluded = [r for r in records if not r.is_candidate]
    if excluded:
        lines += ["## Screened out", "",
                  "| PMID | Year | Tier | Title |", "|---|---|---|---|"]
        for r in excluded:
            lines.append(f"| [{r.pmid}]({r.pubmed_url}) | {r.year or '—'} | "
                         f"`{r.decision.tier}` | {r.title.replace('|', chr(92) + '|')} |")
        lines.append("")

    lines += ["## Tier counts", "", "| Tier | New records |", "|---|---|"]
    for tier, n in summarise(records).items():
        marker = "" if tier in CANDIDATE_TIERS else " *(screened out)*"
        lines.append(f"| `{tier}`{marker} | {n} |")
    lines += [
        "",
        "## What this is and is not",
        "",
        "* Screening is **rule-based, on title and abstract only**, using the same regexes as",
        "  the original corpus pass (`src/screening/rules.py`). A candidate is a record for a",
        "  human to read — not an included study.",
        "* Nothing here has entered the database, the synthesis or any report. Adding a trial",
        "  means extracting it against the Pydantic contract by hand.",
        "* The baseline file in this change records the new PMIDs, so the next run will not",
        "  report them again.",
    ]
    return "\n".join(lines) + "\n"
