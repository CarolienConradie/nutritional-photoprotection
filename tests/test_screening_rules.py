"""The screening rules, now that they are a library rather than a script's side effect.

scripts/screen_candidates.py had no tests because importing it screened the whole corpus
and overwrote the corpus files. These cover every tier the cascade can reach, the order
dependence between its branches, and the date parsing that used to crash the script.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.screening.rules import (
    CANDIDATE_TIERS,
    TIERS,
    matched_terms,
    pubmed_year,
    screen,
    screen_abstract_record,
    sort_key,
)

MED_TRIAL = ("Fish oil supplementation and minimal erythema dose",
             "A randomised placebo-controlled trial in healthy volunteers measuring MED "
             "after solar-simulated ultraviolet exposure following EPA capsules.")


# --------------------------------------------------------------------------- date parsing

@pytest.mark.parametrize("raw,expected", [
    ("2019", 2019),
    (2019, 2019),
    # The two real records that made the screening step crash on re-run. PubMed has no
    # PubDate/Year for them, so pubmed_fetch_abstracts.py:56 fell back to MedlineDate.
    ("2022 May-Jun 01", 2022),
    ("1973 Dec 21-28", 1973),
    ("1998 Nov-Dec", 1998),
    ("", None),
    (None, None),
    ("in press", None),
])
def test_pubmed_year_extracts_a_four_digit_year_or_nothing(raw, expected):
    assert pubmed_year(raw) == expected


def test_sort_key_orders_by_tier_then_year_descending():
    rows = [
        {"tier": "T1_primary_MED", "year": "1994"},
        {"tier": "T1_primary_MED", "year": "2021"},
        {"tier": "X_irrelevant", "year": "2025"},
    ]
    assert [r["year"] for r in sorted(rows, key=sort_key)] == ["2021", "1994", "2025"]


def test_sort_key_tolerates_an_unparseable_year_instead_of_raising():
    """The regression: int('2022 May-Jun 01') raised ValueError and killed the whole run."""
    rows = [{"tier": "T1_primary_MED", "year": "2022 May-Jun 01"},
            {"tier": "T1_primary_MED", "year": "in press"},
            {"tier": "T1_primary_MED", "year": "2024"}]
    assert [r["year"] for r in sorted(rows, key=sort_key)] == [
        "2024", "2022 May-Jun 01", "in press"]


# ------------------------------------------------------------------------------- tiering

def test_t1_requires_med_specifically():
    assert screen(*MED_TRIAL).tier == "T1_primary_MED"


def test_t2_is_t1_without_a_med_mention():
    """Same record, erythema but no MED: the outcome is there, its threshold is not."""
    decision = screen(
        "Fish oil supplementation and sunburn",
        "A randomised placebo-controlled trial in healthy volunteers measuring erythema "
        "after solar-simulated ultraviolet exposure following EPA capsules.")
    assert decision.tier == "T2_human_uv_nutrition"


def test_t3_keeps_reviews_that_combine_nutrition_and_uv_for_reference_chasing():
    decision = screen("Dietary antioxidants and photoprotection",
                      "This systematic review summarises carotenoid supplementation and "
                      "ultraviolet erythema in human volunteers.",
                      pubtypes=["Review", "Systematic Review"])
    assert decision.tier == "T3_review_source_mining"


def test_x_review_offtopic_drops_reviews_without_the_combination():
    decision = screen("Advances in dermatological surgery",
                      "A narrative review of operative technique.",
                      pubtypes=["Review"])
    assert decision.tier == "X_review_offtopic"


def test_a_clinical_trial_is_not_treated_as_a_review_even_when_also_typed_review():
    """The `not Clinical Trial|Randomized` guard: a trial indexed with both must stay a trial."""
    title, abstract = MED_TRIAL
    assert screen(title, abstract, pubtypes=["Review"]).tier == "T3_review_source_mining"
    assert screen(title, abstract,
                  pubtypes=["Review", "Randomized Controlled Trial"]).tier == "T1_primary_MED"


def test_x_nonhuman_catches_animal_work_with_no_human_signal():
    decision = screen("Beta-carotene and UV erythema in hairless mice",
                      "Dietary beta-carotene was fed to hairless mice before ultraviolet "
                      "irradiation.")
    assert decision.tier == "X_nonhuman"


def test_mesh_humans_rescues_a_record_with_no_human_wording():
    """is_human is `wording OR MeSH Humans`, so the MeSH term alone must be enough."""
    title = "Beta-carotene and minimal erythema dose"
    abstract = ("Dietary beta-carotene intake was compared against ultraviolet erythema "
                "thresholds in mice and men.")
    assert screen(title, abstract).tier == "X_nonhuman"
    assert screen(title, abstract, mesh=["Humans"]).tier == "T1_primary_MED"


def test_t4_is_nutrition_and_uv_without_an_erythema_outcome():
    decision = screen("Omega-3 and cutaneous prostaglandins after UV",
                      "Healthy volunteers took fish oil; ultraviolet-induced PGE2 was "
                      "measured in skin biopsies.")
    assert decision.tier == "T4_human_uv_mechanistic"


def test_x_irrelevant_is_the_fallthrough():
    assert screen("Hypertension in primary care",
                  "A cohort study of blood pressure control.").tier == "X_irrelevant"


def test_nutrition_alone_without_uv_is_not_a_candidate():
    decision = screen("Fish oil and triglycerides",
                      "A randomised trial of EPA capsules in healthy volunteers.")
    assert decision.tier == "X_irrelevant"
    assert not decision.is_candidate


# ---------------------------------------------------------------------------- audit trail

def test_evidence_terms_record_what_matched_and_omit_what_did_not():
    decision = screen(*MED_TRIAL)
    assert "minimal erythema dose" in decision.evidence_terms["med"]
    assert sorted(decision.evidence_terms["fatty_acid"]) == ["epa", "fish oil"]
    # Categories with no match are absent rather than present-and-empty: the database
    # invariant reads a non-empty mapping as "this decision cites its evidence".
    assert "animal" not in decision.evidence_terms
    assert all(v for v in decision.evidence_terms.values())


def test_matched_terms_are_deduplicated_lowercased_and_sorted():
    from src.screening.rules import FA_RX
    assert matched_terms(FA_RX, "EPA and epa and DHA and fish oil") == ["dha", "epa", "fish oil"]


def test_every_tier_the_cascade_emits_is_declared():
    """TIERS and CANDIDATE_TIERS are used to build the living-review report headings."""
    assert set(TIERS) >= CANDIDATE_TIERS
    assert not any(t.startswith("X_") for t in CANDIDATE_TIERS)


def test_screen_abstract_record_tolerates_missing_fields():
    """Records come from PubMed; a missing abstract or pubtype list must not raise."""
    assert screen_abstract_record({"title": "x"}).tier == "X_irrelevant"
    assert screen_abstract_record({}).tier == "X_irrelevant"
    assert screen_abstract_record(
        {"title": MED_TRIAL[0], "abstract": MED_TRIAL[1], "mesh": None, "pubtypes": None},
    ).tier == "T1_primary_MED"
