"""The staleness guard, tested without a database.

The real drift this exists to catch: npi_dev held 2,128 records and 1,433 decisions with
evidence terms while the committed corpus held 2,117 and implied 2,096. Both numbers are
used below as the regression case.
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.integrity.freshness import (
    Check,
    compare,
    corpus_expectations,
    prisma_expectations,
    report,
    stale,
)


def _check(expected: int, actual: int, name: str = "records") -> Check:
    return Check(name=name, expected=expected, actual=actual, source="src", remedy="reload")


def test_check_is_ok_only_on_an_exact_match():
    assert _check(10, 10).ok
    assert not _check(10, 11).ok
    assert not _check(10, 9).ok


def test_drift_is_signed_so_the_direction_is_visible():
    assert _check(2117, 2128).drift == 11
    assert _check(2128, 2117).drift == -11
    assert _check(10, 10).drift == 0


def test_corpus_expectations_counts_records_and_evidence_coverage():
    corpus = [
        {"pmid": "1", "evidence_terms": {"omega3": ["EPA"]}},
        {"pmid": "2", "evidence_terms": {}},            # an absence exclusion
        {"pmid": "3", "evidence_terms": {"antiox": ["vitamin C"]}},
        {"pmid": "4"},                                   # field missing entirely
    ]
    assert corpus_expectations(corpus) == {"records": 4, "records_with_evidence_terms": 2}


def test_corpus_expectations_on_an_empty_corpus():
    assert corpus_expectations([]) == {"records": 0, "records_with_evidence_terms": 0}


def test_prisma_expectations_reads_the_committed_counts():
    prisma = {
        "identification": {"unique_records_retrieved": 2117},
        "screening": {"included": 70, "excluded": 2047},
    }
    assert prisma_expectations(prisma) == {"records": 2117, "included": 70, "excluded": 2047}


def test_prisma_expectations_tolerates_a_truncated_report():
    """A malformed report must not crash the check; it yields zeros and then mismatches."""
    assert prisma_expectations({}) == {"records": 0, "included": 0, "excluded": 0}


def test_compare_only_checks_keys_present_on_both_sides():
    checks = compare({"records": 5, "absent_from_db": 1}, {"records": 5, "extra": 9},
                     source="corpus", remedy="reload")
    assert [c.name for c in checks] == ["records"]


def test_compare_detects_the_real_drift():
    """The observed regression: 11 surplus records, 633 decisions missing their terms.

    These are the counts scripts/check_db_freshness.py actually reported against npi_dev
    on 2026-10-01, pinned here so a future change to the comparison cannot quietly stop
    detecting them.
    """
    checks = compare(
        {"records": 2117, "records_with_evidence_terms": 2066},
        {"records": 2128, "records_with_evidence_terms": 1433},
        source="data/corpus_screened.json", remedy="re-run load_discovery.py",
    )
    assert len(stale(checks)) == 2
    assert {c.name: c.drift for c in checks} == {
        "records": 11, "records_with_evidence_terms": -633,
    }


def test_a_fresh_database_reports_no_drift():
    checks = compare({"records": 2117}, {"records": 2117}, source="corpus", remedy="reload")
    assert stale(checks) == []
    assert "fresh" in report(checks)


def test_report_names_the_drift_and_the_remedy_once():
    checks = compare({"records": 2117, "included": 70},
                     {"records": 2128, "included": 71},
                     source="prisma_phase1.json", remedy="re-run generate_prisma.py")
    text = report(checks)
    assert "DRIFT" in text
    assert "stale: 2 of 2" in text
    # Two failing checks share one remedy, so it is printed once rather than twice.
    assert text.count("re-run generate_prisma.py") == 1


def test_report_is_explicit_when_nothing_could_be_checked():
    assert "no checks ran" in report([])
