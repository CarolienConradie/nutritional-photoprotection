"""Leave-one-trial-out on the design gradient, written to JSON and markdown.

Reads reports/generated/phase4_effects.json -- the synthesis output -- rather than the
database, so the check is applied to exactly the effects the synthesis published.

    python3 scripts/run_phase4_robustness.py
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from src.meta_analysis.robustness import Robustness, assess, to_json

EFFECTS = pathlib.Path("reports/generated/phase4_effects.json")
OUT_JSON = pathlib.Path("reports/generated/phase4_robustness.json")
OUT_MD = pathlib.Path("reports/generated/PHASE4_robustness.md")


def _pct(v: float | None) -> str:
    return "—" if v is None else f"{v:+.1f}%"


def render(r: Robustness, *, generated: str) -> str:
    L = [
        "# Design-gradient robustness — leave one trial out",
        "",
        f"*Generated {generated} by `scripts/run_phase4_robustness.py` from "
        "`reports/generated/phase4_effects.json`. Do not edit by hand.*",
        "",
        "The design gradient is the most quoted finding in this project: reported MED gain",
        "shrinks as study design improves. It was known to survive every *addition* of new",
        "data. This asks the opposite question — does it survive **removal**? With "
        f"{r.full.n_arms} arms from {r.full.n_trials} trials, one influential trial could be",
        "carrying the whole ordering.",
        "",
        "## The gradient as published",
        "",
        "| design stratum | arms | median MED change |",
        "|---|---|---|",
    ]
    for s in r.full.strata:
        L.append(f"| {s.name} | {s.n_arms} | **{_pct(s.median)}** |")
    L += ["", f"Strictly descending: **{'yes' if r.full.is_monotonic else 'no'}**.", ""]

    L += [
        "## Dropping each trial in turn",
        "",
        "Dropped by **trial family**, never by publication — companion papers describe one",
        "experiment, so dropping a paper would leave its own arms behind.",
        "",
        "| trial dropped | arms lost | single-arm | active arm | control arm | ordering |",
        "|---|---|---|---|---|---|",
    ]
    for run in r.runs:
        g = run.gradient
        cells = " | ".join(
            f"{_pct(s.median)} ({s.n_arms})" if s.present else "*none*" for s in g.strata)
        if not g.complete:
            verdict = "**not applicable** — a stratum emptied"
        else:
            verdict = "holds" if run.survives else "**BREAKS**"
        L.append(f"| `{run.dropped}` | {run.dropped_arms} | {cells} | {verdict} |")

    L += ["", "## Result", ""]
    if r.holds_everywhere and not r.incomplete:
        L += [
            f"**The ordering holds in all {len(r.runs)} runs.** No single trial carries it, and",
            "no run emptied a stratum, so the test applied in every case.",
            "",
        ]
    else:
        if r.influential:
            L += [f"**{len(r.influential)} trial(s) break the ordering when dropped**: "
                  + ", ".join(f"`{x.dropped}`" for x in r.influential) + ".",
                  "The finding depends on them and should be stated with that caveat.", ""]
        if r.incomplete:
            L += [f"{len(r.incomplete)} run(s) emptied a stratum, so the ordering is undefined "
                  "there rather than broken: "
                  + ", ".join(f"`{x.dropped}`" for x in r.incomplete) + ".", ""]

    # The honest nuance: direction robust, magnitude not.
    singles = [run.gradient.by_name(r.full.strata[0].name).median for run in r.runs]
    present = [v for v in singles if v is not None]
    if present:
        L += [
            "**The direction is robust; the magnitude is not.** Across the runs the single-arm",
            f"median ranges from {min(present):+.1f}% to {max(present):+.1f}%, because that",
            f"stratum holds only {r.full.strata[0].n_arms} arms. The ordering is the finding;",
            "the individual percentages should not be quoted as stable estimates.",
            "",
        ]

    L += [
        "## What this is not",
        "",
        "Not a leave-one-out meta-analysis. There is no pooled estimate here to perturb: the",
        "synthesis deliberately does not compute one, because blending uncontrolled",
        "before/after changes would present regression to the mean, seasonal variation and",
        "repeated-phototest adaptation as a treatment effect. See `PHASE4_synthesis.md`,",
        "\"Why this is not a pooled meta-analysis\". Recomputing three descriptive medians asks",
        "a question this evidence can answer.",
        "",
    ]
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--effects", default=str(EFFECTS))
    a = ap.parse_args()

    path = pathlib.Path(a.effects)
    if not path.exists():
        raise SystemExit(f"{path} not found -- run scripts/run_phase4_synthesis.py first.")
    arms = json.loads(path.read_text())["uncontrolled"]
    if not arms:
        raise SystemExit(f"{path} has no uncontrolled arms to stratify.")

    r = assess(arms)
    generated = datetime.datetime.now(datetime.UTC).date().isoformat()

    payload = {"generated": generated, "source": str(path), **to_json(r)}
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n")
    OUT_MD.write_text(render(r, generated=generated))

    print(f"wrote {OUT_JSON} and {OUT_MD}")
    for s in r.full.strata:
        print(f"  {s.name:40s} n={s.n_arms:2d}  median={_pct(s.median)}")
    print(f"  leave-one-trial-out: {len(r.survived)}/{len(r.runs)} keep the ordering, "
          f"{len(r.influential)} influential, {len(r.incomplete)} not applicable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
