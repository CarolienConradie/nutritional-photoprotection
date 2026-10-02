# Facts to update in the portfolio entries

Every "now" value below was verified on the `levelup/nutritional-photoprotection` branch on
2026-10-01. Nothing here has been changed in either file — this is the list, not the edit.

Two of these were already wrong **before** this push and are not caused by it: the test
count, and several facts in the project-directory entry that predate the audit merge.

---

## `~/Documents/vibe-projects/developer-portfolio/src/data/projects.ts`

Slug `nutritional-photoprotection`.

| Field | Currently says | Should say |
|---|---|---|
| `stack` → Testing | "pytest — 100 tests against a live Postgres test database" | **226 tests across 11 files**, none skipped. Add that `NPI_TEST_DSN` is required and refuses to resolve to the analysis database. |
| `stack` → CI/CD | "GitHub Actions — pytest against a fresh Postgres · dashboard oxlint + type-checked build" | Add **ruff + mypy** (both gate CI) and the **monthly living-review workflow** that opens a pull request. |
| `stack` → Hosting | "Runs locally (PostgreSQL 14+, Python 3.12+, Node 22+)" | Still accurate — **nothing is published**. Optionally note the dashboard can now be exported to static JSON and served without a server. |
| `impact` | three items | Consider replacing the weakest with: *"The design gradient holds in all 10 leave-one-trial-out runs — the headline finding is not carried by any single study."* |
| `summary` | "...2,117 PubMed records..." | Accurate for the corpus, but the search now reaches **2,328**; 211 records remain unscreened. Either leave it or say "2,117 screened, 211 more now reachable". |
| `summary` | "Cochrane RoB 2 / ROBINS-I risk-of-bias grading" | **Wrong — change this.** No formal assessment was carried out; the tables for it are empty and no code reads them. Say "structural risk-of-bias appraisal informed by RoB 2 and ROBINS-I". |
| `learned` | the random-forest story | Still the best answer. Optionally add that the same instinct is now automated: the gradient is re-tested by dropping each trial. |

## `~/Documents/vibe-projects/project-directory/src/data/projects.ts`

Slug `nutritional-photoprotection`. This entry has drifted furthest.

| Field | Currently says | Should say |
|---|---|---|
| `testing` | "pytest — 100 tests across 4 files (99 pass, 1 skips on an empty database)" | **226 tests across 11 files, none skipped.** The skip is gone; CI loads fixtures. |
| `linting` | "Oxlint (frontend only)", "No Python linter" | **Wrong.** `ruff` and `mypy` both gate CI, configured in `pyproject.toml`. |
| `packageManager` | "pip (requirements.txt, unpinned)" | **Wrong.** Deliberately **pinned** — an unpinned scikit-learn moved the Phase 6 R² from 0.537 to 0.539 between runs on identical data. |
| `ci` → triggers | "push to main + PRs to main" | **Every push on every branch**, with `concurrency` cancelling superseded runs. |
| `ci` → jobs | backend + frontend | Backend also runs **ruff and mypy** before pytest, and loads two SQL fixtures. Add the second workflow: **`living-review.yml`**, monthly + `workflow_dispatch`. |
| `versionControl` | "Git — main only" | Branch-per-change with pull requests (PR #1 merged the audit). |
| `frontend` → React Router | "9 pages" | 9 routes plus a catch-all redirect; 8 page components (`Nutrients` serves both fatty acids and antioxidants). |
| `backend` → FastAPI | "read-only, every endpoint is a SQL query or JSON read" | Still true. **13 endpoints** now, including `/api/robustness`. |
| `deploy` | "Local uvicorn" + "No hosted deployment" | Still accurate. Optionally add "static export available (`build:static` + `export_static_api.py`), not published". |
| `description` | "...machine-learning feasibility..." | Accurate. Consider adding that the review re-runs itself monthly. |
| `highlights` | three items | Add: *"A monthly job re-runs the search and opens a PR — its first run found 211 unscreened records the corpus had missed."* |

---

## Things to be careful not to overclaim

* **Do not say the dashboard is live or published.** It is built and verified locally only.
* **Do not say RoB 2 / ROBINS-I were applied.** They informed which domains the structural
  appraisal looks at. `lit.rob_assessments` holds zero rows by design.
* **Do not describe the 211 records as new findings.** Only 11 were published in the last two
  years; the rest are a retrieval backlog from an uncapped search.
* **Do not quote the design-gradient percentages as stable.** The ordering is robust across
  all 10 leave-one-out runs; the single-arm median moves between +50.3% and +94.1%.
