"""Every endpoint answers, and answers safely at its boundaries.

api/main.py had no tests at all, which is how a negative `limit` reached PostgreSQL as
`LIMIT -1` and a missing report file became an HTTP 200 carrying `{}`.

These run against whatever database NPI_TEST_DSN points at. They assert shape and status,
never particular evidence values, so they pass on an empty schema and on a populated one.
"""
import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

# api.main reads its DSN at import time.
os.environ.setdefault("NPI_DSN", os.environ.get("NPI_TEST_DSN", "dbname=npi_dev"))
os.environ["NPI_DSN"] = os.environ.get("NPI_TEST_DSN", os.environ["NPI_DSN"])

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)

LIST_ENDPOINTS = ["/api/effects", "/api/trials", "/api/design-gradient",
                  "/api/nutrients", "/api/foods", "/api/foods/combined",
                  "/api/nutrient-outcomes"]
DICT_ENDPOINTS = ["/api/overview", "/api/molecular", "/api/population", "/api/robustness"]


@pytest.mark.parametrize("path", LIST_ENDPOINTS)
def test_list_endpoints_return_a_json_array(path):
    r = client.get(path)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)


@pytest.mark.parametrize("path", DICT_ENDPOINTS)
def test_dict_endpoints_return_a_json_object(path):
    r = client.get(path)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), dict)


def test_overview_exposes_every_headline_count():
    body = client.get("/api/overview").json()
    for key in ("records_screened", "trials", "publications", "participants",
                "outcomes", "provenance_rows", "controlled_effects", "inflation_avoided"):
        assert key in body, f"/api/overview lost {key}"
        assert isinstance(body[key], int)


@pytest.mark.parametrize("path", ["/api/foods", "/api/foods/combined"])
@pytest.mark.parametrize("limit", [-1, 0, -100])
def test_nonpositive_limit_is_rejected_not_passed_to_postgres(path, limit):
    """`min(limit, 200)` clamped the ceiling but not the floor, so LIMIT -1 reached
    PostgreSQL and raised InvalidRowCountInLimitClause as an unhandled 500."""
    r = client.get(path, params={"limit": limit})
    assert r.status_code == 422, f"expected a validation error, got {r.status_code}"


@pytest.mark.parametrize("path", ["/api/foods", "/api/foods/combined"])
def test_oversized_limit_is_rejected_rather_than_silently_truncated(path):
    assert client.get(path, params={"limit": 10_000}).status_code == 422


def test_foods_search_is_parameterised_not_interpolated():
    r = client.get("/api/foods", params={"nutrient": "EPA'; DROP TABLE ref.foods; --"})
    assert r.status_code == 200
    assert r.json() == []
    # The table is still there.
    assert client.get("/api/foods", params={"nutrient": "EPA"}).status_code == 200


def test_a_missing_report_is_an_error_not_an_empty_success(monkeypatch):
    """_report() returned {} for an absent file, so /api/grades answered 200 with {}.
    The dashboard's `if (!data)` guard passes on {} because {} is truthy, and the page
    then crashed on data.grades.map(). A missing report must not look like success."""
    import api.main as main
    monkeypatch.setattr(main, "ROOT", pathlib.Path("/nonexistent-root-for-test"))
    r = client.get("/api/grades")
    assert r.status_code == 503, f"expected 503, got {r.status_code}: {r.text}"
    assert "detail" in r.json()


def test_robustness_endpoint_serves_the_leave_one_out_result():
    """The dashboard renders "holds"/"breaks" per trial, so the shape has to be there."""
    r = client.get("/api/robustness")
    assert r.status_code == 200, r.text
    body = r.json()
    assert {"full", "runs", "holds_everywhere", "method"} <= set(body)
    assert len(body["full"]["strata"]) == 3
    for run in body["runs"]:
        assert {"dropped", "dropped_arms", "survives", "gradient"} <= set(run)
        # A stratum with no arms must report a null median, never a number, or the UI
        # would print an ordering it cannot support.
        for stratum in run["gradient"]["strata"]:
            assert (stratum["median"] is None) == (stratum["n_arms"] == 0)
