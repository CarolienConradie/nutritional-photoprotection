"""Does the design gradient survive dropping any one trial?

The design gradient is this project's most load-bearing descriptive finding: reported MED
gain shrinks as design improves (+70.7% single-arm, +15.3% controlled active arms, -1.5%
control arms), and the README says it "survived every addition of new data". That claim was
never tested against *removal*. With 15 arms from 10 trials, one influential trial could be
carrying it.

This is a leave-one-trial-out check on the stratum medians, not a leave-one-out
meta-analysis. There is no pooled estimate here to perturb -- the project deliberately does
not compute one (see scripts/run_phase4_synthesis.py, "Why this is not a pooled
meta-analysis"), because blending uncontrolled before/after changes would present
regression to the mean as a treatment effect. Dropping a trial and recomputing three
descriptive medians asks a question the data can actually answer: is the ordering an
artefact of one study?

Leaving a trial out is done by trial family, never by publication: companion papers
describe one experiment, so dropping a paper would leave its own arms behind.
"""
from __future__ import annotations

import itertools
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: The three design strata, in the order the gradient is expected to descend.
SINGLE_ARM = "single-arm / uncontrolled"
ACTIVE_ARM = "active arm of a controlled trial"
CONTROL_ARM = "control arm of a controlled trial"
STRATA = (SINGLE_ARM, ACTIVE_ARM, CONTROL_ARM)


def design_stratum(arm_role: str) -> str:
    """Map an arm role to its design stratum.

    Mirrors the cascade in scripts/run_phase4_synthesis.py exactly: a single-arm baseline
    is uncontrolled, an active intervention inside a controlled trial is the active arm,
    and everything else -- placebo_control and active_comparator -- is a control arm.
    """
    if arm_role == "single_arm_baseline":
        return SINGLE_ARM
    if arm_role == "active_intervention":
        return ACTIVE_ARM
    return CONTROL_ARM


def median(values: Sequence[float]) -> float | None:
    """The same median the synthesis reports: mean of the middle two when even."""
    if not values:
        return None
    s = sorted(values)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


@dataclass(frozen=True)
class Stratum:
    name: str
    n_arms: int
    median: float | None

    @property
    def present(self) -> bool:
        return self.n_arms > 0


@dataclass(frozen=True)
class Gradient:
    """The three stratum medians computed over some set of arms."""

    strata: tuple[Stratum, ...]
    n_arms: int
    n_trials: int

    def by_name(self, name: str) -> Stratum:
        return next(s for s in self.strata if s.name == name)

    @property
    def complete(self) -> bool:
        """Every stratum still has at least one arm to take a median of."""
        return all(s.present for s in self.strata)

    @property
    def is_monotonic(self) -> bool:
        """Medians strictly descending across the three strata.

        Undefined rather than True when a stratum is empty: a gradient over two strata is
        not evidence about a three-stratum ordering, so an incomplete gradient is reported
        as such instead of counted as a survival.
        """
        if not self.complete:
            return False
        medians = [s.median for s in self.strata]
        return all(a > b for a, b in itertools.pairwise(medians)
                   if a is not None and b is not None)


def gradient(arms: Sequence[Mapping[str, Any]]) -> Gradient:
    """Stratum medians over `arms`, each a row of phase4_effects.json's `uncontrolled`."""
    buckets: dict[str, list[float]] = {name: [] for name in STRATA}
    for arm in arms:
        buckets[design_stratum(str(arm["arm_role"]))].append(float(arm["effect"]["value"]))
    return Gradient(
        strata=tuple(Stratum(name=name, n_arms=len(vals), median=median(vals))
                     for name, vals in ((n, buckets[n]) for n in STRATA)),
        n_arms=len(arms),
        n_trials=len({arm["family_key"] for arm in arms}),
    )


@dataclass(frozen=True)
class LeaveOneOut:
    """The gradient with one trial family removed."""

    dropped: str
    dropped_arms: int
    gradient: Gradient

    @property
    def survives(self) -> bool:
        return self.gradient.is_monotonic


def trials(arms: Sequence[Mapping[str, Any]]) -> list[str]:
    return sorted({str(arm["family_key"]) for arm in arms})


def leave_one_trial_out(arms: Sequence[Mapping[str, Any]]) -> list[LeaveOneOut]:
    """Recompute the gradient once per trial family, dropping that family's arms."""
    out = []
    for family in trials(arms):
        kept = [a for a in arms if a["family_key"] != family]
        out.append(LeaveOneOut(dropped=family,
                               dropped_arms=len(arms) - len(kept),
                               gradient=gradient(kept)))
    return out


@dataclass(frozen=True)
class Robustness:
    full: Gradient
    runs: tuple[LeaveOneOut, ...]

    @property
    def survived(self) -> list[LeaveOneOut]:
        return [r for r in self.runs if r.survives]

    @property
    def broke(self) -> list[LeaveOneOut]:
        return [r for r in self.runs if not r.survives]

    @property
    def incomplete(self) -> list[LeaveOneOut]:
        """Runs where dropping the trial emptied a stratum, so the test cannot be applied."""
        return [r for r in self.runs if not r.gradient.complete]

    @property
    def influential(self) -> list[LeaveOneOut]:
        """Runs that broke the ordering while still having all three strata populated.

        These are the ones that would falsify the finding; an incomplete run only shows the
        corpus is too small to ask.
        """
        return [r for r in self.runs if r.gradient.complete and not r.survives]

    @property
    def holds_everywhere(self) -> bool:
        return not self.influential


def assess(arms: Sequence[Mapping[str, Any]]) -> Robustness:
    return Robustness(full=gradient(arms), runs=tuple(leave_one_trial_out(arms)))


def to_json(r: Robustness) -> dict[str, Any]:
    """Serialise for the API and the dashboard."""

    def g(x: Gradient) -> dict[str, Any]:
        return {
            "n_arms": x.n_arms,
            "n_trials": x.n_trials,
            "complete": x.complete,
            "is_monotonic": x.is_monotonic,
            "strata": [{"name": s.name, "n_arms": s.n_arms, "median": s.median}
                       for s in x.strata],
        }

    return {
        "full": g(r.full),
        "holds_everywhere": r.holds_everywhere,
        "n_trials_tested": len(r.runs),
        "n_survived": len(r.survived),
        "n_influential": len(r.influential),
        "n_incomplete": len(r.incomplete),
        "runs": [{"dropped": run.dropped, "dropped_arms": run.dropped_arms,
                  "survives": run.survives, "gradient": g(run.gradient)}
                 for run in r.runs],
        "method": ("leave-one-trial-out on the three design-stratum medians; dropped by "
                   "trial family so companion papers cannot leave their own arms behind. "
                   "Not a leave-one-out meta-analysis: no pooled estimate is computed."),
    }
