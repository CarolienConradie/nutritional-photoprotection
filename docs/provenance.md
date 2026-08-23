# Provenance System

**Status: proposed for review (Phase 2).**

The requirement is that every external data point is traceable, and that reported, derived
and imputed values are never mixed. This document describes how that is enforced rather than
merely intended.

---

## The core rule

> A number in this database that nobody can locate in a source is a bug, not a datum.

Provenance is recorded **per field**, not per study. Knowing that a study was extracted from
PMID 12771037 does not tell you whether its post-intervention MED came from Table 2, was read
off Figure 3, or was back-calculated from a percent change. Those three have different
reliability and must be distinguishable in a sensitivity analysis.

`lit.value_provenance` therefore keys on `(entity_table, entity_id, field_name)` with a
uniqueness constraint, giving at most one provenance record per stored value.

---

## Value classes

| Class | Meaning | Example |
|---|---|---|
| `reported` | Stated directly in the source | "MED rose from 36 to 49 mJ/cm²" |
| `derived` | Arithmetic on reported values | SD computed from a reported SE and n |
| `imputed` | Filled from an assumption or borrowed | Missing SD borrowed from a similar trial |
| `digitised_from_figure` | Read off a plot | Dose-response point taken from Figure 2B |
| `assumed` | A convention was applied | Reading time assumed 24 h where unstated |
| `not_reported` | Explicitly absent in the source | Fitzpatrick type never stated |

Two rules are enforced by the database rather than left to discipline:

* **`prov_derived_needs_note`** — anything other than `reported` or `not_reported` must carry a
  `derivation_note` stating the arithmetic or assumption. A derived value with no explanation
  cannot be written.
* **`prov_digitised_not_high`** — a value read off a figure can never be recorded as high
  confidence. Digitisation error is real and must not be laundered into false precision.

`not_reported` is a first-class value, not a NULL. The extraction layer enforces the
complement: `Quantity` refuses a null value unless its provenance class is `not_reported`, so
"we looked and it wasn't there" is distinguishable from "nobody has extracted this yet".

---

## Separation of reported and computed quantities

Reported and computed values live in different tables, and nothing computed is ever written
back into a reported field.

```
lit.outcomes        <- transcribed from publications; original_value + original_unit
      |
      |  standardisation (ref.unit_conversions)
      v
lit.outcomes.std_value  <- same row, but requires conversion_method to be non-null
      |
      |  effect-size computation (Phase 4)
      v
lit.effect_sizes    <- separate table; records the function, its inputs, its assumptions
                       and the pipeline version that produced each row
```

`lit.effect_sizes` stores `input_outcome_ids`, `computation_method`, `assumptions` (JSONB) and
`pipeline_version`. The whole table is therefore droppable and rebuildable from
`lit.outcomes` — which is the practical test of whether derived data has leaked into the
source-of-truth layer.

---

## Unit normalisation

Conversions are never applied as inline literals. Every conversion goes through
`ref.unit_conversions`, and a standardised value that does not name its conversion method is
rejected (`outcome_std_needs_method`, `comp_std_needs_method`).

The original value and unit are always retained alongside the standardised pair:

| Field | Purpose |
|---|---|
| `original_value`, `original_unit` | Exactly as printed in the source |
| `std_value`, `std_unit` | Converted for analysis |
| `conversion_method` | Which registry row or rule was applied |

Three deliberate design choices in the registry:

1. **MED has no conversion row.** MED is a person- and lamp-specific threshold, not a
   transferable physical unit. There is deliberately no way to convert "1 MED" into J/m²
   without that individual's measured threshold, and the schema does not pretend otherwise.
   A test asserts that no such row exists.
2. **Vitamin E IU conversion is form-specific.** `IU_d_alpha_tocopherol → mg` is 0.67;
   `IU_dl_alpha_tocopherol → mg` is 0.45. A single "vitamin E IU" factor would be wrong for
   half the literature, so the source unit itself records the form.
3. **Month→day conversion is flagged approximate.** `months → days` uses 30.4375 and its
   `method_note` says so; any duration standardised this way should be provenance-classed
   `derived`, not `reported`.

---

## Extraction-time enforcement

Provenance is not added after the fact. In `src/extraction/schemas.py`, the `Quantity` type
cannot be constructed without a `Provenance`, so an extractor physically cannot record a
number without saying where it came from. The same validation rules run there as in the
database, which means a bad extraction fails in the extractor's editor rather than at load
time.

```python
Quantity(value=49.0, unit="mJ/cm2", provenance=Provenance(
    value_class=ValueClass.reported,
    source_locator="Table 2, row 3",
    extraction_method=ExtractionMethod.manual,
    extractor="cc", extraction_date=date(2026, 8, 19),
    confidence=Confidence.high))
```

---

## Source-level provenance

Alongside field-level provenance, `lit.records` and `lit.studies` retain:

`source_url`, `retrieval_date`, `doi`, `pubmed_id`, `pmcid`, `full_text_status`

and the raw API payloads that produced them are kept under `data/raw/`. The Phase 1 search is
therefore replayable: `lit.search_queries` stores each query string, its execution time, its
total hits and how many were retrieved, with a generated `truncated` column that flags any
query where a retmax cap hid results. Three Phase 1 GEO queries were truncated; PRISMA must
disclose them, and the schema makes forgetting to do so difficult.

---

## What this does not solve

* **It does not verify the source.** Provenance records where a number came from, not whether
  the paper's number is correct. Errata and retractions are handled through
  `report_role = 'erratum'`, which requires someone to notice.
* **It does not make abstract-derived values trustworthy.** Every value currently in the
  Phase 1 curated table is `provenance: abstract-derived` and marked medium confidence at
  best. Given only 2 of 70 core candidates are open access, a substantial share of the final
  dataset may never rise above that, and the evidence grading must reflect it.
* **It adds real extraction cost.** One provenance row per field is heavier than one per
  study. For a corpus of tens of trials that cost is affordable; the design would not scale to
  thousands and does not need to.
