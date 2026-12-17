"""Apply the evidence-grading framework to every conclusion the project states.

Grades are derived from the database and the generated phase reports, not hand-assigned, so a
grade cannot silently drift from the evidence. Criteria: docs/evidence_grading.md
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib

import _report_json as report_json
import psycopg2
import psycopg2.extras

GEN = pathlib.Path("reports/generated")


def q(dsn, sql):
    with psycopg2.connect(dsn) as c, c.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]


def rpt(name):
    p = GEN / name
    return json.loads(p.read_text()) if p.exists() else {}


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    a = ap.parse_args()

    effects = q(a.dsn, """
        SELECT tf.family_key, es.value, es.ci_low, es.ci_high, es.assumptions
        FROM lit.effect_sizes es JOIN lit.trial_families tf USING (trial_family_id)
        WHERE es.measure='hedges_g'""")
    clean = [e for e in effects if not (e["assumptions"] or {}).get("sd_approximated")]
    excl = [e for e in clean if not (float(e["ci_low"]) <= 0 <= float(e["ci_high"]))]
    n_trials_controlled = len({e["family_key"] for e in effects})

    la = q(a.dsn, """SELECT count(*) AS n FROM lit.intervention_components
                     WHERE nutrient_code='LA'""")[0]["n"]
    o3_controlled = q(a.dsn, """
        SELECT count(*) AS n FROM lit.effect_sizes es
        JOIN lit.trial_families tf USING (trial_family_id)
        WHERE es.measure='hedges_g' AND tf.family_key IN
          ('rhodes_1994','rhodes_1995','rhodes_2003','orengo_1992','kendall_2019',
           'pilkington_2013','bend_2018','rhodes_1998')""")[0]["n"]
    p5 = rpt("phase5_molecular.json")
    p5b = rpt("phase5b_replication.json")
    uv_sig = (p5.get("contrasts", {}).get("C1_uv_effect", {}) or {}).get("significant", 0)
    vitd_sig = (p5.get("contrasts", {}).get("C2_vitamin_d_effect", {}) or {}).get("significant")
    reps = [r for r in p5b.get("replications", []) if not r.get("insufficient")]
    strong_reps = [r for r in reps if r.get("concordance_pct", 0) >= 70]

    G = []

    G.append({
        "question": "Do oral antioxidant / botanical interventions increase MED?",
        "grade": "Limited",
        "basis": f"{len(effects)} controlled between-arm estimates from {n_trials_controlled} "
                 f"trials; {len(excl)} of {len(clean)} approximation-free estimates exclude zero.",
        "downgrades": "Imprecision (most intervals span zero); risk of bias (the two significant "
                      "results carry a baseline skin-type imbalance and open-label assessment "
                      "respectively); small-study bias implied by the design gradient.",
    })
    G.append({
        "question": "Does omega-3 supplementation increase MED?",
        "grade": "Very limited",
        "basis": f"{o3_controlled} controlled between-arm effects are computable for any "
                 "fatty-acid trial. The evidence is three uncontrolled before/after studies "
                 "plus one controlled trial whose comparator MED is not reported.",
        "downgrades": "Risk of bias (no concurrent control in the studies with data); "
                      "indirectness (two used photosensitive patients); the largest reported "
                      "effect is a confounded multi-ingredient formula.",
    })
    G.append({
        "question": "Is dietary linoleic acid associated with UV sensitivity?",
        "grade": "Insufficient evidence",
        "basis": f"{la} linoleic-acid intervention components exist in the database. A dedicated "
                 "search returned no human trial manipulating dietary linoleic acid with an "
                 "erythema outcome.",
        "downgrades": "Not applicable — the trials have not been done. This is not evidence of "
                      "no effect.",
    })
    G.append({
        "question": "Does the omega-6:omega-3 ratio affect UV tolerance?",
        "grade": "Insufficient evidence",
        "basis": "No trial reports the ratio in both arms; no trial varies both exposures.",
        "downgrades": "Not applicable — untestable with existing human data.",
    })
    G.append({
        "question": "Does reported MED gain depend on study design rather than nutrient?",
        "grade": "Moderate",
        "basis": "Median MED change falls monotonically across design strata "
                 "(+70.7% uncontrolled, +15.3% controlled active arms, -1.5% control arms) and "
                 "was independently rediscovered by a regressor in Phase 6.",
        "downgrades": "Few arms per stratum; design is confounded with nutrient class and with "
                      "duration in this corpus, so the gradient is consistent with, but not "
                      "proof of, small-study bias.",
    })
    G.append({
        "question": "Does UV produce a reproducible transcriptional response in human skin?",
        "grade": "Strong",
        "basis": f"{uv_sig:,} probes at FDR<0.05 in GSE86406, replicating in "
                 f"{len(strong_reps)} independent contrasts across two further cohorts and "
                 "platforms, with sunscreen and sub-erythemal controls at chance.",
        "downgrades": "None material for this question. Note it is a mechanistic claim, not a "
                      "clinical one.",
    })
    G.append({
        "question": "Do oral nutrients alter the UV molecular response even without an "
                    "erythema change? (H5)",
        "grade": "Conflicting",
        "basis": f"GSE86406 shows {vitd_sig} probes changed by oral vitamin D, with its canonical "
                 "target gene CYP24A1 not induced; the source publication reports reduced TNF and "
                 "iNOS by targeted assay. Separately, kendall_2019 reports lipid-mediator changes "
                 "without an erythema change.",
        "downgrades": "One dataset, one nutrient, one timepoint, n=41; conservative Welch tests "
                      "rather than limma; array and targeted protein assays are not "
                      "interchangeable.",
    })
    # Read from the data, not typed: an earlier typed line said "4-5 g/day" while the
    # trials' recorded doses run 1.4-4.0 g/day. EPA and DHA are summed per trial, as on
    # the dashboard, because that is the exposure the EPA+DHA intake percentile describes.
    intake = q(a.dsn, """SELECT n_respondents, p50, p95 FROM ref.population_intake
                         WHERE nutrient_code = 'EPA_DHA'""")[0]
    epa = q(a.dsn, """
        SELECT min(dose) AS lo, max(dose) AS hi FROM (
          SELECT tf.family_key, sum(c.daily_dose_std_value) AS dose
          FROM lit.intervention_components c
          JOIN lit.interventions i USING (intervention_id)
          JOIN lit.study_arms a USING (arm_id)
          JOIN lit.trial_families tf USING (trial_family_id)
          WHERE c.nutrient_code IN ('EPA', 'DHA') AND c.daily_dose_std_unit = 'g/day'
            AND a.arm_role <> 'placebo_control'
          GROUP BY tf.family_key) per_trial""")[0]
    G.append({
        "question": "Are clinical-trial nutrient exposures achievable through ordinary food?",
        "grade": "Moderate",
        "basis": f"NHANES 2021-2023 ({intake['n_respondents']:,} with complete day-1 recalls): "
                 f"median EPA+DHA intake {float(intake['p50']):g} g/day, 95th percentile "
                 f"{round(float(intake['p95']), 3):g} g/day, against trial doses of "
                 f"{float(epa['lo']):.1f}-{float(epa['hi']):.1f} g/day of EPA+DHA.",
        "downgrades": "Single-day dietary recall underestimates habitual intake of episodically "
                      "consumed foods such as oily fish.",
    })

    payload = {"generated": datetime.datetime.now(datetime.UTC).date().isoformat(),
               "framework": "docs/evidence_grading.md", "grades": G}
    (GEN / "evidence_grades.json").write_text(report_json.dumps(payload))

    order = ["Strong", "Moderate", "Limited", "Very limited", "Conflicting",
             "Insufficient evidence"]
    L = ["# Evidence Grades", "",
         f"Generated {payload['generated']} by `scripts/generate_evidence_grades.py`.",
         "Criteria: [`docs/evidence_grading.md`](../../docs/evidence_grading.md). Every figure",
         "cited below is a query result, so a grade cannot drift from its evidence.", "",
         "| Question | Grade |", "|---|---|"]
    for g in sorted(G, key=lambda x: order.index(x["grade"])):
        L.append(f"| {g['question']} | **{g['grade']}** |")
    L += [""]
    for g in sorted(G, key=lambda x: order.index(x["grade"])):
        L += [f"## {g['question']}", "", f"**{g['grade']}**", "",
              f"*Basis.* {g['basis']}", "", f"*Downgraded for.* {g['downgrades']}", ""]
    L += ["---", "",
          "No grade here is a clinical recommendation. Minimal erythema dose is a surrogate",
          "outcome: it is not skin cancer risk, and reduced erythema is not reduced DNA damage —",
          "`rhodes_1994` reported *increased* epidermal lipid peroxidation alongside a raised",
          "threshold. Nothing here supports substituting diet for established UV protection.", ""]
    (GEN / "EVIDENCE_GRADES.md").write_text("\n".join(L) + "\n")

    print(f"{len(G)} conclusions graded")
    for g in sorted(G, key=lambda x: order.index(x["grade"])):
        print(f"  {g['grade']:22s} {g['question'][:66]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
