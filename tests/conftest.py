import os

import psycopg2
import pytest

DSN = os.environ.get("NPI_TEST_DSN", "dbname=npi_dev")


@pytest.fixture(scope="session")
def conn():
    c = psycopg2.connect(DSN)
    yield c
    c.close()


@pytest.fixture
def cur(conn):
    """Each test runs inside a transaction that is always rolled back."""
    conn.rollback()
    with conn.cursor() as c:
        yield c
    conn.rollback()


@pytest.fixture
def trial(cur):
    """Build a self-contained two-arm trial with two publications.

    Created inside the test transaction and rolled back afterwards, so the schema tests
    are independent of whatever evidence happens to be loaded in the database.
    Mirrors the real rhodes_2003 shape: one trial, one primary report, one companion.
    """
    cur.execute("""
        INSERT INTO lit.trial_families (family_key, family_label, design, n_randomised)
        VALUES ('testfam_2003','Test trial','rct_parallel',42) RETURNING trial_family_id
    """)
    tf = cur.fetchone()[0]

    ids = {"trial_family_id": tf, "studies": {}, "arms": {}, "protocols": {}}
    for pmid, role in [("T12771037", "primary_outcome_report"), ("T15362934", "companion_report")]:
        cur.execute("""INSERT INTO lit.studies (trial_family_id, report_role, title, pubmed_id)
                       VALUES (%s,%s,%s,%s) RETURNING study_id""",
                    (tf, role, f"Test publication {pmid}", pmid))
        ids["studies"][pmid] = cur.fetchone()[0]

    for key, role, n in [("t_active", "active_intervention", 21),
                         ("t_comparator", "active_comparator", 21)]:
        cur.execute("""INSERT INTO lit.study_arms
                       (trial_family_id, arm_key, arm_label, arm_role, n_allocated, n_analysed,
                        population_type)
                       VALUES (%s,%s,%s,%s,%s,%s,'healthy_volunteer') RETURNING arm_id""",
                    (tf, key, key, role, n, n))
        ids["arms"][key] = cur.fetchone()[0]

    cur.execute("""INSERT INTO lit.uv_protocols
                   (trial_family_id, protocol_key, source_type, erythema_scoring, reading_time_hours)
                   VALUES (%s,'t_ssr','solar_simulated','visual_med_24h',24) RETURNING protocol_id""",
                (tf,))
    ids["protocols"]["t_ssr"] = cur.fetchone()[0]

    # Baseline and endpoint MED, reported by the PRIMARY publication only.
    for tp, val, sd in [("baseline", 36, 10), ("3 months", 49, 16)]:
        cur.execute("""
            INSERT INTO lit.outcomes
                (arm_id, reported_in_study_id, protocol_id, outcome_domain, outcome_name,
                 timepoint_label, value_type, original_value, original_unit, std_value, std_unit,
                 conversion_method, dispersion_type, dispersion_value, n_analysed, use_in_synthesis)
            VALUES (%s,%s,%s,'erythema_threshold','MED',%s,'mean',%s,'mJ/cm2',%s,'J/m2',
                    'ref.unit_conversions mJ/cm2->J/m2','sd',%s,21,true)
        """, (ids["arms"]["t_active"], ids["studies"]["T12771037"], ids["protocols"]["t_ssr"],
              tp, val, val * 10, sd))

    cur.execute("""INSERT INTO lit.interventions (arm_id, intervention_type, product_name)
                   VALUES (%s,'isolated_supplement','Test EPA') RETURNING intervention_id""",
                (ids["arms"]["t_active"],))
    ids["intervention_id"] = cur.fetchone()[0]
    cur.execute("""INSERT INTO lit.intervention_components
                   (intervention_id, nutrient_code, daily_dose_original_value,
                    daily_dose_original_unit, daily_dose_std_value, daily_dose_std_unit,
                    conversion_method)
                   VALUES (%s,'EPA',4,'g/day',4,'g/day','identity')""", (ids["intervention_id"],))
    return ids
