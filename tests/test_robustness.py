"""Leave-one-trial-out on the design gradient.

The gradient is the project's most quoted finding, so the risk is a check that always says
"holds". These tests build gradients that must break, strata that must empty, and an
ordering that must be judged undefined rather than true.
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.meta_analysis.robustness import (
    ACTIVE_ARM,
    CONTROL_ARM,
    SINGLE_ARM,
    STRATA,
    assess,
    design_stratum,
    gradient,
    leave_one_trial_out,
    median,
    to_json,
    trials,
)

REPORT = pathlib.Path(__file__).resolve().parents[1] / "reports/generated/phase4_effects.json"


def arm(family: str, role: str, value: float, key: str = "a"):
    return {"family_key": family, "arm_key": key, "arm_role": role,
            "effect": {"value": value, "measure": "percent_change"}}


# ------------------------------------------------------------------------------ primitives

def test_median_matches_the_synthesis_definition():
    assert median([1, 2, 3]) == 2
    assert median([1, 2, 3, 4]) == 2.5          # mean of the middle two
    assert median([5]) == 5
    assert median([]) is None


def test_design_stratum_mirrors_the_synthesis_cascade():
    assert design_stratum("single_arm_baseline") == SINGLE_ARM
    assert design_stratum("active_intervention") == ACTIVE_ARM
    # Everything else is a control arm, including an active comparator.
    assert design_stratum("placebo_control") == CONTROL_ARM
    assert design_stratum("active_comparator") == CONTROL_ARM
    assert design_stratum("something_new") == CONTROL_ARM


def test_strata_are_declared_in_descending_order():
    assert STRATA == (SINGLE_ARM, ACTIVE_ARM, CONTROL_ARM)


# -------------------------------------------------------------------------------- gradients

def test_gradient_counts_arms_and_trials():
    g = gradient([arm("t1", "single_arm_baseline", 70),
                  arm("t1", "active_intervention", 15),
                  arm("t2", "placebo_control", -1)])
    assert g.n_arms == 3
    assert g.n_trials == 2
    assert g.by_name(SINGLE_ARM).median == 70
    assert g.complete and g.is_monotonic


def test_a_descending_gradient_is_monotonic_and_a_scrambled_one_is_not():
    rising = gradient([arm("t1", "single_arm_baseline", -1),
                       arm("t1", "active_intervention", 15),
                       arm("t2", "placebo_control", 70)])
    assert rising.complete
    assert not rising.is_monotonic


def test_equal_medians_do_not_count_as_a_gradient():
    """Strictly descending: a flat ordering is not the finding being claimed."""
    flat = gradient([arm("t1", "single_arm_baseline", 10),
                     arm("t1", "active_intervention", 10),
                     arm("t2", "placebo_control", 10)])
    assert not flat.is_monotonic


def test_an_empty_stratum_makes_the_ordering_undefined_not_true():
    """Two strata cannot evidence a three-stratum ordering."""
    g = gradient([arm("t1", "active_intervention", 15), arm("t2", "placebo_control", -1)])
    assert g.by_name(SINGLE_ARM).n_arms == 0
    assert not g.complete
    assert not g.is_monotonic


def test_gradient_over_no_arms_is_empty_rather_than_an_error():
    g = gradient([])
    assert g.n_arms == 0 and g.n_trials == 0
    assert not g.complete and not g.is_monotonic


# --------------------------------------------------------------------------- leave-one-out

def test_leave_one_out_drops_by_trial_family_not_by_publication():
    """A companion paper must not leave its own experiment's arms behind."""
    arms = [arm("rhodes_2003", "single_arm_baseline", 70, "a"),
            arm("rhodes_2003", "active_intervention", 15, "b"),
            arm("other", "placebo_control", -1, "c")]
    runs = leave_one_trial_out(arms)
    assert [r.dropped for r in runs] == ["other", "rhodes_2003"]
    dropped = next(r for r in runs if r.dropped == "rhodes_2003")
    assert dropped.dropped_arms == 2
    assert dropped.gradient.n_arms == 1


def test_trials_are_the_distinct_sorted_families():
    assert trials([arm("b", "placebo_control", 1), arm("a", "placebo_control", 2),
                   arm("b", "active_intervention", 3)]) == ["a", "b"]


def test_an_influential_trial_is_reported_as_breaking_the_finding():
    """A gradient carried by one trial must be detected, not smoothed over."""
    arms = [
        arm("carrier", "single_arm_baseline", 200, "x"),
        arm("t1", "single_arm_baseline", 1, "y"),
        arm("t1", "active_intervention", 50, "z"),
        arm("t2", "placebo_control", 0, "w"),
    ]
    r = assess(arms)
    assert r.full.is_monotonic                 # holds with everything in
    broke = next(x for x in r.runs if x.dropped == "carrier")
    assert not broke.survives
    assert broke.gradient.complete             # all three strata still populated
    assert [x.dropped for x in r.influential] == ["carrier"]
    assert not r.holds_everywhere


def test_an_incomplete_run_is_separated_from_a_genuine_break():
    """Emptying a stratum shows the corpus is too small, not that the finding failed."""
    arms = [arm("only_single", "single_arm_baseline", 70, "x"),
            arm("t1", "active_intervention", 15, "y"),
            arm("t1", "placebo_control", -1, "z")]
    r = assess(arms)
    emptied = next(x for x in r.runs if x.dropped == "only_single")
    assert not emptied.gradient.complete
    assert not emptied.survives
    assert emptied in r.incomplete
    # Not counted as falsifying the finding.
    assert r.influential == []
    assert r.holds_everywhere


# -------------------------------------------------------------- against the real committed data

def test_the_real_gradient_reproduces_the_published_numbers():
    """The README quotes +70.7% / +15.3% / -1.5%. Those must come out of the data."""
    arms = json.loads(REPORT.read_text())["uncontrolled"]
    g = gradient(arms)
    assert (g.n_arms, g.n_trials) == (15, 10)
    assert [s.n_arms for s in g.strata] == [3, 8, 4]
    assert round(g.by_name(SINGLE_ARM).median, 1) == 70.7
    assert round(g.by_name(ACTIVE_ARM).median, 1) == 15.3
    assert round(g.by_name(CONTROL_ARM).median, 1) == -1.5
    assert g.is_monotonic


def test_the_real_gradient_survives_dropping_every_trial():
    """Measured: 10 of 10 leave-one-out runs keep the ordering, none empties a stratum.

    Pinned so that new evidence which breaks the gradient cannot land silently -- if this
    fails, the README's claim needs rewriting, not this test.
    """
    r = assess(json.loads(REPORT.read_text())["uncontrolled"])
    assert len(r.runs) == 10
    assert r.influential == []
    assert r.incomplete == []
    assert len(r.survived) == 10
    assert r.holds_everywhere


def test_to_json_is_serialisable_and_states_its_method():
    payload = to_json(assess(json.loads(REPORT.read_text())["uncontrolled"]))
    json.dumps(payload)                         # must not raise
    assert payload["holds_everywhere"] is True
    assert payload["n_trials_tested"] == 10
    assert len(payload["runs"]) == 10
    assert payload["full"]["strata"][0]["name"] == SINGLE_ARM
    # The method note must keep saying what this is not.
    assert "Not a leave-one-out meta-analysis" in payload["method"]
