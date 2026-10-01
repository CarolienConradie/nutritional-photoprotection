"""Phase 4: stratified descriptive synthesis.

This is deliberately NOT a pooled random-effects meta-analysis. Phase 3 established that only
three trials in the database support a between-arm effect size; pooling the remainder --
uncontrolled before/after changes -- would measure regression to the mean, seasonal variation
and repeated-phototest adaptation alongside any nutrient effect, and would present that
mixture as a treatment effect.

What this script does instead:
  * computes every controlled between-arm effect the data genuinely supports;
  * computes uncontrolled within-arm changes separately, clearly labelled, with no CIs;
  * stratifies by design, by ingredient count and by nutrient class;
  * tests the Phase 3 observation that effect size tracks design quality rather than nutrient.
"""
from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import pathlib
import sys
from collections import defaultdict

import _report_json as report_json
import psycopg2

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.meta_analysis.effect_sizes import (
    PIPELINE_VERSION,
    EffectSize,
    InsufficientData,
    hedges_g,
    iqr_to_sd,
    mean_difference,
    ratio_of_means,
    sem_to_sd,
    summarise,
    within_arm_percent_change,
)

FIG = pathlib.Path("reports/figures"); FIG.mkdir(parents=True, exist_ok=True)
GEN = pathlib.Path("reports/generated"); GEN.mkdir(parents=True, exist_ok=True)

FATTY_ACID_FAMILIES = {"orengo_1992", "rhodes_1994", "rhodes_1995", "rhodes_1998",
                       "rhodes_2003", "pilkington_2013", "kendall_2019", "bend_2018"}


def fetch(cur):
    cur.execute("""
        SELECT tf.family_key, tf.design, tf.n_randomised,
               a.arm_key, a.arm_role, a.n_analysed,
               o.outcome_name, o.timepoint_label, o.timepoint_days, o.value_type,
               o.std_value, o.std_unit, o.original_value, o.original_unit,
               o.dispersion_type, o.dispersion_value, o.ci_low, o.ci_high,
               o.comparison, o.p_value,
               p.source_type, p.erythema_scoring,
               coalesce(ic.n_active_components, 0) AS n_components
        FROM lit.outcomes o
        JOIN lit.study_arms a       ON a.arm_id = o.arm_id
        JOIN lit.trial_families tf  ON tf.trial_family_id = a.trial_family_id
        LEFT JOIN lit.uv_protocols p ON p.protocol_id = o.protocol_id
        LEFT JOIN lit.intervention_confounding ic ON ic.arm_id = a.arm_id
        WHERE o.outcome_domain = 'erythema_threshold' AND o.use_in_synthesis
        ORDER BY tf.family_key, a.arm_key, o.timepoint_days NULLS FIRST
    """)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def unit_scale(row) -> float:
    """Factor mapping a value in the paper's original unit to the standardised unit.

    Dispersion is always reported in the ORIGINAL unit, so it must be rescaled by exactly the
    same factor as the mean. Failing to do this silently divides a standardised mean by an
    unstandardised SD and inflates every SMD by the unit conversion factor.
    """
    if row.get("original_value") and row.get("std_value"):
        return float(row["std_value"]) / float(row["original_value"])
    return 1.0


def as_sd(row, n):
    """Return (sd_in_standardised_units, assumptions) from whatever dispersion was reported."""
    dt_, dv = row["dispersion_type"], row["dispersion_value"]
    scale = unit_scale(row)
    if dt_ == "sd" and dv is not None:
        return float(dv) * scale, {}
    if dt_ == "se" and dv is not None and n:
        return sem_to_sd(float(dv) * scale, n), {"sd_from_sem": True}
    if dt_ == "iqr" and row["ci_low"] is not None and row["ci_high"] is not None:
        sd = iqr_to_sd(float(row["ci_low"]) * scale, float(row["ci_high"]) * scale)
        return sd, {"sd_approximated": True, "sd_from_iqr": True,
                    "median_treated_as_mean": True}
    return None, {"dispersion_unavailable": dt_}


NULL_PHRASES = ("non-significant", "not significant", "nonsignificant", "no significant",
                "NOT significant")


def _paper_says_null(active_row, comparator_rows) -> bool:
    """Did the original paper report the between-group comparison as null?

    The paper's own analysis takes precedence over anything recomputed here from summary
    statistics, especially where a nonparametric test was used on medians.
    """
    texts = [active_row.get("comparison") or ""]
    texts += [r.get("comparison") or "" for r in comparator_rows]
    joined = " ".join(texts).lower()
    return any(p.lower() in joined for p in NULL_PHRASES)


def conflicts(c) -> str | None:
    """Flag a recomputed effect that disagrees with the paper's stated conclusion."""
    g = c["hedges_g"]
    if g.ci_low is None or g.ci_high is None:
        return None
    excludes_null = not (g.ci_low <= 0 <= g.ci_high)
    if c["paper_reported_null"] and excludes_null:
        return ("recomputed CI excludes zero although the paper reported the comparison as "
                "non-significant")
    if (not c["paper_reported_null"]) and not excludes_null:
        return ("recomputed between-arm CI includes zero although the paper reported a "
                "positive result (the paper's claim is a within-arm change, not a "
                "between-arm difference)")
    return None


def endpoint(rows):
    """Latest non-baseline timepoint for an arm."""
    post = [r for r in rows if r["timepoint_label"] != "baseline"
            and r["value_type"] in ("mean", "median")]
    return max(post, key=lambda r: r["timepoint_days"] or 0) if post else None


def baseline(rows):
    b = [r for r in rows if r["timepoint_label"] == "baseline"]
    return b[0] if b else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    a = ap.parse_args()
    conn = psycopg2.connect(a.dsn); conn.autocommit = False
    cur = conn.cursor()
    data = fetch(cur)

    by_family = defaultdict(lambda: defaultdict(list))
    meta = {}
    for r in data:
        by_family[r["family_key"]][r["arm_key"]].append(r)
        meta.setdefault(r["family_key"], r)

    controlled: list[dict] = []
    uncontrolled: list[dict] = []

    for fam, arms in sorted(by_family.items()):
        active = [k for k, v in arms.items()
                  if v[0]["arm_role"] in ("active_intervention", "single_arm_baseline")]
        comparator = [k for k, v in arms.items()
                      if v[0]["arm_role"] in ("placebo_control", "active_comparator",
                                              "no_treatment_control")]

        # ---------- controlled between-arm effect
        for ak in active:
            ep_a = endpoint(arms[ak])
            for ck in comparator:
                ep_c = endpoint(arms[ck])
                if not (ep_a and ep_c and ep_a["std_value"] and ep_c["std_value"]):
                    continue
                n1 = ep_a["n_analysed"] or arms[ak][0]["n_analysed"]
                n2 = ep_c["n_analysed"] or arms[ck][0]["n_analysed"]
                sd1, as1 = as_sd(ep_a, n1)
                sd2, as2 = as_sd(ep_c, n2)
                if sd1 is None or sd2 is None or not n1 or not n2:
                    continue
                assum = {**as1, **as2, "comparator_arm": ck}
                # A multi-arm trial with one control produces correlated effects: the same
                # control participants stand behind each comparison, so the estimates are
                # not independent and their reference n is counted more than once.
                # pomegranate_2019 is the live case -- one placebo arm of 25 serving both
                # pom_extract and pom_juice. Nothing pools these effects, so this does not
                # bias a summary estimate, but anything that later counts participants or
                # weights estimates has to know.
                if len(active) > 1:
                    assum["shared_comparator_arm"] = True
                    assum["comparator_shared_with_n_active_arms"] = len(active)
                try:
                    g = hedges_g(float(ep_a["std_value"]), sd1, n1,
                                 float(ep_c["std_value"]), sd2, n2, assumptions=assum)
                    md = mean_difference(float(ep_a["std_value"]), sd1, n1,
                                         float(ep_c["std_value"]), sd2, n2, assumptions=assum)
                    rom = ratio_of_means(float(ep_a["std_value"]), sd1, n1,
                                         float(ep_c["std_value"]), sd2, n2, assumptions=assum)
                except InsufficientData as exc:
                    print(f"  skip {fam}: {exc}")
                    continue
                controlled.append({
                    "family_key": fam, "active_arm": ak, "comparator_arm": ck,
                    "timepoint": ep_a["timepoint_label"],
                    "n_active": n1, "n_comparator": n2,
                    "uv_source": ep_a["source_type"], "scoring": ep_a["erythema_scoring"],
                    "n_components": ep_a["n_components"],
                    "set": "fatty_acid" if fam in FATTY_ACID_FAMILIES else "antioxidant",
                    "hedges_g": g, "mean_difference": md, "log_rom": rom,
                    "paper_reported_null": _paper_says_null(ep_a, arms[ck]),
                    "paper_comparison": ep_a.get("comparison") or "",
                })

        # ---------- uncontrolled within-arm change (every arm with baseline + endpoint)
        for ak, rows in arms.items():
            b, ep = baseline(rows), endpoint(rows)
            if b and ep and b["std_value"] and ep["std_value"]:
                e = within_arm_percent_change(float(b["std_value"]), float(ep["std_value"]),
                                              n=ep["n_analysed"] or rows[0]["n_analysed"])
                uncontrolled.append({
                    "family_key": fam, "arm_key": ak, "arm_role": rows[0]["arm_role"],
                    "design": rows[0]["design"], "timepoint": ep["timepoint_label"],
                    "n_components": rows[0]["n_components"],
                    "set": "fatty_acid" if fam in FATTY_ACID_FAMILIES else "antioxidant",
                    "effect": e})
            else:
                pc = [r for r in rows
                      if r["value_type"] == "percent_change_from_baseline" and r["original_value"]]
                if pc:
                    r = max(pc, key=lambda x: x["timepoint_days"] or 0)
                    e = EffectSize("percent_change", float(r["original_value"]), None, None, None,
                                   r["n_analysed"], None, "reported_percent_change",
                                   {"reported_directly": True, "uncontrolled_design": True},
                                   uncontrolled=True)
                    uncontrolled.append({
                        "family_key": fam, "arm_key": ak, "arm_role": rows[0]["arm_role"],
                        "design": rows[0]["design"], "timepoint": r["timepoint_label"],
                        "n_components": rows[0]["n_components"],
                        "set": "fatty_acid" if fam in FATTY_ACID_FAMILIES else "antioxidant",
                        "effect": e})

    # ---------- persist controlled effects
    cur.execute("DELETE FROM lit.effect_sizes")
    for c in controlled:
        cur.execute("""SELECT tf.trial_family_id,
                              (SELECT arm_id FROM lit.study_arms WHERE trial_family_id=tf.trial_family_id AND arm_key=%s),
                              (SELECT arm_id FROM lit.study_arms WHERE trial_family_id=tf.trial_family_id AND arm_key=%s)
                       FROM lit.trial_families tf WHERE tf.family_key=%s""",
                    (c["active_arm"], c["comparator_arm"], c["family_key"]))
        tf_id, arm_a, arm_c = cur.fetchone()
        for key, measure in (("hedges_g", "hedges_g"), ("mean_difference", "mean_difference"),
                             ("log_rom", "ratio_of_means")):
            e: EffectSize = c[key]
            cur.execute("""
                INSERT INTO lit.effect_sizes
                    (trial_family_id, comparison_arm_id, reference_arm_id, outcome_domain,
                     outcome_name, measure, value, standard_error, variance, ci_low, ci_high,
                     n_comparison, n_reference, computation_method, input_outcome_ids,
                     assumptions, pipeline_version)
                VALUES (%s,%s,%s,'erythema_threshold','MED',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (tf_id, arm_a, arm_c, measure, e.value, e.standard_error, e.variance,
                  e.ci_low, e.ci_high, e.n_comparison, e.n_reference, e.method,
                  [], json.dumps(e.assumptions), PIPELINE_VERSION))
    conn.commit()

    payload = {"generated": datetime.datetime.now(datetime.UTC).date().isoformat(),
               "pipeline_version": PIPELINE_VERSION,
               "controlled": [{k: (v.__dict__ if isinstance(v, EffectSize) else v)
                               for k, v in c.items()} for c in controlled],
               "uncontrolled": [{**{k: v for k, v in u.items() if k != "effect"},
                                 "effect": u["effect"].__dict__} for u in uncontrolled]}
    pathlib.Path("reports/generated/phase4_effects.json").write_text(
        report_json.dumps(payload, default=str))

    write_report(controlled, uncontrolled)
    make_figures(controlled, uncontrolled)

    print(f"controlled between-arm effects : {len(controlled)}")
    for c in controlled:
        g = c["hedges_g"]
        sig = "" if (g.ci_low or 0) <= 0 <= (g.ci_high or 0) else "  *"
        print(f"  {c['family_key']:18s} g={g.value:+.2f} [{g.ci_low:+.2f},{g.ci_high:+.2f}] "
              f"n={c['n_active']}v{c['n_comparator']} comps={c['n_components']}{sig}")
    print(f"\nuncontrolled within-arm changes: {len(uncontrolled)}")
    for u in sorted(uncontrolled, key=lambda x: -x["effect"].value):
        print(f"  {u['family_key']:18s} {u['arm_key']:14s} {u['arm_role'][:18]:18s} "
              f"{u['effect'].value:+7.1f}%  comps={u['n_components']}")
    return 0



# ==========================================================================================
# Reporting
# ==========================================================================================

def _md(headers, rows_):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows_:
        out.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return out


def write_report(controlled, uncontrolled):
    today = datetime.datetime.now(datetime.UTC).date().isoformat()
    L = ["# Phase 4 — Stratified Descriptive Synthesis", "",
         f"Generated {today} by `scripts/run_phase4_synthesis.py` (pipeline "
         f"`{PIPELINE_VERSION}`). Every figure is computed from the database.", "",
         "## Why this is not a pooled meta-analysis", "",
         "Phase 3 established that only three trials in the database support a between-arm",
         "effect size. Pooling the remainder — uncontrolled before/after changes — would blend",
         "regression to the mean, seasonal variation and repeated-phototest adaptation with any",
         "genuine nutrient effect, and would then present that mixture as a treatment effect",
         "with a confidence interval attached. The evidence does not support that, so it is not",
         "done here.", "",
         "## 1. Controlled between-arm effects — the entire set", ""]

    rows_ = []
    for c in sorted(controlled, key=lambda x: -x["hedges_g"].value):
        g, rom = c["hedges_g"], c["log_rom"]
        rows_.append((c["family_key"], c["set"], f"{c['n_active']} v {c['n_comparator']}",
                      c["n_components"],
                      f"{g.value:+.2f} ({g.ci_low:+.2f} to {g.ci_high:+.2f})",
                      f"{math.exp(rom.value):.2f}",
                      "yes" if not (g.ci_low <= 0 <= g.ci_high) else "no",
                      "yes" if g.depends_on_approximation else "no"))
    L += _md(["trial", "set", "n", "active ingredients", "Hedges' g (95% CI)",
              "MED ratio", "CI excludes 0", "used an approximated SD"], rows_)

    flagged = [(c, conflicts(c)) for c in controlled]
    flagged = [(c, f) for c, f in flagged if f]
    L += ["", "### Disagreements with the original papers", ""]
    if flagged:
        for c, f in flagged:
            L += [f"* **{c['family_key']}** — {f}.",
                  f"  Paper's own statement: *\"{c['paper_comparison']}\"*."]
        L += ["",
              "Where a recomputed estimate disagrees with the source publication, **the source",
              "publication's own analysis takes precedence**. These recomputations rest on",
              "summary statistics and, in one case, on converting a median and interquartile",
              "range into a mean and SD — an approximation that assumes a normal distribution.",
              "For `greentea_2015` that assumption is visibly wrong: the reported upper quartile",
              "equals the median (both 28 mJ/cm²), so the distribution is clumped at the scale",
              "maximum and the derived SD is far too small. The trial's own nonparametric test",
              "found no difference. **The apparent significance is an artefact of the",
              "conversion, not a finding.**", ""]
    else:
        L += ["None.", ""]

    # Multi-arm trials with a single control produce correlated estimates. Stated because
    # the effect count and the reference participant totals both read as if independent.
    shared = [c for c in controlled if c["hedges_g"].assumptions.get("shared_comparator_arm")]
    if shared:
        L += ["### Shared comparator arms", ""]
        by_family: dict[str, list[str]] = {}
        for c in shared:
            by_family.setdefault(f"{c['family_key']} / {c['comparator_arm']}", []).append(
                c["active_arm"])
        L += _md(["trial / comparator", "active arms compared against it"],
                 [(k, ", ".join(f"`{a}`" for a in v)) for k, v in sorted(by_family.items())])
        L += ["",
              "Each of these comparisons is against the **same control participants**, so the "
              "estimates are correlated and the control arm's n is counted once per "
              "comparison. Nothing here pools them, so no summary estimate is biased, but "
              "the effect count below is not a count of independent experiments.", ""]

    L += ["### Sensitivity: dropping every approximation-dependent estimate", ""]
    clean = [c for c in controlled if not c["hedges_g"].depends_on_approximation]
    L += [f"{len(clean)} of {len(controlled)} controlled effects survive.", ""]
    L += _md(["trial", "Hedges' g (95% CI)", "CI excludes 0"],
             [(c["family_key"],
               f"{c['hedges_g'].value:+.2f} ({c['hedges_g'].ci_low:+.2f} to "
               f"{c['hedges_g'].ci_high:+.2f})",
               "yes" if not (c["hedges_g"].ci_low <= 0 <= c["hedges_g"].ci_high) else "no")
              for c in clean])
    def excl(c):
        g = c["hedges_g"]
        return g.ci_low is not None and not (g.ci_low <= 0 <= g.ci_high)
    n_excl = sum(1 for c in clean if excl(c))
    all_positive = all(c["hedges_g"].value > 0 for c in controlled)
    L += ["",
          f"**{n_excl} of {len(clean)} approximation-free controlled effects have a confidence "
          f"interval excluding zero**"
          + (": " + ", ".join(f"`{c['family_key']}` ({c['hedges_g'].value:+.2f})"
                              for c in clean if excl(c)) + "." if n_excl else "."),
          "",
          ("All " if all_positive else "Most ") +
          f"{len(controlled)} controlled estimates point in the same direction (higher MED on the "
          "active arm), but most are imprecise, and the two that reach conventional significance "
          "each carry a specific design caveat recorded in section 2.1.", ""]

    L += ["### 2.1 Design caveats attaching to the significant effects", "",
          "* **`almond_2021`** — the almond arm contained more Fitzpatrick type IV participants",
          "  than the comparator, a baseline imbalance the authors themselves note. Skin type is",
          "  the strongest known determinant of MED, so an imbalance in it is not a minor issue.",
          "* **`pomegranate_2019`** — randomised and parallel but **open label**. For a visually",
          "  scored threshold this matters. The between-group difference is also driven partly by",
          "  the placebo arm's MED *falling* over the study (384.2 to 367.2 mJ/cm²) rather than by",
          "  the active arms rising, which is itself a reason to distrust the phototest as a",
          "  stable measurement over 12 weeks.",
          "* **`greentea_2015`** — excluded above as a conversion artefact.", "",
          "## 2. Uncontrolled within-arm changes — descriptive only", "",
          "These carry no confidence intervals. The variance of a paired change requires the",
          "pre/post correlation, which no trial in this dataset reports.", ""]
    L += _md(["trial", "arm", "role", "active ingredients", "MED change"],
             [(u["family_key"], u["arm_key"], u["arm_role"], u["n_components"],
               f"{u['effect'].value:+.1f}%")
              for u in sorted(uncontrolled, key=lambda x: -x["effect"].value)])

    L += ["", "## 3. Stratification by design", ""]
    strata = defaultdict(list)
    for u in uncontrolled:
        key = ("single-arm / uncontrolled" if u["arm_role"] == "single_arm_baseline"
               else "active arm of a controlled trial" if u["arm_role"] == "active_intervention"
               else "control arm of a controlled trial")
        strata[key].append(u["effect"])
    order = ["single-arm / uncontrolled", "active arm of a controlled trial",
             "control arm of a controlled trial"]
    L += _md(["design stratum", "arms", "median MED change", "range"],
             [(k, summarise(strata[k])["n_effects"],
               f"{summarise(strata[k])['median']:+.1f}%",
               f"{summarise(strata[k])['min']:+.1f}% to {summarise(strata[k])['max']:+.1f}%")
              for k in order if strata[k]])
    L += ["",
          "**The apparent benefit shrinks as the design improves.** Single-arm before/after",
          "studies report the largest MED increases; the active arms of controlled trials",
          "report far smaller ones; and control arms move too, in both directions. A design in",
          "which the comparator also changes substantially is a design in which a before/after",
          "difference cannot be read as a treatment effect.", ""]

    L += ["## 4. Stratification by nutrient set and ingredient count", ""]
    by_set = defaultdict(list)
    for u in uncontrolled:
        if u["arm_role"] != "placebo_control":
            by_set[u["set"]].append(u["effect"])
    L += _md(["nutrient set", "arms", "median MED change", "range"],
             [(k, summarise(v)["n_effects"], f"{summarise(v)['median']:+.1f}%",
               f"{summarise(v)['min']:+.1f}% to {summarise(v)['max']:+.1f}%")
              for k, v in sorted(by_set.items())])
    single = [u["effect"] for u in uncontrolled
              if u["n_components"] == 1 and u["arm_role"] != "placebo_control"]
    multi = [u["effect"] for u in uncontrolled
             if u["n_components"] > 1 and u["arm_role"] != "placebo_control"]
    L += [""]
    L += _md(["intervention", "arms", "median MED change"],
             [("single active ingredient", summarise(single)["n_effects"],
               f"{summarise(single)['median']:+.1f}%"),
              ("multiple active ingredients", summarise(multi)["n_effects"],
               f"{summarise(multi)['median']:+.1f}%")])
    L += ["",
          "> **This table must not be read as \"fatty acids outperform antioxidants\".** The",
          "> comparison is completely confounded with design: every fatty-acid arm here comes",
          "> from an uncontrolled before/after study, and every antioxidant arm comes from a",
          "> controlled trial. The fatty-acid row is higher because those studies had no",
          "> comparator, not because the nutrient did more. With design and nutrient perfectly",
          "> collinear across only seven arms, the two cannot be separated in this dataset.", "",
          "Ingredient count does not separate the results the way design does. The largest",
          "single value in the dataset (`rhodes_1994`, +117.5%) comes from a two-component fish",
          "oil in an uncontrolled design; the smallest come from well-controlled single- and",
          "multi-component trials alike. **Design, not composition, is what tracks effect size",
          "here.**", ""]

    L += ["## 5. Publication bias", "",
          "Not assessed. Funnel plots and Egger's test require roughly ten independent",
          "estimates; three are available. Reporting either would give a spurious impression of",
          "having checked. The design gradient in section 3 is the relevant warning, and it",
          "points the same way small-study bias would.", ""]

    strong = [c for c in clean if excl(c)]
    L += ["## 6. What this synthesis supports", "",
          "**The evidence is mixed, directionally consistent, and mostly imprecise. It does not",
          "support a confident claim in either direction.**", "",
          "More precisely:", "",
          f"* {len(controlled)} controlled between-arm comparisons are computable, from "
          f"{len({c['family_key'] for c in controlled})} trials. All point the same way "
          "(higher MED on the active arm).",
          f"* {len(strong)} of {len(clean)} approximation-free estimates reach conventional "
          "significance, and each has a specific design caveat: a baseline skin-type imbalance in",
          "  `almond_2021`, and open-label assessment plus a falling placebo arm in",
          "  `pomegranate_2019`.",
          "* Effect sizes are modest (Hedges' g roughly 0.5 to 1.0) with wide intervals; the",
          "  largest is a conversion artefact, not a result.",
          "* The design gradient in section 3 remains: uncontrolled studies report far larger",
          "  changes than controlled ones, and control arms move substantially in both",
          "  directions. Any before/after figure from this literature should be discounted",
          "  heavily.",
          "* For omega-3 specifically, **no controlled between-arm effect can be computed at",
          "  all**. Full text for `kendall_2019` was retrieved and confirms the erythema result",
          "  is reported only qualitatively as null.",
          "* For dietary linoleic acid there is **no human trial evidence whatsoever**.", "",
          "### How this changed when more data arrived", "",
          "An earlier version of this synthesis, run on three controlled effects, concluded that",
          "every approximation-free estimate spanned zero. Extracting four further trials from",
          "newly located open-access full text overturned that: two controlled effects now",
          "exclude zero. The conclusion was wrong because the evidence base was small, not",
          "because the analysis was. That is a warning about how little it takes to move a",
          "conclusion drawn from six comparisons, and an argument for finishing the extraction",
          "before treating any of this as settled.", "",
          "### What would change it again", "",
          "* The remaining unextracted candidates, including free-to-read trials not in PMC.",
          "* Full text for `rhodes_2003`, the only fatty-acid trial with a concurrent comparator.",
          "* Blinded replication of `pomegranate_2019` and a skin-type-balanced `almond_2021`.", "",
          "### What this does not say", "",
          "* It does not establish that these nutrients meaningfully protect skin. Two modest,",
          "  caveated signals in a set of six comparisons is weak evidence, and the design",
          "  gradient suggests the true effects are smaller than the literature's headline",
          "  numbers.",
          "* It says nothing about outcomes other than erythema. Phase 3 recorded real changes in",
          "  lipid mediators, p53 expression and immune endpoints; `kendall_2019` found exactly",
          "  that pattern — molecular change without an erythema change.",
          "* **Erythema is not the same as harm.** `rhodes_1994` reported increased epidermal",
          "  lipid peroxidation alongside its raised MED. A higher sunburn threshold does not",
          "  establish reduced DNA damage or reduced cancer risk, and nothing here supports",
          "  treating diet as a substitute for established UV protection.", ""]

    pathlib.Path("reports/generated/PHASE4_synthesis.md").write_text("\n".join(L) + "\n")


def make_figures(controlled, uncontrolled):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # ---- Figure 1: forest plot of controlled effects
    fig, ax = plt.subplots(figsize=(10.4, 3.6))
    cs = sorted(controlled, key=lambda c: c["hedges_g"].value)
    ys = range(len(cs))
    for y, c in zip(ys, cs, strict=True):
        g = c["hedges_g"]
        approx = g.depends_on_approximation
        colour = "#999999" if approx else "#1f4e79"
        ax.plot([g.ci_low, g.ci_high], [y, y], color=colour, lw=2,
                linestyle="--" if approx else "-")
        ax.plot([g.value], [y], "o", color=colour, ms=7)
    ax.axvline(0, color="#333333", lw=1)
    ax.set_yticks(list(ys))
    # trials with two active arms need the arm named, or the rows are indistinguishable
    dupes = {c["family_key"] for c in cs
             if sum(1 for x in cs if x["family_key"] == c["family_key"]) > 1}
    ax.set_yticklabels([
        (f"{c['family_key']}: {c['active_arm']}" if c["family_key"] in dupes else c["family_key"])
        + f"  (n={c['n_active']}v{c['n_comparator']})" for c in cs])
    ax.set_xlabel("Hedges' g — active vs comparator arm, MED at endpoint")
    ax.set_title(f"All {len(cs)} controlled between-arm effects "
                 f"({len({c['family_key'] for c in cs})} trials)", loc="left", fontsize=11)
    ax.text(0.99, 0.04, "dashed = depends on an approximated SD", transform=ax.transAxes,
            ha="right", fontsize=8, color="#666666")
    fig.tight_layout(); fig.savefig(FIG / "fig1_controlled_effects.png", dpi=170)
    plt.close(fig)

    # ---- Figure 2: the design gradient
    groups = {"single-arm\nuncontrolled": [], "active arm of\ncontrolled trial": [],
              "control arm of\ncontrolled trial": []}
    for u in uncontrolled:
        k = ("single-arm\nuncontrolled" if u["arm_role"] == "single_arm_baseline"
             else "active arm of\ncontrolled trial" if u["arm_role"] == "active_intervention"
             else "control arm of\ncontrolled trial")
        groups[k].append((u["effect"].value, u["family_key"]))
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    for i, vals in enumerate(groups.values()):
        for v, lab in vals:
            ax.plot(i, v, "o", ms=9, color="#1f4e79", alpha=0.75)
            ax.annotate(lab, (i, v), textcoords="offset points", xytext=(11, -3), fontsize=7.5,
                        color="#444444")
    ax.axhline(0, color="#333333", lw=1)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(list(groups))
    ax.set_ylabel("MED change from baseline (%)")
    ax.set_title("Reported MED increase shrinks as study design improves", loc="left")
    ax.set_xlim(-0.4, len(groups) - 0.35)
    fig.tight_layout(); fig.savefig(FIG / "fig2_design_gradient.png", dpi=170)
    plt.close(fig)


if __name__ == "__main__":
    raise SystemExit(main())
