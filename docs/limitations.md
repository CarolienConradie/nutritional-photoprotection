# Limitations

Stated plainly, because a synthesis that hides its weaknesses is worth less than one that does
not.

## Of the evidence base

* **The literature is small.** 18 trials, 569 participants counted correctly. Six computable
  controlled effects. Conclusions drawn from six comparisons move easily — and did: an earlier
  version of the Phase 4 synthesis concluded that every controlled estimate spanned zero, and
  four further trials overturned it.
* **Roughly half the core candidates remain unextracted.** Publishers return HTTP 403 to
  automated retrieval even for CC-BY articles; only PMC-deposited full text was obtainable
  programmatically. The remainder need manual reading.
* **The most informative fatty-acid trial is paywalled.** `rhodes_2003` is the only omega-3
  trial with a concurrent comparator, and its control-arm MED is not in the abstract.
* **Design and nutrient class are confounded.** Every fatty-acid arm with data is uncontrolled;
  every antioxidant arm is controlled. The two cannot be separated in this corpus, and any
  comparison between them is uninterpretable.
* **Key moderators are unreported.** Skin type is missing for 83% of arms and age for 100% —
  and skin type is the strongest known determinant of MED.

## Of the search

* **PubMed only.** Embase, Web of Science, Scopus, CENTRAL and trial registries were not
  searched. Unpublished and grey literature is entirely absent, which is itself a
  publication-bias concern.
* **Three GEO queries hit a retrieval cap**, so molecular dataset recall is partial. The
  `truncated` flag in `lit.search_queries` records which.
* **The committed corpus under-recalls the current search.** The PubMed searches originally
  truncated at a retmax cap; the paging fix in `51513cb` lifted it, but the corpus was never
  re-run afterwards. The first living-review run measured the shortfall: `q11_reviews` now
  returns 519 records against the 500 recorded in the PRISMA output, `g08_nutrient_med_broad`
  507 against 300, and `q10_uv_p53_diet` 308 — **211 records the corpus has never screened**,
  of which only 11 were published in the last two years. The rest are a retrieval backlog
  reaching back to the 1960s. They are candidates for screening, not findings, and none has
  been extracted; until that backlog is screened, the search is more complete in code than
  in the database.
* **Reference chasing has not been performed** from the 27 identified reviews, and would likely
  add pre-1990 studies.

## Of the analysis

* **No value is high confidence.** Every extracted figure is abstract- or full-text-derived and
  marked accordingly.
* **Welch tests, not limma.** The molecular analysis is conservative; a real but modest vitamin
  D effect could be missed.
* **One nutrient, one dataset, one timepoint** for the H5 question. GSE86406 is the only human
  dataset pairing an oral nutrient with a UV challenge and a transcriptome. Its null cannot be
  replicated because no second dataset exists.
* **Risk of bias was assessed structurally** — design, blinding, control, baseline balance —
  rather than by two independent raters, so no inter-rater agreement can be reported.
* **No formal RoB 2 or ROBINS-I assessment was carried out.** The two frameworks supplied the
  domains the structural appraisal looks at, and the concerns it found are recorded as the
  downgrade rationale on each conclusion — but there is no per-outcome, per-domain judgement
  with a named assessor and a date. `lit.rob_assessments` and `lit.rob_domain_judgements` are
  in the schema and hold no rows. `docs/inclusion_exclusion_criteria.md` was written as a
  protocol and says uncontrolled designs "are included and assessed with ROBINS-I"; that is
  the intended design, not a description of work completed. The pre-specified
  controlled-designs-only sensitivity analysis promised alongside it *was* done — it is the
  design-stratum table in `PHASE4_synthesis.md`.
* **Curated pathway sets, not a genome-wide screen.** Enrichment answers a narrower question
  than it would with GO or KEGG.

## Of the outcome itself

This is the limitation that outranks the others.

**Minimal erythema dose is a surrogate.** It measures how much UV it takes to redden skin. It
does not measure DNA damage, photoageing or cancer risk, and the relationship between them is
not one-to-one. `rhodes_1994` reported a raised MED *alongside increased epidermal lipid
peroxidation* — less redness, more oxidative damage, in the same study.

A nutrient that raises MED without reducing molecular damage could plausibly increase harm by
removing the warning signal that stops people sunbathing. Nothing in this project measures that,
and nothing here should be read as suggesting diet can substitute for established UV protection.
