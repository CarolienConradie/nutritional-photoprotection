# Nutritional Photoprotection Intelligence

Evidence synthesis on nutrition and resistance to UV-induced skin damage — what the human evidence actually says.

[![CI](https://github.com/CarolienConradie/nutritional-photoprotection/actions/workflows/ci.yml/badge.svg)](https://github.com/CarolienConradie/nutritional-photoprotection/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

An end-to-end evidence synthesis: systematic literature discovery, a provenance-tracked
extraction database, a stratified statistical synthesis, molecular analysis of human skin UV
transcriptomes, and a nine-page dashboard — with every conclusion graded for how much it is
actually worth.

![Conclusions page](docs/screenshots/conclusions.png)

---

## Highlights

Measured, not asserted. Every number here was reproduced by running the thing it describes.

| | |
|---|---|
| **226 tests, none skipped** | Up from 137, of which one failed on a fresh clone because the suite silently wrote to the *development* database. `NPI_TEST_DSN` is now required and refuses to resolve to the analysis database. |
| **The headline finding survives removal** | The design gradient holds in **all 10** leave-one-trial-out runs, with no stratum emptied. Dropped by trial family, never by publication. The direction is robust; the magnitude is not, and the report says which. |
| **The review re-runs itself** | A monthly Action re-executes the 20 pre-registered queries and opens a pull request. A live run takes **23 seconds** and ~20 requests, because the 2,117-PMID baseline is committed and only unseen records are fetched. |
| **It found a real gap on its first run** | 211 records the corpus had never screened — but only 11 published in the last two years. Lifting the ESearch cap uncapped three queries (519 vs 500, 507 vs 300, 308), and the corpus was never re-run. The report calls that a retrieval backlog, not new literature. |
| **Database drift is now detectable** | `check_db_freshness.py` caught `npi_dev` sitting at exactly the pre-fix state: 2,128 records against the corpus's 2,117, and 67.3% evidence-term coverage against the 99.0% a merged commit had established. |
| **The dashboard runs without a server** | 26 JSON files, 523 KB, exported by driving the real FastAPI app in-process so the output cannot drift from the API. Verified against `frontend/dist` with no API process running. |
| **Three documentation claims corrected** | The README claimed Cochrane RoB 2 and ROBINS-I assessments that no code performs and no table holds; that `pytest tests -q` passes on a clone; and that every dashboard figure is a live query. All three now say what is true. |

Two findings that made the project *less* flattering and are reported anyway: the corpus
under-recalls its own search, and no formal risk-of-bias assessment was ever carried out.
Both are in [`docs/limitations.md`](docs/limitations.md).

## The research question

Can dietary fatty-acid composition and antioxidant status influence human UV resilience,
particularly resistance to UV-induced erythema?

**Minimal erythema dose (MED)** — the smallest UV dose producing just-visible redness at 24 hours
— is the primary outcome. Secondary questions: does lower linoleic-acid exposure or a lower
omega-6:omega-3 ratio associate with greater UV tolerance? Do nutritional interventions change
biological responses to UV even when they do not change the sunburn threshold?

The project was built to **falsify hypotheses, not to confirm a diet**. It does not assume that
seed oils are harmful, that omega-3 is protective, or that diet can replace sunscreen.

## Why this matters

The claim that industrial seed oils make people burn more easily circulates widely and is rarely
checked against the trials. It is a testable claim. Establishing what evidence exists — and
where it runs out — is more useful than another opinion, in either direction.

## Hypotheses

| | Hypothesis | Verdict |
|---|---|---|
| **H1** | Higher EPA/DHA exposure increases MED | **Very limited** — no computable controlled effect |
| **H2** | Higher linoleic-acid exposure lowers MED | **Insufficient evidence** — no such trial exists |
| **H3** | Antioxidant intake increases UV tolerance | **Limited** — 2 of 5 clean effects exclude zero, both caveated |
| **H4** | Omega-3 effect depends on omega-6 exposure | **Insufficient evidence** — untestable |
| **H5** | Nutrients alter UV biology without changing erythema | **Conflicting** |
| **H6** | Dose-response between intervention and MED | **Insufficient evidence** — doses largely unreported |

Full reasoning: [`reports/generated/EVIDENCE_GRADES.md`](reports/generated/EVIDENCE_GRADES.md).

---

## Key findings

**1. The seed-oil hypothesis is not testable with existing human data.**
A dedicated search returned **zero** human trials manipulating dietary linoleic acid and
measuring erythema. Not weak evidence — no evidence. That is a finding, not a gap to be papered
over by widening inclusion criteria.

**2. Reported benefit shrinks as study design improves.**

| Design stratum | Arms | Median MED change |
|---|---|---|
| Single-arm, uncontrolled | 3 | **+70.7%** |
| Active arm of a controlled trial | 8 | **+15.3%** |
| Control arm of a controlled trial | 4 | **−1.5%** |

This survived every addition of new data, and a machine-learning model independently
rediscovered it (see finding 6). It also survives **removal**: dropping each of the 10 trials
in turn and recomputing the three medians keeps the ordering in **all 10 runs**, with no
stratum emptied ([`PHASE4_robustness.md`](reports/generated/PHASE4_robustness.md)). The
*direction* is robust; the *magnitude* is not — the single-arm median moves between +50.3%
and +94.1% across those runs, because that stratum holds only three arms.

![Design gradient](reports/figures/fig2_design_gradient.png)

**3. Only six controlled effects are computable at all**, from five trials. Two of five
approximation-free estimates exclude zero — `almond_2021` (g = +1.02) and `pomegranate_2019`
extract (g = +0.71) — and each carries a specific design caveat: a baseline skin-type imbalance,
and open-label assessment with a placebo arm whose MED *fell*.

**4. Trial doses are pharmacological, not dietary.**
NHANES median EPA+DHA intake is **0.012 g/day**; the omega-3 trials gave **1.4–4.0 g/day** of
EPA+DHA. The highest dose is roughly **333×** the median and above the 99th percentile (2.7 g/day).
Matching a 4 g/day dose means eating **203 g of farmed Atlantic salmon every day**.

**5. UV moves 1,960 probes. Oral vitamin D moves none.**
In GSE86406 — the only human dataset pairing an oral nutrient with a UV challenge and a
transcriptome — the UV response is overwhelming and reproduces on two independent cohorts. The
vitamin D arm shows nothing, **including `CYP24A1`**, its own canonical target gene, which is the
positive control for the supplement having reached the skin at all.

![UV signature replication](reports/figures/fig5_uv_signature_replication.png)

The UV signature **collapses to chance when the same dose is delivered through sunscreen** (49.4%)
or below the erythema threshold (44.8%) — so it is UV biology, not a batch effect, which makes
the nutrient null more informative rather than less.

**6. A model beat the mean, and that was the problem.**
A random forest reached R² = 0.54 under leave-one-study-out validation. Ablation showed the
signal was `duration_days` and `is_controlled` — study *design*, not biology. Its top feature
would publish as *"longer supplementation produces greater photoprotection"*, when what it
learned is that older uncontrolled studies ran longer and reported bigger numbers. **No model is
reported.**

**7. Five publications, two trials.** Companion papers are grouped under the experiment they
describe. Counting publications would have inflated this evidence base from **569 participants to
819**.

## What we do not know

* Whether dietary linoleic acid affects UV sensitivity — the trial has not been done.
* Whether omega-3 raises MED in a controlled comparison — not one fatty-acid trial yields a
  computable between-arm effect.
* Whether nutrients act below the erythema threshold — `kendall_2019` found lipid-mediator
  changes with no erythema change, so effects can exist that MED cannot see.
* Whether any of this matters for skin cancer. Nothing here measures it.

---

## Architecture

```mermaid
flowchart LR
  subgraph Sources
    P[PubMed]; G[NCBI GEO]; U[USDA FoodData Central]; N[NHANES]; W[Unpaywall / PMC]
  end
  subgraph Pipeline["src/ — typed, tested Python"]
    I[ingestion]; X[extraction contract<br/>Pydantic]; MA[meta_analysis]; MO[molecular]
  end
  DB[(PostgreSQL<br/>lit · mol · ref)]
  subgraph Outputs
    R[reports/generated<br/>6 reports + JSON + figures]; A[FastAPI]; F[React dashboard]
  end
  P & W --> I; G --> MO; U & N --> I
  I --> DB; X --> DB
  DB --> MA --> R; MO --> DB; MO --> R
  DB --> A --> F
```

**Three database schemas, deliberately separated.** `lit` holds human clinical evidence, `mol`
holds molecular data, `ref` holds vocabularies and external reference data. Molecular findings
provide mechanistic context and are never pooled with clinical effect estimates.

### The design decision that matters most

`trial_families` sits **above** `studies`, and **arms belong to the trial, not the publication**.
Each outcome records which paper reported it. A partial unique index makes it physically
impossible for two companion papers to both enter the synthesis set for the same
arm/measure/timepoint — while still letting both store their values, so no evidence is lost.

```
trial_family (the experiment)
  ├── study (publication)  ×N        ← companion papers live here
  ├── study_arm  ×N                  ← participants attach HERE, not to papers
  │     ├── intervention → components  ← multi-ingredient confounding is visible
  │     └── outcome → reported_in_study_id
  └── uv_protocol                    ← source + scoring method are NOT NULL
```

## Data sources

| Source | Role | Access |
|---|---|---|
| **PubMed** (E-utilities) | Literature discovery — 2,117 records | Public API |
| **Unpaywall + PMC** | Legal full-text retrieval; CC-licensed only | Public API |
| **NCBI GEO** | Human skin UV transcriptomes (GSE86406, GSE22083, GSE45493) | Public FTP |
| **USDA FoodData Central** | Food composition — 7,730 foods | Public download |
| **NHANES 2021–2023** | Population intake distributions | Public download |

Bronze open access (free to read, no reuse licence) was deliberately **not** scraped.

## Statistical methods

Hedges' *g* with small-sample correction, mean difference, and log ratio of means — all verified
against hand-worked examples in `tests/test_effect_sizes.py`. Within-arm changes get **no
standard error**, because the variance of a paired change needs the pre/post correlation and no
trial reports it. The effect-size layer raises `InsufficientData` rather than guessing.

Risk of bias is appraised **structurally, not formally**. Design, blinding, presence of a
concurrent control and baseline balance are read off each arm, and the resulting concerns are
recorded as the downgrade rationale attached to every conclusion in
[`EVIDENCE_GRADES.md`](reports/generated/EVIDENCE_GRADES.md). **Cochrane RoB 2** and
**ROBINS-I** supplied the domains that appraisal looks at; neither was applied as a formal
per-outcome assessment, so no domain-level judgement, assessor or inter-rater agreement is
reported. `lit.rob_assessments` and `lit.rob_domain_judgements` exist in the schema for that
work and are **deliberately empty** — the alternative was inventing judgements, and a
fabricated risk-of-bias table is worse than an absent one. See
[`docs/limitations.md`](docs/limitations.md).

## Molecular analysis

Welch t-tests with Benjamini–Hochberg FDR (conservative, and stated as such — limma is not
available here). Probe-to-gene mapping by **genomic overlap against UCSC refGene hg19**
(`scripts/annotate_probes_by_position.py`); the RefSeq-accession route
(`scripts/annotate_probes.py`) silently omitted `CYP24A1`, `VDR` and `NOS2`. Hand-curated pathway sets
so a reader can see which genes drive each enrichment.

---

## Screenshots

| | |
|---|---|
| ![Overview](docs/screenshots/overview.png) | ![Synthesis](docs/screenshots/synthesis.png) |
| **Overview** — evidence base at a glance | **Synthesis** — every computable controlled effect |
| ![Molecular](docs/screenshots/molecular.png) | ![Population](docs/screenshots/population.png) |
| **Molecular** — UV response and replication | **Population** — trial doses vs ordinary eating |

## Installation

Requires Python 3.12+, PostgreSQL 14+, Node 22+, and `pdftotext` (poppler) for the
CC-licensed PDF route.

Use a `psql` client from the same major version as the server. A 16 client against a 17
server fails on `psql -l` (`daticulocale` was renamed), which is easy to misread as a
connection problem.

```bash
git clone https://github.com/CarolienConradie/nutritional-photoprotection.git
cd nutritional-photoprotection
pip install -r requirements.txt          # add -r requirements-dev.txt for ruff and mypy
createdb npi_dev
psql -d npi_dev -f db/schema.sql
psql -d npi_dev -f db/seed_reference.sql
for m in db/migrations/*.sql; do psql -d npi_dev -f "$m"; done
```

### The test database

The DB-backed tests insert evidence and roll it back, so they need a database that is
expendable — **not** `npi_dev`, which holds your analysis. `NPI_TEST_DSN` is required and has
no default; the suite refuses to run rather than guess, and refuses outright if it resolves to
the same database as `NPI_DSN`. The fixtures are what the PRISMA and data-invariant tests
assert against, so they are applied here rather than being optional:

```bash
createdb npi_test
psql -d npi_test -f db/schema.sql
psql -d npi_test -f db/seed_reference.sql
for m in db/migrations/*.sql; do psql -d npi_test -f "$m"; done
psql -d npi_test -f db/fixture_discovery.sql
psql -d npi_test -f db/fixture_phase1_trials.sql

export NPI_TEST_DSN='dbname=npi_test'
```

This used to default to `dbname=npi_dev`, which silently pointed the data-invariant tests at
the development database — so they asserted against whatever happened to be loaded there, and
the suite's result depended on the freshness of a database nobody had reloaded. CI always set
the variable, so CI stayed green while a fresh clone failed.

## Running the pipeline

Raw downloads are not committed — every one is re-fetchable, which is the point.

```bash
# Phase 1  discovery
python3 scripts/pubmed_search.py
python3 scripts/pubmed_fetch_abstracts.py
python3 scripts/screen_candidates.py
python3 scripts/classify_route.py
python3 scripts/gap_search.py
python3 scripts/consolidate_corpus.py
python3 scripts/profile_core.py
python3 scripts/geo_search.py
python3 scripts/build_phase1_outputs.py   # reads the discovery JSON above

# Phase 3  ingestion and extraction
python3 src/ingestion/load_discovery.py
python3 scripts/check_oa_availability.py
python3 scripts/sweep_pmc_availability.py
python3 scripts/fetch_pmc_fulltext.py
python3 scripts/author_fatty_acid_extractions.py
python3 scripts/author_antioxidant_extractions.py
python3 scripts/author_phase4b_extractions.py
python3 src/ingestion/load_extractions.py        # idempotent
python3 src/ingestion/load_reference_nutrition.py

# Phases 4-6  analysis
python3 scripts/run_phase4_synthesis.py
python3 scripts/run_phase4_robustness.py      # leave-one-trial-out on the gradient
python3 scripts/fetch_geo_matrices.py            # series matrices, platforms, refGene hg19
python3 scripts/annotate_probes_by_position.py   # the annotation the analysis uses
python3 scripts/run_phase5_molecular.py
python3 scripts/run_phase5b_replication.py
python3 scripts/run_phase6_ml_feasibility.py

# Reports -- check the database still matches the committed inputs before regenerating,
# or a stale database quietly rewrites every count in them.
python3 scripts/check_db_freshness.py
python3 scripts/generate_prisma.py
python3 scripts/generate_coverage_report.py
python3 scripts/generate_evidence_grades.py
python3 scripts/generate_data_dictionary.py

NPI_TEST_DSN='dbname=npi_test' pytest tests -q   # 226 tests, none skipped
```

## Running the dashboard

```bash
python3 -m uvicorn api.main:app --port 8137 --reload   # API
npm --prefix frontend install && npm --prefix frontend run dev   # UI on :5183
```

Endpoints: `/api/overview`, `/effects`, `/trials`, `/design-gradient`, `/robustness`, `/molecular`,
`/replication`, `/grades`, `/foods`, `/foods/combined`, `/population`, `/nutrient-outcomes`, `/nutrients`.

## The living review

A synthesis is a snapshot of a literature that keeps moving. A monthly GitHub Action
(`.github/workflows/living-review.yml`) re-runs the 20 pre-registered queries, screens
anything the committed baseline has not seen using **the same rules as the original corpus
pass**, and opens a pull request listing the candidates with the terms that triggered each
tier.

```bash
python3 scripts/living_review.py --init       # seed the baseline from the screened corpus
python3 scripts/living_review.py --dry-run    # search and screen, write nothing
python3 scripts/living_review.py              # write the report and update the baseline
```

Exit codes are what the workflow branches on: `0` nothing new (no pull request), `2` new
records (open one), `3` NCBI unreachable (finish green and retry next month — an outage at
NCBI is not a defect here).

**It is cheap because it is incremental.** The baseline
(`data/metadata/living_review_baseline.json`, 2,117 PMIDs, 29 KB) is committed, so a run
makes 20 ESearch calls that return ids only and fetches abstracts just for the PMIDs it has
never seen. A measured live run took **23 seconds**, and Actions minutes are free on a public
repository.

**What it is not.** Screening is rule-based on title and abstract only, so a candidate is a
record for a human to read — not an included study. Nothing it finds enters the database,
the synthesis or any report; adding a trial means extracting it against the Pydantic
contract by hand. The report says all of this every time.

**Its first run found a recall backlog, not new literature.** 211 records were unseen, but
only 11 were published in the last two years. Lifting the ESearch retmax cap (commit
`474d682`) uncapped three queries — `q11_reviews` now returns 519 where it was truncated at
500, `g08_nutrient_med_broad` 507 where it kept 300, `q10_uv_p53_diet` 308 — and the corpus
was never re-run afterwards. So the search reaches records it previously could not, some
from the 1960s. The report separates recent publications from that backlog rather than
presenting 211 new findings, and `docs/limitations.md` records the under-recall.

## Serving the dashboard without a server

The dashboard reads relative paths, so the same build works against the live API or against
exported JSON. `scripts/export_static_api.py` drives the real FastAPI app in-process with
Starlette's `TestClient` and writes each response to disk — so what ships is byte-for-byte
what the API returns, not a reimplementation that could drift.

```bash
npm --prefix frontend run build:static        # VITE_STATIC_API=1
python3 scripts/export_static_api.py --out frontend/dist/api
```

That produces a self-contained directory: **26 JSON files, 523 KB, 888 KB including the app**.
Verified by serving `frontend/dist` with `python3 -m http.server` and no API process running.

**It is live at [nutritional-photoprotection-demo.vercel.app](https://nutritional-photoprotection-demo.vercel.app)**
(Vercel project `nutritional-photoprotection-demo`). Vercel cannot reach the evidence database,
so the directory is built here and uploaded as it is:

```bash
cp deploy/vercel-static.json frontend/dist/vercel.json   # page routes + /api/<name> → <name>.json
vercel deploy frontend/dist --prod --name nutritional-photoprotection-demo
```

Re-run the two build commands above first, so the snapshot date and commit move with it.

Two things change, and the build says so on every page rather than pretending otherwise:

* **It is a snapshot.** A banner carries the export date and the commit it came from, and the
  Overview lede says the figures were exported at build time instead of claiming they are live
  queries.
* **Food search becomes client-side** over the top 200 foods per nutrient, where the live API
  does an `ILIKE` scan over all 7,730 server-side. `manifest.json` records this.

`_redirects` is written alongside so a host returns `index.html` for unknown paths — without
it a deep link like `/synthesis` 404s on first load while in-app navigation to the same route
works, which only shows up after publishing.

The build itself needs no host: `frontend/dist` serves the same way from any static server.

## Reports

Everything in `reports/generated/` is written by a script and can be reproduced by re-running
it; nothing there should be edited by hand. `reports/authored/` holds the two point-in-time
documents that were written rather than computed — a dated feasibility narrative and a
hand-curated screening table carrying human judgement calls in its columns.

| File | Contents |
|---|---|
| [`PHASE1_feasibility_report.md`](reports/authored/PHASE1_feasibility_report.md) | Research-data feasibility (sections A–J) — *authored* |
| [`fatty_acid_evidence_table.csv`](reports/authored/fatty_acid_evidence_table.csv) | Phase 1–2 screening table, hand-curated — *authored* |
| [`PHASE3_coverage_report.md`](reports/generated/PHASE3_coverage_report.md) | Dataset coverage and missingness |
| [`PHASE4_synthesis.md`](reports/generated/PHASE4_synthesis.md) | Stratified descriptive synthesis |
| [`PHASE5_molecular.md`](reports/generated/PHASE5_molecular.md) | GSE86406 differential expression |
| [`PHASE5b_replication.md`](reports/generated/PHASE5b_replication.md) | UV signature replication |
| [`PHASE6_ml_feasibility.md`](reports/generated/PHASE6_ml_feasibility.md) | Why no model is reported |
| [`PHASE4_robustness.md`](reports/generated/PHASE4_robustness.md) | Leave-one-trial-out on the design gradient |
| [`EVIDENCE_GRADES.md`](reports/generated/EVIDENCE_GRADES.md) | Every conclusion, graded |
| `LIVING_REVIEW.md` | What the monthly search found that the baseline had not screened |

Design docs: [methodology](docs/methodology.md) · [limitations](docs/limitations.md) ·
[60-second demo](docs/demo.md) ·
[data dictionary](docs/data_dictionary.md) · [inclusion criteria](docs/inclusion_exclusion_criteria.md) ·
[provenance](docs/provenance.md) · [evidence grading](docs/evidence_grading.md)

## Engineering notes

* **226 tests.** Schema-integrity tests assert the database *physically refuses* to store
  malformed evidence: a companion paper cannot double-enter the synthesis set, an erythema
  outcome cannot exist without its UV protocol, a value digitised from a figure cannot be marked
  high confidence.
* **The suite will not guess which database to write to.** `NPI_TEST_DSN` is required and
  refuses to resolve to the analysis database — see *The test database* above for why.
* **Database drift is detectable** (`scripts/check_db_freshness.py`). The generated reports are
  only reproducible while the database matches the committed pipeline inputs; this compares the
  two and exits non-zero on disagreement, naming the remedy.
* **Provenance is per field, not per study** — 133 records covering where each value came from,
  and whether it was reported, derived, imputed or read off a plot.
* **Reports are generated, not written.** Conclusions in the Phase 4 report are computed from the
  data after a hand-written conclusion went stale when new evidence arrived.
* **Verified end-to-end** from an empty database.
* **The review re-runs itself** (`.github/workflows/living-review.yml`): one scheduled job a
  month, 20 ESearch calls, 23 seconds measured, opening a pull request only when PubMed has
  something the baseline has not screened. The screening rules it uses are the same module
  the original corpus pass uses, not a second copy.
* **CI on every push, every branch** (`.github/workflows/ci.yml`): ruff, mypy and pytest
  against a fresh Postgres 17 with the schema, reference seed, migrations and test fixtures
  applied, plus the dashboard's oxlint and type-checked build.

## Citation

See [`CITATION.cff`](CITATION.cff). Please also cite the primary studies, which are identified by
PMID and DOI throughout.

## Disclaimer

**This project is an analysis of scientific evidence and is not medical advice.**

Reduced erythema does not mean absence of UV-induced cellular or DNA damage — `rhodes_1994`
reported *increased* epidermal lipid peroxidation alongside a raised threshold. Minimal erythema
dose is a surrogate for sunburn, and sunburn is not the outcome that matters clinically. Dietary
factors are not substitutes for established UV-protection strategies, and nothing here supports
increasing UV exposure on the basis of diet.

## License

MIT for the code — see [`LICENSE`](LICENSE). The source publications and the NCBI, USDA and NHANES data keep their own terms — see [`DATA_LICENSE.md`](DATA_LICENSE.md).
