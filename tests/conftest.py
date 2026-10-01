"""Shared pytest fixtures, and the guard that decides which database the suite may touch.

The DB-backed tests in this suite INSERT. They do it inside a transaction the `cur`
fixture always rolls back, but a rollback is a promise about the happy path: an
interpreter killed mid-test, a fixture that opens its own connection, or a future test
that forgets the fixture all leave writes behind. So the target database is chosen
explicitly and never inferred.
"""
from __future__ import annotations

import os
from collections.abc import Mapping

import psycopg2
import pytest

# Every entry point in the project resolves the analysis database this way -- api/main.py:23
# and each loader and report generator under src/ and scripts/. The test harness needs the
# same expression so it can refuse to point the suite at it.
ANALYSIS_DSN_DEFAULT = "dbname=npi_dev"

# Snapshotted at import, not read at call time. tests/test_api.py:18 repoints NPI_DSN at the
# test database on purpose, so the API it imports talks to the fixtures instead of the real
# evidence. pytest imports this conftest before any test module, so the value captured here
# is the operator's -- reading os.environ later would compare the test DSN against itself and
# refuse to run.
_ANALYSIS_DSN_AT_IMPORT = os.environ.get("NPI_DSN") or ANALYSIS_DSN_DEFAULT

_UNSET = """\
NPI_TEST_DSN is not set, so there is no test database to run against.

The DB-backed tests insert evidence and roll it back, so they need a database that is
expendable -- not the one holding your analysis. Create one and point the suite at it:

    createdb npi_test
    psql -d npi_test -f db/schema.sql
    psql -d npi_test -f db/seed_reference.sql
    for m in db/migrations/*.sql; do psql -d npi_test -f "$m"; done
    psql -d npi_test -f db/fixture_discovery.sql
    psql -d npi_test -f db/fixture_phase1_trials.sql

    export NPI_TEST_DSN='dbname=npi_test'

This used to default to dbname=npi_dev. That silently ran the data-invariant tests
against the development database, so they asserted against whatever happened to be
loaded there rather than against the fixtures -- and the suite's result depended on the
state of a database nobody had reloaded. CI always set the variable, so CI stayed green
while a fresh clone failed."""

_SAME_AS_ANALYSIS = """\
NPI_TEST_DSN and the analysis database are the same database ({name!r}).

The suite would insert into the database your reports are generated from. Point
NPI_TEST_DSN at a separate, expendable database -- see db/schema.sql for the setup."""


def _dbname(dsn: str) -> str | None:
    """The database a DSN names, or None if it cannot be parsed.

    psycopg2 understands both the keyword form (`dbname=x`) and URIs, which is why this
    defers to it rather than splitting on '='. An unparseable DSN is not this function's
    error to raise: psycopg2.connect will report it far better a moment later.
    """
    try:
        return psycopg2.extensions.parse_dsn(dsn).get("dbname")
    except psycopg2.ProgrammingError:
        return None


def resolve_test_dsn(env: Mapping[str, str] | None = None) -> str:
    """Return the DSN the suite may write to, or raise explaining how to set one.

    Takes `env` so the rules are testable without mutating the process environment.
    """
    if env is None:
        env = {**os.environ, "NPI_DSN": _ANALYSIS_DSN_AT_IMPORT}

    dsn = (env.get("NPI_TEST_DSN") or "").strip()
    if not dsn:
        raise RuntimeError(_UNSET)

    analysis = env.get("NPI_DSN") or ANALYSIS_DSN_DEFAULT
    test_name, analysis_name = _dbname(dsn), _dbname(analysis)
    # Only refuse on a confident match. If either side will not parse, psycopg2 is about to
    # say so with a better message than a guess from here.
    if test_name is not None and test_name == analysis_name:
        raise RuntimeError(_SAME_AS_ANALYSIS.format(name=test_name))

    return dsn


@pytest.fixture(scope="session")
def conn():
    c = psycopg2.connect(resolve_test_dsn())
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
