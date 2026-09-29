"""Loader behaviour that the schema cannot enforce on its own.

src/ingestion/load_discovery.py documents itself as idempotent -- "re-running replaces the
discovery tables without touching extracted evidence". It upserted without ever deleting, so
a corpus that shrank left records behind and every PRISMA count was computed over them.
"""
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.ingestion.load_discovery import prune_absent_records


def _record(cur, pmid: str) -> int:
    cur.execute("""INSERT INTO lit.records (pubmed_id, title, retrieval_date)
                   VALUES (%s, %s, '2026-01-01') RETURNING record_id""",
                (pmid, f"Record {pmid}"))
    return cur.fetchone()[0]


def _screen(cur, record_id: int) -> None:
    # decision='exclude' needs a reason_code: schema constraint screening_exclusion_needs_reason.
    cur.execute("""INSERT INTO lit.screening_decisions
                       (record_id, stage, decision, reason_code, screener)
                   VALUES (%s, 'title_abstract', 'exclude', 'animal_study', 'rule_based_v1')""",
                (record_id,))


def test_prune_removes_records_no_longer_in_the_corpus(cur):
    keep, drop = _record(cur, "P_keep"), _record(cur, "P_drop")
    _screen(cur, keep)
    _screen(cur, drop)

    removed = prune_absent_records(cur, {"P_keep"})

    assert removed == 1
    cur.execute("SELECT pubmed_id FROM lit.records WHERE pubmed_id IN ('P_keep','P_drop')")
    assert [r[0] for r in cur.fetchall()] == ["P_keep"]


def test_prune_cascades_to_screening_decisions(cur):
    """A pruned record must not leave a screening decision behind to be counted."""
    drop = _record(cur, "P_drop2")
    _screen(cur, drop)

    prune_absent_records(cur, set())

    cur.execute("SELECT count(*) FROM lit.screening_decisions WHERE record_id = %s", (drop,))
    assert cur.fetchone()[0] == 0


def test_prune_never_touches_a_record_the_extraction_layer_adopted(cur):
    """Extracted evidence outranks the discovery corpus: an adopted record is kept."""
    adopted = _record(cur, "P_adopted")
    cur.execute("""INSERT INTO lit.studies (record_id, title, report_role)
                   VALUES (%s, 'Adopted publication', 'primary_outcome_report')""", (adopted,))

    removed = prune_absent_records(cur, set())

    assert removed == 0
    cur.execute("SELECT count(*) FROM lit.records WHERE record_id = %s", (adopted,))
    assert cur.fetchone()[0] == 1


def test_prune_is_a_noop_when_the_corpus_is_unchanged(cur):
    a, b = _record(cur, "P_a"), _record(cur, "P_b")
    assert prune_absent_records(cur, {"P_a", "P_b"}) == 0
    cur.execute("SELECT count(*) FROM lit.records WHERE record_id IN (%s,%s)", (a, b))
    assert cur.fetchone()[0] == 2
