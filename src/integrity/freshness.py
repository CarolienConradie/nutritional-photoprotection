"""Does the database still agree with the pipeline inputs and reports beside it?

The reports in reports/generated/ are produced from the database, and the README calls
them reproducible. That holds only while the database matches the pipeline inputs it was
loaded from. Nothing used to check it, and the two drifted: npi_dev carried 2,128
records and 67.3% evidence-term coverage while the committed PRISMA recorded 2,117 and the
screening corpus on disk implied 99.0% -- the state before the fix in c6fe8bc, in a database
nobody had reloaded. Regenerating a report from it would have silently changed every count.

This module is the comparison only. It takes counts as plain data so the rules can be
tested without a database; scripts/check_db_freshness.py does the querying.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: Records whose screening decision legitimately cites nothing: the decision was made on an
#: absence (no human participants, no nutritional exposure), so there is no matched string to
#: record. Mirrors the exemption in tests/test_schema_integrity.py.
ABSENCE_REASONS = frozenset({"no_human_participants", "no_nutritional_exposure"})


@dataclass(frozen=True)
class Check:
    """One comparison between a committed artifact and the live database."""

    name: str
    expected: int
    actual: int
    source: str
    remedy: str

    @property
    def ok(self) -> bool:
        return self.expected == self.actual

    @property
    def drift(self) -> int:
        return self.actual - self.expected

    def __str__(self) -> str:
        if self.ok:
            return f"ok    {self.name}: {self.actual:,} (matches {self.source})"
        return (f"DRIFT {self.name}: database has {self.actual:,}, "
                f"{self.source} says {self.expected:,} ({self.drift:+,})")


def corpus_expectations(corpus: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """What the committed screening corpus implies the database should contain.

    `evidence_terms` is the field that drifted, so it is counted the way the invariant
    reads it: a record carries its terms when the mapping is non-empty.
    """
    return {
        "records": len(corpus),
        "records_with_evidence_terms": sum(1 for r in corpus if r.get("evidence_terms")),
    }


def prisma_expectations(prisma: Mapping[str, Any]) -> dict[str, int]:
    """What the committed PRISMA report asserts about the database it was generated from."""
    screening = prisma.get("screening", {})
    return {
        "records": int(prisma.get("identification", {}).get("unique_records_retrieved", 0)),
        "included": int(screening.get("included", 0)),
        "excluded": int(screening.get("excluded", 0)),
    }


def compare(expected: Mapping[str, int], actual: Mapping[str, int], *,
            source: str, remedy: str) -> list[Check]:
    """One Check per key the two share. Keys absent from either side are not invented."""
    return [
        Check(name=key, expected=expected[key], actual=actual[key], source=source, remedy=remedy)
        for key in expected
        if key in actual
    ]


def stale(checks: Sequence[Check]) -> list[Check]:
    return [c for c in checks if not c.ok]


def report(checks: Sequence[Check]) -> str:
    """Human-readable result, remedies listed once rather than per failing check."""
    if not checks:
        return "no checks ran: neither the committed corpus nor the committed PRISMA was readable"

    lines = [str(c) for c in checks]
    bad = stale(checks)
    if not bad:
        lines.append(f"\nfresh: {len(checks)} checks agree with the committed artifacts")
        return "\n".join(lines)

    lines.append(f"\nstale: {len(bad)} of {len(checks)} checks disagree")
    for remedy in dict.fromkeys(c.remedy for c in bad):
        lines.append(f"  remedy: {remedy}")
    return "\n".join(lines)
