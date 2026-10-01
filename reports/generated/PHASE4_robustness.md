# Design-gradient robustness — leave one trial out

*Generated 2026-10-01 by `scripts/run_phase4_robustness.py` from `reports/generated/phase4_effects.json`. Do not edit by hand.*

The design gradient is the most quoted finding in this project: reported MED gain
shrinks as study design improves. It was known to survive every *addition* of new
data. This asks the opposite question — does it survive **removal**? With 15 arms from 10 trials, one influential trial could be
carrying the whole ordering.

## The gradient as published

| design stratum | arms | median MED change |
|---|---|---|
| single-arm / uncontrolled | 3 | **+70.7%** |
| active arm of a controlled trial | 8 | **+15.3%** |
| control arm of a controlled trial | 4 | **-1.5%** |

Strictly descending: **yes**.

## Dropping each trial in turn

Dropped by **trial family**, never by publication — companion papers describe one
experiment, so dropping a paper would leave its own arms behind.

| trial dropped | arms lost | single-arm | active arm | control arm | ordering |
|---|---|---|---|---|---|
| `almond_2021` | 2 | +70.7% (3) | +13.3% (7) | -4.4% (3) | holds |
| `astaxanthin_2018` | 1 | +70.7% (3) | +17.3% (7) | -1.5% (4) | holds |
| `greentea_2015` | 2 | +70.7% (3) | +17.3% (7) | +1.4% (3) | holds |
| `melon_2018` | 1 | +70.7% (3) | +13.3% (7) | -1.5% (4) | holds |
| `polypodium_2013` | 1 | +94.1% (2) | +15.3% (8) | -1.5% (4) | holds |
| `pomegranate_2019` | 3 | +70.7% (3) | +17.6% (6) | +1.4% (3) | holds |
| `redorange_2025` | 2 | +70.7% (3) | +13.3% (7) | -4.4% (3) | holds |
| `rhodes_1994` | 1 | +50.3% (2) | +15.3% (8) | -1.5% (4) | holds |
| `rhodes_1995` | 1 | +73.6% (2) | +15.3% (8) | -1.5% (4) | holds |
| `rhodes_2003` | 1 | +70.7% (3) | +13.3% (7) | -1.5% (4) | holds |

## Result

**The ordering holds in all 10 runs.** No single trial carries it, and
no run emptied a stratum, so the test applied in every case.

**The direction is robust; the magnitude is not.** Across the runs the single-arm
median ranges from +50.3% to +94.1%, because that
stratum holds only 3 arms. The ordering is the finding;
the individual percentages should not be quoted as stable estimates.

## What this is not

Not a leave-one-out meta-analysis. There is no pooled estimate here to perturb: the
synthesis deliberately does not compute one, because blending uncontrolled
before/after changes would present regression to the mean, seasonal variation and
repeated-phototest adaptation as a treatment effect. See `PHASE4_synthesis.md`,
"Why this is not a pooled meta-analysis". Recomputing three descriptive medians asks
a question this evidence can answer.

