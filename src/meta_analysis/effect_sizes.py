"""Effect-size computation for the NPI synthesis.

Design rules, in priority order:

1. Nothing is computed that the data cannot support. Every function returns an
   ``EffectSize`` carrying an explicit ``assumptions`` dict, and refuses rather than guesses
   when an input is missing.
2. Dispersion conversions (SEM -> SD, IQR -> SD) are approximations and are recorded as such,
   so a sensitivity analysis can drop every estimate that depended on one.
3. Within-arm (pre/post) changes are NOT effect sizes in the meta-analytic sense. They are
   computed for description only and are labelled ``uncontrolled=True``. The standard error of
   a paired change cannot be derived without the pre/post correlation, which none of these
   papers report; we therefore do not fabricate one.

Formulae follow Higgins et al., Cochrane Handbook v6.4, sections 6.5 and 10.5.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

PIPELINE_VERSION = "npi-effects-1.0"


@dataclass(frozen=True)
class EffectSize:
    measure: Literal["mean_difference", "standardised_mean_difference", "hedges_g",
                     "ratio_of_means", "percent_change"]
    value: float
    standard_error: float | None
    ci_low: float | None
    ci_high: float | None
    n_comparison: int | None
    n_reference: int | None
    method: str
    assumptions: dict = field(default_factory=dict)
    uncontrolled: bool = False

    @property
    def variance(self) -> float | None:
        return None if self.standard_error is None else self.standard_error ** 2

    @property
    def depends_on_approximation(self) -> bool:
        return any(k.endswith("_approximated") and v for k, v in self.assumptions.items())


class InsufficientData(ValueError):
    """Raised when an effect size cannot be computed without inventing an input."""


# --------------------------------------------------------------------- dispersion conversion

def sem_to_sd(sem: float, n: int) -> float:
    """SD = SEM * sqrt(n). Exact, not an approximation."""
    if n is None or n < 1:
        raise InsufficientData("sem_to_sd requires n >= 1")
    if sem < 0:
        raise InsufficientData("SEM cannot be negative")
    return sem * math.sqrt(n)


def iqr_to_sd(q1: float, q3: float) -> float:
    """Approximate SD from an interquartile range: SD ~= IQR / 1.35.

    Wan et al. (2014). Assumes approximate normality; for a skewed distribution this
    understates the spread. Callers must record ``sd_approximated=True``.
    """
    if q3 < q1:
        raise InsufficientData(f"q3 ({q3}) is below q1 ({q1})")
    return (q3 - q1) / 1.35


def _z(level: float = 0.95) -> float:
    return {0.90: 1.6449, 0.95: 1.9600, 0.99: 2.5758}[level]


def _ci(value: float, se: float | None, level: float = 0.95):
    if se is None:
        return None, None
    z = _z(level)
    return value - z * se, value + z * se


# --------------------------------------------------------------------- between-arm effects

def mean_difference(m1, sd1, n1, m2, sd2, n2, assumptions=None) -> EffectSize:
    """Mean difference between an active arm (1) and a comparator arm (2).

    Appropriate when both arms measured the outcome on the same scale with the same
    instrument -- which for MED means the same UV source and the same erythema scoring method.
    """
    for name, v in (("m1", m1), ("sd1", sd1), ("n1", n1), ("m2", m2), ("sd2", sd2), ("n2", n2)):
        if v is None:
            raise InsufficientData(f"mean_difference requires {name}")
    if n1 < 1 or n2 < 1:
        raise InsufficientData("both arms need n >= 1")
    if sd1 < 0 or sd2 < 0:
        raise InsufficientData("standard deviations cannot be negative")
    md = m1 - m2
    se = math.sqrt(sd1 ** 2 / n1 + sd2 ** 2 / n2)
    lo, hi = _ci(md, se)
    return EffectSize("mean_difference", md, se, lo, hi, n1, n2,
                      "md_independent_groups_v1", dict(assumptions or {}))


def hedges_g(m1, sd1, n1, m2, sd2, n2, assumptions=None) -> EffectSize:
    """Standardised mean difference with Hedges' small-sample correction.

    Necessary here because MED is reported in mJ/cm2, J/cm2 and (elsewhere) as exposure time
    under different lamps; the raw scales are not comparable across trials.
    """
    for name, v in (("m1", m1), ("sd1", sd1), ("n1", n1), ("m2", m2), ("sd2", sd2), ("n2", n2)):
        if v is None:
            raise InsufficientData(f"hedges_g requires {name}")
    # n1 + n2 must be at least 4, not 3: at exactly 3 the correction factor below is
    # J = 1 - 3/(4*3 - 9) = 0, which would multiply a real difference by zero and report
    # g = 0.0 with SE = 0.0 and a zero-width CI -- a manufactured certainty of no effect.
    if n1 + n2 < 4:
        raise InsufficientData("Hedges' g needs n1 + n2 >= 4 (J is zero at 3)")
    df = n1 + n2 - 2
    s_pooled = math.sqrt(((n1 - 1) * sd1 ** 2 + (n2 - 1) * sd2 ** 2) / df)
    if s_pooled == 0:
        raise InsufficientData("pooled SD is zero; SMD undefined")
    d = (m1 - m2) / s_pooled
    j = 1 - 3 / (4 * (n1 + n2) - 9)
    g = j * d
    se_d = math.sqrt((n1 + n2) / (n1 * n2) + d ** 2 / (2 * (n1 + n2)))
    se_g = j * se_d
    lo, hi = _ci(g, se_g)
    return EffectSize("hedges_g", g, se_g, lo, hi, n1, n2, "hedges_g_v1",
                      {**(assumptions or {}), "hedges_correction_j": round(j, 5)})


def ratio_of_means(m1, sd1, n1, m2, sd2, n2, assumptions=None) -> EffectSize:
    """Log ratio of means -- scale-free and natural for a threshold like MED.

    Returns the estimate on the LOG scale; exponentiate for a ratio.
    """
    for name, v in (("m1", m1), ("sd1", sd1), ("n1", n1), ("m2", m2), ("sd2", sd2), ("n2", n2)):
        if v is None:
            raise InsufficientData(f"ratio_of_means requires {name}")
    if m1 <= 0 or m2 <= 0:
        raise InsufficientData("ratio of means requires strictly positive means")
    log_rom = math.log(m1 / m2)
    se = math.sqrt(sd1 ** 2 / (n1 * m1 ** 2) + sd2 ** 2 / (n2 * m2 ** 2))
    lo, hi = _ci(log_rom, se)
    return EffectSize("ratio_of_means", log_rom, se, lo, hi, n1, n2, "log_rom_v1",
                      dict(assumptions or {}))


# --------------------------------------------------------------------- within-arm description

def within_arm_percent_change(baseline, post, n=None, assumptions=None) -> EffectSize:
    """Percent change from baseline within a single arm. DESCRIPTIVE ONLY.

    Marked ``uncontrolled=True`` and given no standard error: the variance of a paired change
    requires the pre/post correlation, which is not reported in any trial in this dataset.
    Imputing a correlation to manufacture a confidence interval would be exactly the kind of
    unearned precision this project exists to avoid.
    """
    if baseline is None or post is None:
        raise InsufficientData("within_arm_percent_change requires baseline and post values")
    if baseline == 0:
        raise InsufficientData("baseline of zero; percent change undefined")
    pct = (post - baseline) / baseline * 100.0
    return EffectSize("percent_change", pct, None, None, None, n, None,
                      "within_arm_percent_change_v1",
                      {**(assumptions or {}),
                       "no_standard_error_reason": "pre/post correlation not reported",
                       "uncontrolled_design": True},
                      uncontrolled=True)


def summarise(effects: list[EffectSize]) -> dict:
    """Descriptive summary of a stratum. Deliberately NOT a pooled meta-analytic estimate."""
    vals = [e.value for e in effects]
    if not vals:
        return {"n_effects": 0}
    vals_sorted = sorted(vals)
    mid = len(vals_sorted) // 2
    median = (vals_sorted[mid] if len(vals_sorted) % 2
              else (vals_sorted[mid - 1] + vals_sorted[mid]) / 2)
    return {"n_effects": len(vals), "median": median,
            "min": min(vals), "max": max(vals),
            "n_approximated": sum(1 for e in effects if e.depends_on_approximation)}
