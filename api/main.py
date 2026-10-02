"""NPI evidence API — read-only views over the PostgreSQL evidence database.

Every endpoint is a query. Nothing is computed here that is not already in the database or
in reports/generated/, so the dashboard cannot drift from the analysis.

This service is JSON only. The dashboard is the React app in frontend/, which proxies /api
here; serving a second, hand-written copy of the UI from this process is exactly the drift
the module docstring above is about.
"""
from __future__ import annotations

import contextlib
import json
import os
import pathlib
from typing import Annotated

import psycopg2
import psycopg2.extras
import psycopg2.pool
from fastapi import FastAPI, HTTPException, Query

DSN = os.environ.get("NPI_DSN", "dbname=npi_dev")
ROOT = pathlib.Path(__file__).resolve().parents[1]

# One pool for the process. `with psycopg2.connect(...)` commits the transaction but does
# NOT close the connection -- conn.closed stays 0 -- so the previous code opened a fresh
# backend on every query and left it to the garbage collector, twice per request on the
# endpoints that run two queries.
_pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=8, dsn=DSN)


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    _pool.closeall()


app = FastAPI(title="Nutritional Photoprotection Intelligence",
              description="Read-only evidence API. Not medical advice.",
              lifespan=lifespan)


def q(sql: str, params=None) -> list[dict]:
    conn = _pool.getconn()
    try:
        with conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(r) for r in cur.fetchall()]
    finally:
        _pool.putconn(conn)


def _report(name: str) -> dict:
    """Read a generated report, or fail loudly.

    Returning {} for an absent file made a missing report indistinguishable from an empty
    one: the endpoint answered 200, and because {} is truthy the dashboard's `if (!data)`
    guard passed and the page then crashed dereferencing a key that was never there.
    """
    p = ROOT / "reports" / "generated" / name
    if not p.exists():
        raise HTTPException(
            status_code=503,
            detail=f"{name} has not been generated yet; run the scripts that write "
                   f"reports/generated/ before querying this endpoint.")
    return json.loads(p.read_text())


@app.get("/api/overview")
def overview():
    stats = q("""
        SELECT (SELECT count(*) FROM lit.records)                      AS records_screened,
               (SELECT count(*) FROM lit.screening_decisions
                 WHERE decision='include')                             AS core_candidates,
               (SELECT count(*) FROM lit.trial_families)               AS trials,
               (SELECT count(*) FROM lit.studies
                 WHERE trial_family_id IS NOT NULL)                    AS publications,
               (SELECT coalesce(sum(n_randomised),0)
                  FROM lit.trial_families)                             AS participants,
               (SELECT count(*) FROM lit.outcomes)                     AS outcomes,
               (SELECT count(*) FROM lit.value_provenance)             AS provenance_rows,
               (SELECT count(*) FROM lit.effect_sizes
                 WHERE measure='hedges_g')                             AS controlled_effects,
               (SELECT count(*) FROM mol.datasets)                     AS geo_datasets
    """)[0]
    stats["inflation_avoided"] = q("""
        SELECT coalesce(sum(tf.n_randomised),0) AS n FROM lit.studies s
        JOIN lit.trial_families tf USING (trial_family_id)""")[0]["n"]
    return stats


@app.get("/api/effects")
def effects():
    return q("""
        SELECT tf.family_key, es.value, es.ci_low, es.ci_high,
               es.n_comparison, es.n_reference, es.assumptions,
               ca.arm_key AS active_arm, ra.arm_key AS comparator_arm
        FROM lit.effect_sizes es
        JOIN lit.trial_families tf USING (trial_family_id)
        JOIN lit.study_arms ca ON ca.arm_id = es.comparison_arm_id
        LEFT JOIN lit.study_arms ra ON ra.arm_id = es.reference_arm_id
        WHERE es.measure='hedges_g' ORDER BY es.value DESC""")


@app.get("/api/trials")
def trials():
    return q("""
        SELECT tf.family_key, tf.family_label, tf.design, tf.n_randomised, tf.country,
               count(DISTINCT s.study_id) AS publications,
               count(DISTINCT a.arm_id)   AS arms,
               bool_or(ic.is_multi_component) AS confounded,
               string_agg(DISTINCT s.pubmed_id, ', ' ORDER BY s.pubmed_id) AS pmids
        FROM lit.trial_families tf
        LEFT JOIN lit.studies s   ON s.trial_family_id = tf.trial_family_id
        LEFT JOIN lit.study_arms a ON a.trial_family_id = tf.trial_family_id
        LEFT JOIN lit.intervention_confounding ic ON ic.arm_id = a.arm_id
        GROUP BY 1,2,3,4,5 ORDER BY tf.family_key""")


@app.get("/api/design-gradient")
def design_gradient():
    return _report("phase4_effects.json").get("uncontrolled", [])


@app.get("/api/robustness")
def robustness():
    """Does the design gradient survive dropping any one trial?

    Leave-one-trial-out on the three stratum medians, not a leave-one-out meta-analysis:
    the synthesis computes no pooled estimate to perturb. See src/meta_analysis/robustness.py
    """
    return _report("phase4_robustness.json")


@app.get("/api/molecular")
def molecular():
    r = _report("phase5_molecular.json")
    top = q("""
        SELECT gene_symbol, log_fold_change, adjusted_p_value
        FROM mol.differential_expression
        WHERE contrast='C1_irradiated_vs_unirradiated' AND adjusted_p_value < 0.05
        ORDER BY log_fold_change DESC LIMIT 12""")
    bottom = q("""
        SELECT gene_symbol, log_fold_change, adjusted_p_value
        FROM mol.differential_expression
        WHERE contrast='C1_irradiated_vs_unirradiated' AND adjusted_p_value < 0.05
        ORDER BY log_fold_change ASC LIMIT 8""")
    return {"dataset": r.get("dataset"), "samples": r.get("samples"),
            "contrasts": r.get("contrasts", {}), "enrichment_up": r.get("enrichment_up", []),
            # The vitamin D positive control. Served so the dashboard can state CYP24A1's
            # result rather than carrying it as a hardcoded sentence.
            "positive_control": r.get("positive_control", []),
            "top_up": top, "top_down": bottom}


@app.get("/api/replication")
def replication():
    """Does the GSE86406 UV signature reproduce on independent cohorts and platforms?"""
    return _report("phase5b_replication.json")


@app.get("/api/grades")
def grades():
    """Evidence grade for every conclusion. Criteria: docs/evidence_grading.md"""
    return _report("evidence_grades.json")


@app.get("/api/nutrients")
def nutrients():
    return q("""
        SELECT c.nutrient_code, n.nutrient_class,
               count(DISTINCT a.trial_family_id) AS trials,
               count(*) FILTER (WHERE c.daily_dose_original_value IS NOT NULL) AS dose_reported
        FROM lit.intervention_components c
        JOIN ref.nutrients n USING (nutrient_code)
        JOIN lit.interventions i USING (intervention_id)
        JOIN lit.study_arms a USING (arm_id)
        GROUP BY 1,2 ORDER BY 3 DESC, 1""")


@app.get("/api/foods")
def foods(nutrient: str = "EPA",
          limit: Annotated[int, Query(ge=1, le=200)] = 25,
          search: str | None = None):
    """Top foods per 100 g for a nutrient, optionally filtered by name."""
    return q("""
        SELECT f.description, f.food_category, fn.nutrient_code,
               fn.amount_per_100g, fn.unit
        FROM ref.food_nutrients fn JOIN ref.foods f USING (fdc_id)
        WHERE fn.nutrient_code = %s
          AND (%s IS NULL OR f.description ILIKE '%%' || %s || '%%')
        ORDER BY fn.amount_per_100g DESC LIMIT %s""",
        (nutrient, search, search, limit))


@app.get("/api/foods/combined")
def foods_combined(limit: Annotated[int, Query(ge=1, le=100)] = 20):
    """Foods ranked by combined EPA+DHA, with the daily portion matching a 4 g/day trial dose."""
    return q("""
        SELECT f.description, f.food_category,
               sum(fn.amount_per_100g) AS epa_dha_g_per_100g,
               round(100 * 4.0 / nullif(sum(fn.amount_per_100g), 0)) AS grams_for_4g_dose
        FROM ref.food_nutrients fn JOIN ref.foods f USING (fdc_id)
        WHERE fn.nutrient_code IN ('EPA','DHA')
        GROUP BY 1,2 HAVING sum(fn.amount_per_100g) > 0
        ORDER BY 3 DESC LIMIT %s""", (limit,))


@app.get("/api/population")
def population():
    """NHANES intake percentiles beside the doses used in the trials."""
    intake = q("""SELECT p.*, n.display_name, n.nutrient_class
                  FROM ref.population_intake p JOIN ref.nutrients n USING (nutrient_code)
                  ORDER BY n.nutrient_class, p.nutrient_code""")
    doses = q("""
        SELECT c.nutrient_code, tf.family_key, c.daily_dose_std_value AS dose,
               c.daily_dose_std_unit AS unit
        FROM lit.intervention_components c
        JOIN lit.interventions i USING (intervention_id)
        JOIN lit.study_arms a USING (arm_id)
        JOIN lit.trial_families tf USING (trial_family_id)
        WHERE c.daily_dose_std_value IS NOT NULL AND a.arm_role <> 'placebo_control'
        ORDER BY c.nutrient_code, c.daily_dose_std_value DESC""")
    return {"intake": intake, "trial_doses": doses}


@app.get("/api/nutrient-outcomes")
def nutrient_outcomes(cls: str | None = None):
    """Arms grouped by nutrient class, with their MED change. Powers the nutrient pages."""
    return q("""
        WITH ep AS (
          SELECT a.arm_id, tf.family_key, a.arm_key, a.arm_role, tf.design,
                 max(o.std_value) FILTER (WHERE o.timepoint_label='baseline')  AS med_baseline,
                 max(o.std_value) FILTER (WHERE o.timepoint_label<>'baseline') AS med_post
          FROM lit.outcomes o
          JOIN lit.study_arms a USING (arm_id)
          JOIN lit.trial_families tf USING (trial_family_id)
          WHERE o.outcome_domain='erythema_threshold' AND o.use_in_synthesis
          GROUP BY 1,2,3,4,5)
        SELECT ep.*, string_agg(DISTINCT c.nutrient_code, '+' ORDER BY c.nutrient_code) AS nutrients,
               string_agg(DISTINCT n.nutrient_class, ',') AS classes,
               CASE WHEN ep.med_baseline > 0
                    THEN round(((ep.med_post-ep.med_baseline)/ep.med_baseline*100)::numeric,1)
               END AS pct_change
        FROM ep
        LEFT JOIN lit.interventions i ON i.arm_id = ep.arm_id
        LEFT JOIN lit.intervention_components c ON c.intervention_id = i.intervention_id
        LEFT JOIN ref.nutrients n ON n.nutrient_code = c.nutrient_code
        WHERE (%s IS NULL OR n.nutrient_class = %s)
        GROUP BY ep.arm_id, ep.family_key, ep.arm_key, ep.arm_role, ep.design,
                 ep.med_baseline, ep.med_post
        ORDER BY pct_change DESC NULLS LAST""", (cls, cls))
