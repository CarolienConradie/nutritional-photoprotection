"""NPI evidence API — read-only views over the PostgreSQL evidence database.

Every endpoint is a query. Nothing is computed here that is not already in the database or
in reports/generated/, so the dashboard cannot drift from the analysis.
"""
from __future__ import annotations

import json
import os
import pathlib

import psycopg2
import psycopg2.extras
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

DSN = os.environ.get("NPI_DSN", "dbname=npi_dev")
ROOT = pathlib.Path(__file__).resolve().parents[1]
STATIC = pathlib.Path(__file__).resolve().parent / "static"

app = FastAPI(title="Nutritional Photoprotection Intelligence",
              description="Read-only evidence API. Not medical advice.")


def q(sql: str, params=None) -> list[dict]:
    with psycopg2.connect(DSN) as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(r) for r in cur.fetchall()]


def _report(name: str) -> dict:
    p = ROOT / "reports" / "generated" / name
    return json.loads(p.read_text()) if p.exists() else {}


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
    return {"contrasts": r.get("contrasts", {}), "enrichment_up": r.get("enrichment_up", []),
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


app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
def index():
    return FileResponse(str(STATIC / "index.html"))
