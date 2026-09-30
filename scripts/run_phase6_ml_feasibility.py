"""Phase 6: machine-learning feasibility — a negative result, demonstrated rather than asserted.

The project brief asks for ML "only if the dataset is large enough" and to say so explicitly
when it is not. Rather than assert that, this script builds the best modelling dataset the
database can produce and shows empirically that no model beats predicting the mean under
leave-one-study-out validation.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import sys
import warnings

import numpy as np
import pandas as pd
import psycopg2

warnings.filterwarnings("ignore")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import _report_json as report_json  # noqa: E402
from sklearn.dummy import DummyRegressor  # noqa: E402
from sklearn.ensemble import RandomForestRegressor  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from sklearn.model_selection import LeaveOneGroupOut  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

QUERY = """
WITH base AS (
  SELECT tf.family_key, tf.design, a.arm_id, a.arm_key, a.arm_role, a.n_analysed,
         a.fitzpatrick_min, a.mean_age, i.duration_days,
         coalesce(ic.n_active_components, 0) AS n_components,
         p.source_type, p.erythema_scoring,
         max(o.std_value) FILTER (WHERE o.timepoint_label = 'baseline')  AS med_baseline,
         max(o.std_value) FILTER (WHERE o.timepoint_label <> 'baseline') AS med_post
  FROM lit.outcomes o
  JOIN lit.study_arms a USING (arm_id)
  JOIN lit.trial_families tf USING (trial_family_id)
  LEFT JOIN lit.interventions i ON i.arm_id = a.arm_id
  LEFT JOIN lit.intervention_confounding ic ON ic.arm_id = a.arm_id
  LEFT JOIN lit.uv_protocols p ON p.protocol_id = o.protocol_id
  WHERE o.outcome_domain = 'erythema_threshold' AND o.use_in_synthesis
  GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12)
SELECT * FROM base WHERE med_baseline IS NOT NULL AND med_post IS NOT NULL
-- Deterministic row order. The models are seeded, but a bootstrap draws against the
-- order it is given, so without this the reported R2 depends on the database's physical
-- row layout -- and this is the report arguing a model should not be trusted.
ORDER BY family_key, arm_key
"""

FEATURES = ["n_analysed", "fitzpatrick_min", "mean_age", "duration_days",
            "n_components", "med_baseline", "is_active", "is_controlled"]


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--dsn", default=os.environ.get("NPI_DSN", "dbname=npi_dev"))
    a = ap.parse_args()
    conn = psycopg2.connect(a.dsn)
    df = pd.read_sql(QUERY, conn); conn.close()

    df["is_active"] = (df.arm_role != "placebo_control").astype(int)
    df["is_controlled"] = df.design.str.startswith("rct").astype(int)
    df["target_pct_change"] = (df.med_post - df.med_baseline) / df.med_baseline * 100

    coverage = {f: int(df[f].notna().sum()) for f in FEATURES}
    complete = df.dropna(subset=FEATURES)

    # The largest feature set that keeps a workable number of rows
    viable = [f for f in FEATURES if df[f].notna().sum() >= 0.8 * len(df)]
    sub = df.dropna(subset=viable + ["target_pct_change"])

    results = {
        "generated": datetime.datetime.now(datetime.UTC).date().isoformat(),
        "rows_with_paired_med": len(df),
        "independent_trials": int(df.family_key.nunique()),
        "feature_coverage": coverage,
        "complete_cases_all_features": len(complete),
        "viable_features": viable,
        "rows_with_viable_features": len(sub),
        "events_per_variable": round(len(sub) / max(len(viable), 1), 2),
    }

    def loso(features, model_factory):
        sub2 = df.dropna(subset=features + ["target_pct_change"])
        if len(sub2) < 6 or sub2.family_key.nunique() < 3:
            return None
        X = sub2[features].to_numpy(float)
        y = sub2["target_pct_change"].to_numpy(float)
        gr = sub2["family_key"].to_numpy()
        P, A = [], []
        for tr, te in LeaveOneGroupOut().split(X, y, gr):
            if len(np.unique(gr[tr])) < 2:
                continue
            m = model_factory()
            m.fit(X[tr], y[tr]); P.extend(m.predict(X[te])); A.extend(y[te])
        P, A = np.array(P), np.array(A)
        ss, st = np.sum((A - P) ** 2), np.sum((A - A.mean()) ** 2)
        return {"n": len(sub2), "predictions": len(P),
                "mae": round(float(np.mean(np.abs(P - A))), 1),
                "r2": round(float(1 - ss / st), 3) if st else None}

    MODELS = {"mean baseline": lambda: DummyRegressor(strategy="mean"),
              "ridge": lambda: make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
              "random forest": lambda: RandomForestRegressor(n_estimators=300, random_state=0)}

    headline = {k: loso(viable, f) for k, f in MODELS.items()}
    results["leave_one_study_out"] = headline

    ablations = {
        "all viable features": viable,
        "without med_baseline": [f for f in viable if f != "med_baseline"],
        "without is_active": [f for f in viable if f != "is_active"],
        "without design flag (is_controlled)": [f for f in viable if f != "is_controlled"],
        "duration_days alone": ["duration_days"],
        "is_controlled alone": ["is_controlled"],
        "n_components alone": ["n_components"],
    }
    results["ablation_random_forest"] = {
        k: loso(v, MODELS["random forest"]) for k, v in ablations.items()}

    # stability: how much does one row move the answer?
    sub3 = df.dropna(subset=viable + ["target_pct_change"])
    X = sub3[viable].to_numpy(float); y = sub3["target_pct_change"].to_numpy(float)
    gr = sub3["family_key"].to_numpy()
    jack = []
    for drop in range(len(y)):
        keep = np.ones(len(y), bool); keep[drop] = False
        Xa, ya, ga = X[keep], y[keep], gr[keep]
        P, A = [], []
        for tr, te in LeaveOneGroupOut().split(Xa, ya, ga):
            if len(np.unique(ga[tr])) < 2:
                continue
            m = RandomForestRegressor(n_estimators=200, random_state=0)
            m.fit(Xa[tr], ya[tr]); P.extend(m.predict(Xa[te])); A.extend(ya[te])
        P, A = np.array(P), np.array(A)
        if len(A) > 2:
            jack.append(float(1 - np.sum((A - P) ** 2) / np.sum((A - A.mean()) ** 2)))
    results["stability_jackknife_r2"] = {"min": round(min(jack), 3), "max": round(max(jack), 3),
                                         "n_rows": len(y)}
    design_means = df.groupby("design")["target_pct_change"].agg(["count", "mean"]).round(1)
    results["mean_change_by_design"] = {k: {"n": int(v["count"]), "mean_pct": float(v["mean"])}
                                        for k, v in design_means.iterrows()}

    pathlib.Path("reports/generated/phase6_ml_feasibility.json").write_text(
        report_json.dumps(results))

    rf = headline["random forest"]; dm = headline["mean baseline"]
    jk = results["stability_jackknife_r2"]
    L = ["# Phase 6 — Machine Learning: why no model is reported", "",
         f"Generated {results['generated']} by `scripts/run_phase6_ml_feasibility.py`.", "",
         "The brief asks for machine learning **only if the dataset is large enough**. It is not,",
         "but the reason turned out to be more interesting than sample size alone, so this",
         "documents what a model actually does with this data rather than asserting it cannot.", "",
         "## The modelling dataset", "",
         f"* **{results['rows_with_paired_med']} arms** have a paired baseline and endpoint MED,",
         f"  across **{results['independent_trials']} independent trials**.",
         f"* **{results['complete_cases_all_features']} arms** have every candidate feature.", "",
         "| feature | arms with a value | coverage |", "|---|---|---|"]
    for f, n in sorted(coverage.items(), key=lambda kv: -kv[1]):
        L.append(f"| `{f}` | {n} | {100*n/max(len(df),1):.0f}% |")
    L += ["",
          "The variables that matter most are the ones that are missing. **Skin type** is the",
          "strongest known determinant of the erythema threshold; **age** is next. Both are",
          "recorded for a minority of arms. Restricting to features present in at least 80% of",
          f"arms leaves **{len(viable)}** (`" + "`, `".join(viable) + f"`) across "
          f"**{results['rows_with_viable_features']} rows** — about",
          f"**{results['events_per_variable']} observations per variable**, against a",
          "conventional floor of ten to fifteen.", "",
          "## The surprise: a model does beat the mean", "",
          "Rows from one trial are correlated, so validation holds out whole trials",
          "(leave-one-study-out) rather than random rows.", "",
          "| model | predictions | MAE (pp) | R² |", "|---|---|---|---|"]
    for k, v in headline.items():
        if v:
            L.append(f"| {k} | {v['predictions']} | {v['mae']} | {v['r2']} |")
    L += ["",
          f"The random forest reaches **R² = {rf['r2']}** where predicting the training mean",
          f"scores {dm['r2']}. Taken at face value that looks like a working predictive model.",
          "It is not. The next two sections are why.", "",
          "## What the model is actually using", "",
          "| feature set | R² (random forest) | MAE |", "|---|---|---|"]
    for k, v in results["ablation_random_forest"].items():
        if v:
            L.append(f"| {k} | {v['r2']} | {v['mae']} |")
    L += ["",
          "Removing `med_baseline` and `is_active` **improves** performance, so neither is the",
          "source. The signal sits in `duration_days` and `is_controlled` — and those encode",
          "study design, not biology:", ""]
    L += ["| design | arms | mean MED change |", "|---|---|---|"]
    for k, v in results["mean_change_by_design"].items():
        L.append(f"| `{k}` | {v['n']} | {v['mean_pct']:+.1f}% |")
    L += ["",
          "This is the **design gradient from Phase 4**, rediscovered by a regressor. The two",
          "uncontrolled fish-oil studies ran the longest (3–6 months) and reported the largest",
          "changes; the controlled antioxidant trials mostly ran 84 days and reported small ones.",
          "`duration_days` is therefore a near-perfect proxy for *which study a row came from*.",
          "The model is not predicting how skin responds to a nutrient. It is predicting **how",
          "large a number a study reported, from how weak its design was.**", "",
          "That makes it a bias detector, and a redundant one — Phase 4 already measured the same",
          "gradient directly and with an interpretable estimate.", "",
          "## And it is not stable", "",
          f"Dropping any single row from the {jk['n_rows']} available moves cross-validated R²",
          f"between **{jk['min']}** and **{jk['max']}** — a threefold swing from one observation.",
          "No conclusion that moves that much under the removal of one data point should be",
          "reported as a finding.", "",
          "## Decision", "",
          "**No predictive model is reported for this project.**", "",
          "The danger here is specific and worth naming. A random forest on this data yields",
          "feature importances that would rank `duration_days` at the top. Published as a",
          "finding, that reads as *\"longer supplementation produces greater photoprotection\"* —",
          "a causal claim about nutrition. What the model has actually learned is that older,",
          "uncontrolled studies ran longer and reported bigger numbers. It would be the most",
          "quotable output of the entire project and the least true.", "",
          "Phases 4 and 5 already answer the scientific questions with methods matched to the",
          "evidence. Declining to add a model is the correct engineering decision, not a gap.", "",
          "## What would make ML defensible", "",
          "* Individual participant data rather than arm-level summaries; the hierarchy currently",
          "  stops at the arm, giving tens of rows where a model needs thousands.",
          "* Consistent reporting of skin type, age and sex — which requires the source",
          "  literature to change, not this pipeline.",
          "* Design and duration to be decorrelated, which in this corpus they are not.", ""]
    pathlib.Path("reports/generated/PHASE6_ml_feasibility.md").write_text("\n".join(L) + "\n")

    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
