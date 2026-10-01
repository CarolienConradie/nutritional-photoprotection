"""Tests for the molecular analysis layer.

The design-decoding test matters most: GSE86406's sample titles are actively misleading, and
reading them wrongly would invert the project's main mechanistic contrast.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import pytest

from src.molecular.differential import benjamini_hochberg, differential_expression, dose_response
from src.molecular.geo_matrix import annotate_gse86406
from src.molecular.pathways import PATHWAYS, enrichment

# ------------------------------------------------------------------ multiple testing

def test_bh_leaves_a_single_pvalue_unchanged():
    assert benjamini_hochberg(np.array([0.03]))[0] == pytest.approx(0.03)


def test_bh_matches_hand_calculation():
    p = np.array([0.01, 0.02, 0.03, 0.04, 0.05])
    q = benjamini_hochberg(p)
    # q_i = min over j>=i of p_j * n / j
    assert q[0] == pytest.approx(0.05)
    assert q[-1] == pytest.approx(0.05)
    assert np.all(np.diff(q) >= -1e-12), "BH output must be monotone non-decreasing"


def test_bh_never_reduces_a_pvalue():
    p = np.random.default_rng(0).uniform(0, 1, 500)
    assert np.all(benjamini_hochberg(p) >= p - 1e-12)


def test_bh_is_capped_at_one():
    assert benjamini_hochberg(np.array([0.9, 0.95, 0.99])).max() <= 1.0


def test_bh_tolerates_nan():
    q = benjamini_hochberg(np.array([0.01, np.nan, 0.5]))
    assert np.isnan(q[1]) and not np.isnan(q[0])


# ------------------------------------------------------------------ differential expression

def _frame(shift=0.0, n=6, probes=50, seed=0):
    rng = np.random.default_rng(seed)
    a = rng.normal(8.0, 0.3, (probes, n))
    b = rng.normal(8.0, 0.3, (probes, n))
    a[0] += shift                                  # one genuinely changed probe
    cols_a = [f"A{i}" for i in range(n)]
    cols_b = [f"B{i}" for i in range(n)]
    return pd.DataFrame(np.hstack([a, b]), columns=cols_a + cols_b,
                        index=[f"p{i}" for i in range(probes)]), cols_a, cols_b


def test_fold_change_sign_follows_group_a():
    e, A, B = _frame(shift=3.0)
    r = differential_expression(e, A, B)
    assert r.loc["p0", "log2_fold_change"] > 2.0, "group_a higher must give a positive log2FC"
    r2 = differential_expression(e, B, A)
    assert r2.loc["p0", "log2_fold_change"] < -2.0


def test_real_difference_is_detected():
    e, A, B = _frame(shift=3.0)
    r = differential_expression(e, A, B)
    assert r.loc["p0", "adjusted_p_value"] < 0.05


def test_null_data_yields_no_discoveries():
    """With no true signal, BH should keep discoveries at zero far more often than not."""
    e, A, B = _frame(shift=0.0, probes=200, seed=7)
    r = differential_expression(e, A, B)
    assert (r.adjusted_p_value < 0.05).sum() == 0


def test_expression_floor_filters_probes():
    e, A, B = _frame()
    e.iloc[:10] = 1.0                              # below a floor of 4
    r = differential_expression(e, A, B, min_expr=4.0)
    assert len(r) == len(e) - 10


def test_results_are_sorted_by_pvalue():
    e, A, B = _frame(shift=3.0)
    r = differential_expression(e, A, B)
    assert r["p_value"].is_monotonic_increasing


# ------------------------------------------------------------------ dose response

def test_dose_response_detects_a_monotone_trend():
    dose = np.array([0, 0, 50, 50, 100, 100, 200, 200], dtype=float)
    rng = np.random.default_rng(1)
    x = rng.normal(8, 0.05, (30, 8))
    x[0] = 8 + dose / 100.0                        # clean monotone increase
    e = pd.DataFrame(x, columns=[f"S{i}" for i in range(8)],
                     index=[f"p{i}" for i in range(30)])
    r = dose_response(e, list(e.columns), dose)
    assert r.loc["p0", "spearman_rho"] > 0.9
    assert r.loc["p0", "adjusted_p_value"] < 0.05


def test_dose_response_needs_enough_distinct_doses():
    dose = np.array([0, 0, 0, 0, 0, 0], dtype=float)
    e = pd.DataFrame(np.random.default_rng(2).normal(8, 0.3, (5, 6)),
                     columns=[f"S{i}" for i in range(6)], index=[f"p{i}" for i in range(5)])
    r = dose_response(e, list(e.columns), dose)
    assert r["spearman_rho"].isna().all(), "a single dose level cannot support a correlation"


# ------------------------------------------------------------------ GSE86406 design decoding

def _titles(*names):
    return pd.DataFrame({"title": list(names)}, index=[f"GSM{i}" for i in range(len(names))])


def test_no_prefix_means_untreated_not_unirradiated():
    """`Skin_SSR_No50KVitD` is IRRADIATED but untreated. Misreading it inverts the contrast."""
    d = annotate_gse86406(_titles("Skin_SSR_No50KVitD", "Skin_SSR_50KVitD",
                                  "Skin_NoSSRcontrol_rep1"))
    assert d.iloc[0]["irradiated"] is np.True_ or d.iloc[0]["irradiated"] == True  # noqa: E712
    assert not d.iloc[0]["treated"]
    assert d.iloc[1]["irradiated"] and d.iloc[1]["treated"]
    assert not d.iloc[2]["irradiated"]


def test_group_labels_are_assigned_correctly():
    d = annotate_gse86406(_titles("Skin_NoSSRcontrol_rep1", "Skin_SSR_Noplacebo_rep1",
                                  "Skin_SSR_Placebo_rep1", "Skin_SSR_200KVitD_rep1"))
    assert list(d["group"]) == ["unirradiated_control", "irradiated_untreated",
                                "irradiated_placebo", "irradiated_vitaminD"]


def test_dose_is_parsed_and_placebo_is_zero():
    d = annotate_gse86406(_titles("Skin_SSR_50KVitD_rep1", "Skin_SSR_200KVitD_rep1",
                                  "Skin_SSR_Placebo_rep1", "Skin_NoSSRcontrol_rep1"))
    assert d.iloc[0]["vitd_dose_iu"] == 50000
    assert d.iloc[1]["vitd_dose_iu"] == 200000
    assert d.iloc[2]["vitd_dose_iu"] == 0
    assert np.isnan(d.iloc[3]["vitd_dose_iu"]), "unirradiated controls have no dose"


# ------------------------------------------------------------------ pathway enrichment

def test_enrichment_finds_a_planted_signal():
    bg = {f"G{i}" for i in range(1000)} | PATHWAYS["DNA damage and repair"]
    hits = set(PATHWAYS["DNA damage and repair"])
    res = {r["pathway"]: r for r in enrichment(hits, bg)}
    dna = res["DNA damage and repair"]
    assert dna["hits_in_pathway"] == dna["genes_in_pathway"]
    assert dna["p_value"] < 1e-6


def test_enrichment_is_null_for_unrelated_hits():
    bg = {f"G{i}" for i in range(1000)} | PATHWAYS["DNA damage and repair"]
    hits = {f"G{i}" for i in range(50)}
    res = {r["pathway"]: r for r in enrichment(hits, bg)}
    assert res["DNA damage and repair"]["p_value"] > 0.2


def test_background_restricts_to_testable_genes():
    """Genes absent from the array must not count toward a pathway's size."""
    bg = {"TP53", "CDKN1A", "MDM2"} | {f"G{i}" for i in range(100)}
    res = {r["pathway"]: r for r in enrichment({"TP53"}, bg)}
    assert res["DNA damage and repair"]["genes_in_pathway"] == 3


def test_tiny_pathways_are_skipped_not_reported():
    bg = {"TP53"} | {f"G{i}" for i in range(100)}
    res = {r["pathway"]: r for r in enrichment({"TP53"}, bg)}
    assert res["DNA damage and repair"]["skipped"] is True


def test_hit_genes_are_reported_for_auditability():
    bg = set(PATHWAYS["COX / prostaglandin"]) | {f"G{i}" for i in range(500)}
    res = {r["pathway"]: r for r in enrichment({"PTGS2", "PTGES"}, bg)}
    assert set(res["COX / prostaglandin"]["hit_genes"]) == {"PTGS2", "PTGES"}


# ------------------------------------------------------------------ BH properties

def test_bh_matches_a_reference_implementation_across_sizes():
    """Agreement with scipy's false_discovery_control, which is the published algorithm.

    The hand-rolled implementation in src/molecular/differential.py decides every FDR in
    the molecular chapter, including the nulls that H5 rests on, so it is checked against
    an independent implementation rather than against itself.
    """
    from scipy.stats import false_discovery_control
    rng = np.random.default_rng(20260930)
    for n in (1, 2, 10, 100, 5000):
        p = rng.uniform(0, 1, n)
        assert np.allclose(benjamini_hochberg(p), false_discovery_control(p, method="bh")), n


def test_bh_is_monotone_bounded_and_never_below_the_raw_p_value():
    """The three properties that make a q-value usable, on random and adversarial input."""
    rng = np.random.default_rng(7)
    cases = [rng.uniform(0, 1, 500), np.full(50, 0.5), np.linspace(0, 1, 101),
             np.array([0.0, 1.0]), rng.beta(0.2, 5, 400)]
    for p in cases:
        q = benjamini_hochberg(p)
        assert np.all(q >= p - 1e-12), "a q-value below its own p-value"
        assert np.all(q <= 1.0), "a q-value above 1"
        order = np.argsort(p)
        assert np.all(np.diff(q[order]) >= -1e-12), "not monotone in p"


def test_bh_is_invariant_to_input_order():
    """Probe order comes out of a dict, so the result must not depend on it."""
    rng = np.random.default_rng(99)
    p = rng.uniform(0, 1, 300)
    shuffle = rng.permutation(300)
    direct = benjamini_hochberg(p)
    reordered = benjamini_hochberg(p[shuffle])
    assert np.allclose(direct[shuffle], reordered)


def test_bh_excludes_nan_from_the_test_count():
    """A probe that could not be tested must not inflate n and deflate everyone's q."""
    p = np.array([0.001, 0.5, 0.9])
    with_nans = np.array([0.001, np.nan, 0.5, np.nan, 0.9])
    got = benjamini_hochberg(with_nans)
    assert np.isnan(got[[1, 3]]).all()
    assert np.allclose(got[[0, 2, 4]], benjamini_hochberg(p))

