"""Effect-size formulae, checked against hand-computed values.

A silent arithmetic error here would propagate into every conclusion the project makes, so
each formula is verified against a worked example rather than against itself.
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import pytest

from src.meta_analysis.effect_sizes import (
    InsufficientData,
    hedges_g,
    iqr_to_sd,
    mean_difference,
    ratio_of_means,
    sem_to_sd,
    summarise,
    within_arm_percent_change,
)

# Worked example used throughout: two balanced arms, equal SD.
#   arm 1: mean 10, SD 2, n 20      arm 2: mean 8, SD 2, n 20
A = {"m1": 10.0, "sd1": 2.0, "n1": 20, "m2": 8.0, "sd2": 2.0, "n2": 20}


def test_mean_difference_matches_hand_calculation():
    e = mean_difference(**A)
    assert e.value == pytest.approx(2.0)
    # SE = sqrt(4/20 + 4/20) = sqrt(0.4)
    assert e.standard_error == pytest.approx(math.sqrt(0.4), rel=1e-9)
    assert e.ci_low == pytest.approx(2.0 - 1.96 * math.sqrt(0.4), rel=1e-6)
    assert e.ci_high == pytest.approx(2.0 + 1.96 * math.sqrt(0.4), rel=1e-6)
    assert e.variance == pytest.approx(0.4, rel=1e-9)


def test_hedges_g_matches_hand_calculation():
    e = hedges_g(**A)
    # s_pooled = 2, so d = 1.0; J = 1 - 3/(4*40-9) = 1 - 3/151
    j = 1 - 3 / 151
    assert e.value == pytest.approx(j, rel=1e-9)
    se_d = math.sqrt(40 / 400 + 1.0 ** 2 / (2 * 40))
    assert e.standard_error == pytest.approx(j * se_d, rel=1e-9)
    assert e.assumptions["hedges_correction_j"] == pytest.approx(j, abs=1e-5)


def test_hedges_correction_shrinks_toward_one_as_n_grows():
    small = hedges_g(m1=10, sd1=2, n1=5, m2=8, sd2=2, n2=5)
    large = hedges_g(m1=10, sd1=2, n1=500, m2=8, sd2=2, n2=500)
    assert small.assumptions["hedges_correction_j"] < large.assumptions["hedges_correction_j"]
    assert large.assumptions["hedges_correction_j"] == pytest.approx(1.0, abs=1e-3)
    # correction always biases the estimate downward in magnitude
    assert abs(small.value) < 1.0


def test_ratio_of_means_matches_hand_calculation():
    e = ratio_of_means(**A)
    assert e.value == pytest.approx(math.log(1.25), rel=1e-9)
    se = math.sqrt(4 / (20 * 100) + 4 / (20 * 64))
    assert e.standard_error == pytest.approx(se, rel=1e-9)
    assert math.exp(e.value) == pytest.approx(1.25, rel=1e-9)


def test_effects_agree_in_direction():
    """All three measures must agree that arm 1 exceeds arm 2."""
    assert mean_difference(**A).value > 0
    assert hedges_g(**A).value > 0
    assert ratio_of_means(**A).value > 0


def test_no_difference_gives_zero_effect():
    B = {"m1": 8.0, "sd1": 2.0, "n1": 20, "m2": 8.0, "sd2": 2.0, "n2": 20}
    assert mean_difference(**B).value == pytest.approx(0.0)
    assert hedges_g(**B).value == pytest.approx(0.0)
    assert ratio_of_means(**B).value == pytest.approx(0.0)


# ------------------------------------------------------------------ dispersion conversion

def test_sem_to_sd_is_exact():
    assert sem_to_sd(2.0, 25) == pytest.approx(10.0)
    assert sem_to_sd(3.7, 13) == pytest.approx(3.7 * math.sqrt(13))


def test_sem_to_sd_rejects_bad_n():
    with pytest.raises(InsufficientData):
        sem_to_sd(2.0, 0)


def test_iqr_to_sd_uses_wan_approximation():
    assert iqr_to_sd(20, 28) == pytest.approx(8 / 1.35, rel=1e-9)


def test_iqr_to_sd_rejects_inverted_range():
    with pytest.raises(InsufficientData):
        iqr_to_sd(28, 20)


def test_approximation_flag_propagates():
    e = hedges_g(**A, assumptions={"sd_approximated": True})
    assert e.depends_on_approximation is True
    assert hedges_g(**A).depends_on_approximation is False


# ------------------------------------------------------------------ refusal to guess

@pytest.mark.parametrize("missing", ["m1", "sd1", "n1", "m2", "sd2", "n2"])
def test_between_arm_effects_refuse_missing_inputs(missing):
    for fn in (mean_difference, hedges_g, ratio_of_means):
        args = dict(A, **{missing: None})
        with pytest.raises(InsufficientData):
            fn(**args)


def test_ratio_of_means_refuses_nonpositive_mean():
    with pytest.raises(InsufficientData):
        ratio_of_means(m1=0.0, sd1=1, n1=10, m2=8, sd2=2, n2=10)


def test_zero_pooled_sd_is_refused():
    with pytest.raises(InsufficientData):
        hedges_g(m1=10, sd1=0, n1=10, m2=8, sd2=0, n2=10)


def test_negative_sd_is_refused():
    with pytest.raises(InsufficientData):
        mean_difference(m1=10, sd1=-2, n1=10, m2=8, sd2=2, n2=10)


@pytest.mark.parametrize("n1,n2", [(2, 1), (1, 2)])
def test_hedges_g_refuses_the_degenerate_total_of_three(n1, n2):
    """At n1+n2 == 3 the correction factor J = 1 - 3/(4*3-9) is exactly zero.

    Computing g anyway multiplies a real difference by zero and reports g = 0.0 with
    SE = 0.0 and a CI of (0.0, 0.0) -- a fabricated certainty of no effect, which is
    the single worst answer this module could give. It must refuse instead.
    """
    with pytest.raises(InsufficientData):
        hedges_g(m1=50, sd1=10, n1=n1, m2=30, sd2=10, n2=n2)


def test_hedges_correction_is_always_strictly_positive():
    """No accepted input may produce J <= 0, whatever the arm sizes."""
    for n1 in range(1, 12):
        for n2 in range(1, 12):
            try:
                e = hedges_g(m1=50, sd1=10, n1=n1, m2=30, sd2=10, n2=n2)
            except InsufficientData:
                continue
            j = e.assumptions["hedges_correction_j"]
            assert j > 0, f"J={j} for n1={n1}, n2={n2}"
            assert e.standard_error > 0, f"SE={e.standard_error} for n1={n1}, n2={n2}"


# ------------------------------------------------------------------ uncontrolled description

def test_within_arm_change_has_no_standard_error():
    """The variance of a paired change needs the pre/post correlation, which is unreported."""
    e = within_arm_percent_change(36.0, 49.0, n=21)
    assert e.value == pytest.approx((49 - 36) / 36 * 100)
    assert e.standard_error is None
    assert e.ci_low is None and e.ci_high is None
    assert e.uncontrolled is True
    assert "pre/post correlation not reported" in e.assumptions["no_standard_error_reason"]


def test_within_arm_change_is_never_confused_with_a_controlled_effect():
    controlled = hedges_g(**A)
    uncontrolled = within_arm_percent_change(36.0, 49.0)
    assert controlled.uncontrolled is False
    assert uncontrolled.uncontrolled is True
    assert uncontrolled.measure == "percent_change"


def test_within_arm_change_refuses_zero_baseline():
    with pytest.raises(InsufficientData):
        within_arm_percent_change(0.0, 49.0)


def test_rhodes_1994_percent_change_is_reproduced():
    """18.9 -> 41.1 mJ/cm2 is +117.5%, the largest uncontrolled effect in the dataset."""
    e = within_arm_percent_change(18.9, 41.1)
    assert e.value == pytest.approx(117.46, abs=0.01)
    assert e.standard_error is None


# ------------------------------------------------------------------ stratum summary

def test_summarise_reports_median_and_range_not_a_pooled_estimate():
    effects = [within_arm_percent_change(10, 12), within_arm_percent_change(10, 11),
               within_arm_percent_change(10, 15)]
    s = summarise(effects)
    assert s["n_effects"] == 3
    assert s["median"] == pytest.approx(20.0)
    assert s["min"] == pytest.approx(10.0)
    assert s["max"] == pytest.approx(50.0)
    assert "pooled" not in s and "weighted" not in s


def test_summarise_counts_approximation_dependent_effects():
    e1 = hedges_g(**A, assumptions={"sd_approximated": True})
    e2 = hedges_g(**A)
    assert summarise([e1, e2])["n_approximated"] == 1


def test_summarise_handles_empty_stratum():
    assert summarise([])["n_effects"] == 0


def test_summarise_median_contract_matches_the_dashboard():
    """Even counts average the two middle values.

    frontend/src/lib/stats.ts reimplements this median in TypeScript, because the dashboard
    restates the design-gradient figures, and its docstring says it "must agree with
    summarise() in src/meta_analysis/effect_sizes.py, which averages the two middle values
    for an even count". That is the behaviour pinned here. The cross-language agreement
    itself is not automated -- if this contract ever changes, stats.ts has to change with it.
    """
    def med(values):
        return summarise([within_arm_percent_change(100.0, 100.0 + v) for v in values])["median"]

    assert med([1.0]) == pytest.approx(1.0)
    assert med([1.0, 3.0]) == pytest.approx(2.0)          # even: mean of the middle pair
    assert med([1.0, 2.0, 3.0]) == pytest.approx(2.0)     # odd: the middle value
    assert med([3.0, 1.0, 2.0, 4.0]) == pytest.approx(2.5)
    assert med([-5.0, 5.0]) == pytest.approx(0.0)

