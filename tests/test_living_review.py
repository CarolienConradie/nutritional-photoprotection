"""The living review's decision and reporting logic, tested without a network.

What matters here is that the job cannot (a) report a record twice, (b) silently forget a
record it failed to describe, or (c) present a rule-based tier as an included study.
"""
from __future__ import annotations

import dataclasses
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.screening.living import (
    build_records,
    candidates,
    new_pmids,
    queries_matching,
    render,
    summarise,
)
from src.screening.pubmed import NcbiUnavailable, chunked, eutil, parse_efetch
from src.screening.rules import Screened, screen_abstract_record

FOUND = {"q01_med_omega3": ["111", "222"], "q05_uv_erythema_diet": ["222", "333"]}


# ----------------------------------------------------------------------- what counts as new

def test_new_pmids_is_the_union_of_queries_minus_the_baseline():
    assert new_pmids(FOUND, ["222"]) == ["111", "333"]


def test_new_pmids_is_empty_when_the_baseline_covers_everything():
    assert new_pmids(FOUND, ["111", "222", "333"]) == []


def test_new_pmids_sorts_numerically_not_lexically():
    """The baseline diff should read as a short ordered block, and '9' precedes '10'."""
    found = {"q": ["10", "9", "100", "2"]}
    assert new_pmids(found, []) == ["2", "9", "10", "100"]


def test_new_pmids_deduplicates_a_record_found_by_several_queries():
    assert new_pmids({"a": ["7"], "b": ["7"], "c": ["7"]}, []) == ["7"]


def test_queries_matching_records_every_query_that_returned_it():
    assert queries_matching("222", FOUND) == ("q01_med_omega3", "q05_uv_erythema_diet")
    assert queries_matching("111", FOUND) == ("q01_med_omega3",)
    assert queries_matching("999", FOUND) == ()


# -------------------------------------------------------------------------- assembling rows

def _records(*pmids):
    return {p: {"title": f"Study {p}", "journal": "J Invest Dermatol", "year": "2026",
                "abstract": "A randomised placebo trial of EPA and minimal erythema dose "
                            "after ultraviolet exposure in volunteers.",
                "mesh": ["Humans"], "pubtypes": ["Randomized Controlled Trial"]}
            for p in pmids}


def test_build_records_pairs_metadata_with_decisions():
    recs = _records("111")
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["111"], recs, decisions, FOUND)
    assert len(built) == 1
    assert built[0].pmid == "111"
    assert built[0].year == 2026
    assert built[0].decision.tier == "T1_primary_MED"
    assert built[0].is_candidate
    assert built[0].pubmed_url == "https://pubmed.ncbi.nlm.nih.gov/111/"


def test_build_records_skips_a_pmid_efetch_could_not_describe():
    """ESearch can return a record EFetch will not return -- withdrawn between the calls.

    Reporting it would put an untitled candidate in the pull request, and recording it in
    the baseline would mean never looking at it again.
    """
    recs = _records("111")
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["111", "222"], recs, decisions, FOUND)
    assert [r.pmid for r in built] == ["111"]


def test_build_records_puts_candidates_first():
    recs = _records("111")
    recs["222"] = {"title": "Blood pressure in primary care", "journal": "BMJ",
                   "year": "2026", "abstract": "A cohort study.", "mesh": [], "pubtypes": []}
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["222", "111"], recs, decisions, FOUND)
    assert [r.pmid for r in built] == ["111", "222"]
    assert [r.is_candidate for r in built] == [True, False]


def test_build_records_tolerates_a_missing_year():
    recs = _records("111")
    recs["111"]["year"] = ""
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    assert build_records(["111"], recs, decisions, FOUND)[0].year is None


def test_summarise_counts_by_tier():
    recs = _records("111", "222")
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["111", "222"], recs, decisions, FOUND)
    assert summarise(built) == {"T1_primary_MED": 2}


# ------------------------------------------------------------------------------- the report

def test_report_for_no_new_records_says_so_plainly():
    text = render([], run_date="2026-11-01", baseline_size=2117, searched=20)
    assert "No new records" in text
    assert "nothing downstream needs regenerating" in text
    # No tables to read when there is nothing to report.
    assert "## Candidates" not in text


def test_report_lists_candidates_with_their_evidence_and_links():
    recs = _records("34812184")
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["34812184"], recs, decisions, {"q01_med_omega3": ["34812184"]})
    text = render(built, run_date="2026-11-01", baseline_size=2117, searched=20)
    assert "1 record(s) the baseline had not seen" in text
    assert "**1** reached a candidate tier" in text
    assert "https://pubmed.ncbi.nlm.nih.gov/34812184/" in text
    assert "q01_med_omega3" in text
    assert "minimal erythema dose" in text          # the matched evidence is shown
    assert "`T1_primary_MED`" in text


def test_report_separates_screened_out_records():
    recs = {"222": {"title": "Hypertension", "journal": "BMJ", "year": "2026",
                    "abstract": "A cohort study.", "mesh": [], "pubtypes": []}}
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["222"], recs, decisions, {"q04_med_any_supp": ["222"]})
    text = render(built, run_date="2026-11-01", baseline_size=2117, searched=20)
    assert "## Screened out" in text
    assert "## Candidates" not in text
    assert "**0** reached a candidate tier" in text


def test_report_always_states_the_limits_of_rule_based_screening():
    """The claim that must never drift: a candidate is a record to read, not a finding."""
    recs = _records("111")
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["111"], recs, decisions, FOUND)
    text = render(built, run_date="2026-11-01", baseline_size=2117, searched=20)
    assert "title and abstract only" in text
    assert "not an included study" in text
    assert "Nothing here has entered the database" in text


def test_report_escapes_pipes_so_a_title_cannot_break_the_table():
    recs = _records("111")
    recs["111"]["title"] = "Omega-3 | fish oil | and MED"
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["111"], recs, decisions, FOUND)
    row = next(ln for ln in render(built, run_date="d", baseline_size=1,
                                   searched=20).splitlines() if "fish oil" in ln)
    assert "\\|" in row, "the title's pipes must be escaped"
    # Count only the delimiters: strip the escaped pipes first, then 6 columns leave 7.
    assert row.replace("\\|", "").count("|") == 7


def test_candidates_filters_to_the_tiers_worth_reading():
    recs = _records("111")
    recs["222"] = {"title": "Hypertension", "journal": "BMJ", "year": "2026",
                   "abstract": "A cohort study.", "mesh": [], "pubtypes": []}
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    built = build_records(["111", "222"], recs, decisions, FOUND)
    assert [r.pmid for r in candidates(built)] == ["111"]


# ------------------------------------------------------------------- network failure handling

def test_eutil_retries_then_raises_ncbi_unavailable():
    """An outage must be a distinct, catchable type -- the job exits 3, it does not go red."""
    calls = []

    def always_fails(url, timeout):
        calls.append(url)
        raise OSError("connection reset")

    with pytest.raises(NcbiUnavailable, match="failed after 4 attempts"):
        eutil("esearch", {"term": "x"}, tool={}, opener=always_fails, sleep=lambda s: None)
    assert len(calls) == 4


def test_eutil_returns_the_first_success_without_further_attempts():
    calls = []

    def fails_once(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise TimeoutError("slow")
        return '{"ok": true}'

    assert eutil("esearch", {}, tool={}, opener=fails_once,
                 sleep=lambda s: None) == '{"ok": true}'
    assert len(calls) == 2


def test_chunked_covers_every_item_exactly_once():
    items = [str(i) for i in range(450)]
    batches = list(chunked(items, 200))
    assert [len(b) for b in batches] == [200, 200, 50]
    assert [i for b in batches for i in b] == items


def test_parse_efetch_reads_a_structured_abstract_and_keeps_the_raw_year():
    xml = """<PubmedArticleSet><PubmedArticle><MedlineCitation>
      <PMID>34812184</PMID>
      <Article>
        <ArticleTitle>Omega-3 and <i>erythema</i></ArticleTitle>
        <Abstract>
          <AbstractText Label="BACKGROUND">Sunburn matters.</AbstractText>
          <AbstractText Label="METHODS">We measured MED.</AbstractText>
        </Abstract>
        <Journal><Title>J Invest Dermatol</Title>
          <JournalIssue><PubDate><MedlineDate>2022 May-Jun 01</MedlineDate></PubDate></JournalIssue>
        </Journal>
        <PublicationTypeList><PublicationType>Journal Article</PublicationType></PublicationTypeList>
      </Article>
      <MeshHeadingList><MeshHeading><DescriptorName>Humans</DescriptorName></MeshHeading></MeshHeadingList>
    </MedlineCitation></PubmedArticle></PubmedArticleSet>"""
    rec = parse_efetch(xml, retrieved="2026-11-01")["34812184"]
    # Inline markup is flattened, not dropped.
    assert rec["title"] == "Omega-3 and erythema"
    assert rec["abstract"] == "BACKGROUND: Sunburn matters. METHODS: We measured MED."
    assert rec["mesh"] == ["Humans"]
    # The raw capture stays faithful to PubMed; normalisation happens at use.
    assert rec["year"] == "2022 May-Jun 01"


def test_parse_efetch_skips_an_article_with_no_pmid():
    assert parse_efetch("<PubmedArticleSet><PubmedArticle><MedlineCitation>"
                        "</MedlineCitation></PubmedArticle></PubmedArticleSet>",
                        retrieved="d") == {}


def test_screened_dataclass_is_frozen_so_a_decision_cannot_be_edited_after_the_fact():
    d = Screened(tier="T1_primary_MED", reason="r")
    with pytest.raises(dataclasses.FrozenInstanceError):
        d.tier = "X_irrelevant"   # type: ignore[misc]


# ------------------------------------------------------- new to the baseline vs newly published

def _rec(pmid, year, *, candidate=True):
    recs = {pmid: {"title": f"Study {pmid}", "journal": "J", "year": year,
                   "abstract": ("A randomised placebo trial of EPA and minimal erythema "
                                "dose after ultraviolet exposure in volunteers."
                                if candidate else "A cohort study of blood pressure."),
                   "mesh": ["Humans"], "pubtypes": ["Randomized Controlled Trial"]}}
    decisions = {p: screen_abstract_record(r) for p, r in recs.items()}
    return build_records([pmid], recs, decisions, {"q": [pmid]})[0]


def test_split_by_recency_separates_a_retrieval_backlog():
    from src.screening.living import split_by_recency
    records = [_rec("1", "2026"), _rec("2", "2025"), _rec("3", "1960")]
    recent, backlog = split_by_recency(records, run_year=2026)
    assert [r.pmid for r in recent] == ["1", "2"]
    assert [r.pmid for r in backlog] == ["3"]


def test_split_by_recency_counts_an_unparseable_year_as_backlog():
    """The conservative side: never claim a record is recent without evidence."""
    from src.screening.living import split_by_recency
    recent, backlog = split_by_recency([_rec("1", "in press")], run_year=2026)
    assert recent == []
    assert [r.pmid for r in backlog] == ["1"]


def test_report_does_not_call_an_old_record_newly_published():
    """The real first run surfaced 211 records, most from before 2002.

    Describing those as new literature would be false: they are records the previously
    truncated search never retrieved.
    """
    records = [_rec("1", "2026"), _rec("2", "1960"), _rec("3", "1975")]
    text = render(records, run_date="2026-11-01", baseline_size=2117, searched=20)
    assert "3 record(s) the baseline had not seen" in text
    assert "1 were published in the last" in text
    assert "2 are older" in text
    assert "retrieval backlog rather than new literature" in text
    # The misleading phrasing must not come back.
    assert "3 new record(s)" not in text


def test_report_omits_the_backlog_note_when_everything_is_recent():
    text = render([_rec("1", "2026"), _rec("2", "2025")],
                  run_date="2026-11-01", baseline_size=2117, searched=20)
    assert "retrieval backlog" not in text
