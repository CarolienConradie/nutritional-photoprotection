"""Emit the Phase-1 registries: GEO series registry and data-source registry.

PRISMA counts are computed here for the printed summary but written by
scripts/generate_prisma.py, which builds them from the database rather than from the
discovery JSON snapshots this script reads.
"""
from __future__ import annotations

import collections
import csv
import datetime
import json
import pathlib

OUT=pathlib.Path("reports/generated"); OUT.mkdir(parents=True,exist_ok=True)
META=pathlib.Path("data/metadata"); META.mkdir(parents=True,exist_ok=True)
TODAY=datetime.datetime.now(datetime.UTC).date().isoformat()
# When these payloads were actually fetched from each source. A provenance field, so it is a
# constant: stamping it with today's date on every re-run would assert a retrieval that did
# not happen. Change it only when the data is genuinely re-harvested.
RETRIEVED="2026-08-19"

qlog=json.load(open("data/metadata/pubmed_query_log.json"))
gaps=json.load(open("data/raw/pubmed/gap_searches.json"))
corpus=json.load(open("data/corpus_screened.json"))
core=json.load(open("data/core_candidates.json"))
geo=json.load(open("data/raw/geo/geo_series_register.json"))

excl=collections.Counter()
core_pmids={r["pmid"] for r in core}   # compare on pmid: core rows carry extra keys
for r in corpus:
    if r["pmid"] in core_pmids: continue
    if r["is_review"]: excl["review / non-primary publication type"]+=1
    elif r["animal_only"]: excl["animal-only evidence"]+=1
    elif not r["human"]: excl["no human participants identified"]+=1
    elif not r["nutritional"]: excl["no nutritional exposure"]+=1
    elif not r["has_med_outcome"]: excl["no erythema/MED-type UV outcome"]+=1
    elif r["route"]=="topical": excl["topical-only route (out of dietary scope)"]+=1
    else: excl["route of exposure unclear"]+=1

prisma={"generated":TODAY,
 "identification":{"systematic_queries":len(qlog),"gap_queries":len(gaps),
   "total_query_hits_reported_by_pubmed":sum(q["total_hits"] for q in qlog)+sum(g["count"] for g in gaps.values()),
   "unique_records_retrieved":len(corpus)},
 "screening":{"records_screened_title_abstract":len(corpus),
   "excluded_at_screening":len(corpus)-len(core),"exclusion_reasons":dict(excl.most_common())},
 "eligibility":{"core_extraction_candidates":len(core),
   "controlled_or_randomized":sum(1 for r in core if r["design"]=="RCT/controlled"),
   "open_access_pmc":sum(1 for r in core if r["open_access"]),
   "numeric_uv_value_visible_in_abstract":sum(1 for r in core if r["has_numeric_uv"])},
 "by_nutrient_class":dict(collections.Counter(c for r in core for c in r["nutrient_classes"]).most_common()),
 "caveats":["Query hit totals are not additive across queries (records overlap).",
   "GEO queries geo02/geo04/geo05 were capped at retmax=200 of 917/445/390 hits; GEO recall is partial.",
   "q11 (reviews) returned exactly the 500-record retmax and may be truncated.",
   "Screening is rule-based on title/abstract only; full-text verification has not been performed.",
   "No effect sizes have been extracted yet. No study has been included or excluded on final criteria."]}
# prisma_phase1.json is NOT written here. scripts/generate_prisma.py owns it, builds it from
# lit.search_queries/records/screening_decisions rather than these JSON snapshots, and emits a
# different shape; whichever script ran last used to win. The Phase 1 counts stay in `prisma`
# below for the printed summary.

with open(OUT/"geo_registry.csv","w",newline="") as f:
    w=csv.writer(f); w.writerow(["accession","title","organism","n_samples","assay_type","in_vivo_human_skin","uv_relevant","pubdate","url"])
    for r in sorted(geo,key=lambda x:-(x["n_samples"] or 0)):
        if r["uv_relevant"] and r["human"]:
            w.writerow([r["accession"],r["title"],r["taxon"],r["n_samples"],r["gdstype"],
                        r["in_vivo_skin"],r["uv_relevant"],r["pubdate"],r["url"]])

registry=[
 {"source":"PubMed (NCBI E-utilities)","access":"public API, no key required","url":"https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
  "role":"primary human evidence discovery","status":"harvested","records":len(corpus),"retrieved":RETRIEVED,
  "notes":"ESearch+ESummary+EFetch; raw payloads retained in data/raw/pubmed/"},
 {"source":"NCBI GEO (gds)","access":"public API","url":"https://www.ncbi.nlm.nih.gov/geo/",
  "role":"molecular mechanism datasets","status":"registry built; series matrices downloaded (data/raw/geo/matrices/)",
  "records":sum(1 for r in geo if r['uv_relevant'] and r['human']),"retrieved":RETRIEVED,
  "notes":"GSE86406 is the only human in-vivo ORAL nutrient x UV transcriptome found"},
 {"source":"USDA FoodData Central","access":"public bulk CSV + API","url":"https://fdc.nal.usda.gov/download-datasets",
  "role":"food-level nutrient composition","status":"downloaded and loaded into ref.foods / ref.food_nutrients","records":None,"retrieved":RETRIEVED,
  "notes":"FoodData_Central_csv_2025-04-24.zip reachable"},
 {"source":"NHANES 2021-2023 (DR1TOT_L)","access":"public XPT download","url":"https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/DR1TOT_L.xpt",
  "role":"population dietary context","status":"downloaded and verified","records":8860,"retrieved":RETRIEVED,
  "notes":"All 19 target fatty-acid/antioxidant variables present incl. DR1TP182/183/204/205/226"},
]
json.dump(registry,open(META/"data_source_registry.json","w"),indent=2)

print(json.dumps(prisma,indent=2))
print("\nwrote:",OUT/"geo_registry.csv",META/"data_source_registry.json")
