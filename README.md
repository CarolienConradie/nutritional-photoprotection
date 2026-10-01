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
NHANES median EPA+DHA intake is **0.012 g/day**; the trials used **4–5 g/day** — roughly **333×**
the median and above the 99th percentile. Matching a 4 g/day dose means eating **203 g of farmed
Atlantic salmon every day**.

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

Risk of bias: **Cochrane RoB 2** for randomised trials, **ROBINS-I** for uncontrolled
before/after designs. See [`docs/methodology.md`](docs/methodology.md).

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

The test fixtures are optional locally and applied in CI, where they let the PRISMA and
data-invariant tests run against evidence instead of an empty schema:

```bash
psql -d npi_dev -f db/fixture_discovery.sql
psql -d npi_dev -f db/fixture_phase1_trials.sql
```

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

# Reports
python3 scripts/generate_prisma.py
python3 scripts/generate_coverage_report.py
python3 scripts/generate_evidence_grades.py
python3 scripts/generate_data_dictionary.py

pytest tests -q      # 137 tests, none skipped
```

## Running the dashboard

```bash
python3 -m uvicorn api.main:app --port 8137 --reload   # API
npm --prefix frontend install && npm --prefix frontend run dev   # UI on :5183
```

Endpoints: `/api/overview`, `/effects`, `/trials`, `/design-gradient`, `/robustness`, `/molecular`,
`/replication`, `/grades`, `/foods`, `/foods/combined`, `/population`, `/nutrient-outcomes`, `/nutrients`.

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

Two things change, and the build says so on every page rather than pretending otherwise:

* **It is a snapshot.** A banner carries the export date and the commit it came from, and the
  Overview lede says the figures were exported at build time instead of claiming they are live
  queries.
* **Food search becomes client-side** over the top 200 foods per nutrient, where the live API
  does an `ILIKE` scan over all 7,730 server-side. `manifest.json` records this.

`_redirects` is written alongside so a host returns `index.html` for unknown paths — without
it a deep link like `/synthesis` 404s on first load while in-app navigation to the same route
works, which only shows up after publishing.

**Nothing is published.** This builds and runs locally; no host is configured.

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

Design docs: [methodology](docs/methodology.md) · [limitations](docs/limitations.md) ·
[data dictionary](docs/data_dictionary.md) · [inclusion criteria](docs/inclusion_exclusion_criteria.md) ·
[provenance](docs/provenance.md) · [evidence grading](docs/evidence_grading.md)

## Engineering notes

* **137 tests.** Schema-integrity tests assert the database *physically refuses* to store
  malformed evidence: a companion paper cannot double-enter the synthesis set, an erythema
  outcome cannot exist without its UV protocol, a value digitised from a figure cannot be marked
  high confidence.
* **Provenance is per field, not per study** — 133 records covering where each value came from,
  and whether it was reported, derived, imputed or read off a plot.
* **Reports are generated, not written.** Conclusions in the Phase 4 report are computed from the
  data after a hand-written conclusion went stale when new evidence arrived.
* **Verified end-to-end** from an empty database.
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

MIT — see [`LICENSE`](LICENSE).
