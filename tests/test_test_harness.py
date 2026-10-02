"""Tests for the harness itself -- which database the suite is allowed to write to.

These run without a database: resolve_test_dsn takes its environment as an argument
precisely so the rules can be checked without a live server or a mutated os.environ.
"""
from __future__ import annotations

import os

import pytest
from conftest import ANALYSIS_DSN_DEFAULT, resolve_test_dsn


def test_returns_the_configured_test_dsn():
    assert resolve_test_dsn({"NPI_TEST_DSN": "dbname=npi_test"}) == "dbname=npi_test"


@pytest.mark.parametrize("env", [
    {},                                             # nothing set at all
    {"NPI_TEST_DSN": ""},                           # set but empty
    {"NPI_TEST_DSN": "   "},                        # set to whitespace
    {"NPI_DSN": "dbname=npi_dev"},                  # analysis DSN set, test DSN not
])
def test_missing_test_dsn_raises_instead_of_defaulting(env):
    """The regression this guard exists for.

    The old code defaulted to dbname=npi_dev, so an unset variable silently aimed the
    data-invariant tests at the development database. Failing loudly is the whole point;
    anything that looks like 'not configured' must raise.
    """
    with pytest.raises(RuntimeError, match="NPI_TEST_DSN is not set"):
        resolve_test_dsn(env)


def test_refuses_the_analysis_database_when_it_is_explicit():
    with pytest.raises(RuntimeError, match="same database"):
        resolve_test_dsn({"NPI_TEST_DSN": "dbname=npi_live", "NPI_DSN": "dbname=npi_live"})


def test_refuses_the_analysis_database_when_it_is_only_the_default():
    """NPI_DSN unset still means npi_dev -- every entry point defaults to it."""
    assert ANALYSIS_DSN_DEFAULT == "dbname=npi_dev"
    with pytest.raises(RuntimeError, match="same database"):
        resolve_test_dsn({"NPI_TEST_DSN": "dbname=npi_dev"})


def test_compares_the_database_not_the_dsn_string():
    """Same database reached by a different spelling is still the same database."""
    with pytest.raises(RuntimeError, match="same database"):
        resolve_test_dsn({
            "NPI_TEST_DSN": "postgresql://postgres@localhost:5432/npi_dev",
            "NPI_DSN": "host=localhost user=postgres dbname=npi_dev",
        })


def test_distinct_databases_on_one_server_are_allowed():
    dsn = "host=localhost user=postgres dbname=npi_test"
    assert resolve_test_dsn({"NPI_TEST_DSN": dsn, "NPI_DSN": "host=localhost dbname=npi_dev"}) == dsn


def test_unparseable_dsn_is_passed_through_for_psycopg2_to_report():
    """Not this function's error to raise -- psycopg2.connect says it far better."""
    assert resolve_test_dsn({"NPI_TEST_DSN": "not a dsn"}) == "not a dsn"


def test_snapshot_is_taken_before_test_modules_can_repoint_the_analysis_dsn():
    """tests/test_api.py:18 sets NPI_DSN to the test DSN so the imported API uses fixtures.

    Reading os.environ at call time therefore compared the test database against itself and
    refused to run the whole DB-backed suite. The analysis DSN is snapshotted at conftest
    import instead, which pytest guarantees happens before any test module is imported.
    """
    import conftest

    assert conftest._ANALYSIS_DSN_AT_IMPORT != "", "snapshot must be populated at import"
    # The live process is mid-suite, so test_api.py has already mutated os.environ. A
    # resolve with no explicit env must still succeed rather than see its own DSN.
    if os.environ.get("NPI_TEST_DSN"):
        assert resolve_test_dsn() == os.environ["NPI_TEST_DSN"].strip()
