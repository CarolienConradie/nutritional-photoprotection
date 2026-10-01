"""The title/abstract screening rules, as a library.

These lived inside scripts/screen_candidates.py, which reads its inputs at module scope
and writes its outputs on import -- so the only way to screen a record was to screen the
entire corpus and overwrite the corpus files. The living-review job needs to screen the
handful of records PubMed has added since the last run, against byte-identical rules. The
rules are therefore here, the script is a thin caller, and both get the same answer by
construction rather than by two copies being kept in step by hand.

Nothing here touches the filesystem, the network or the database.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


def rx(*words: str) -> re.Pattern[str]:
    return re.compile("|".join(words), re.I)


MED_RX = rx(r"minimal erythema(l)? dose", r"\bMED\b", r"minimum erythema")
ERY_RX = rx(r"erythema", r"sunburn", r"skin reddening")
UV_RX = rx(r"ultraviolet", r"\bUV[ABC]?\b", r"solar[- ]simulated", r"solar simulator",
           r"photoprotect", r"sun exposure")
FA_RX = rx(r"omega[- ]?3", r"omega[- ]?6", r"\bn-3\b", r"\bn-6\b", r"eicosapentaenoic",
           r"docosahexaenoic", r"\bEPA\b", r"\bDHA\b", r"fish oil", r"linoleic", r"arachidonic",
           r"polyunsaturated", r"\bPUFA\b", r"fatty acid", r"alpha[- ]linolenic")
AOX_RX = rx(r"antioxidant", r"carotenoid", r"beta[- ]?carotene", r"β-carotene", r"lycopene",
            r"lutein", r"astaxanthin", r"vitamin [CE]\b", r"tocopherol", r"ascorb", r"polyphenol",
            r"flavanol", r"green tea", r"catechin", r"nicotinamide", r"selenium", r"Polypodium")
DIET_RX = rx(r"supplement", r"dietary", r"\bdiet\b", r"oral intake", r"nutrition", r"ingest",
             r"consumption", r"food", r"capsule", r"\borally\b")
HUMAN_RX = rx(r"volunteer", r"participant", r"subject", r"patient",
              r"healthy (men|women|adult|volunteer)", r"\bhuman\b", r"randomi[sz]ed",
              r"double[- ]blind", r"placebo", r"crossover", r"cross[- ]over")
ANIMAL_RX = rx(r"\bmice\b", r"\bmouse\b", r"\brats?\b", r"murine", r"hairless mice", r"\bpigs?\b",
               r"\bswine\b", r"guinea pig", r"zebrafish", r"\bC57BL")
CELL_RX = rx(r"keratinocyte", r"fibroblast", r"cell line", r"HaCaT", r"in vitro", r"\bHEK\b",
             r"3D skin model", r"reconstructed (human )?epidermis")
REVIEW_RX = rx(r"^review$", r"systematic review", r"meta-analysis", r"narrative review",
               r"\beditorial\b", r"\bcomment\b", r"letter")

#: The tiers a record can land in, in the order screen_candidates.py sorts them.
TIERS = (
    "T1_primary_MED",
    "T2_human_uv_nutrition",
    "T3_review_source_mining",
    "T4_human_uv_mechanistic",
    "X_irrelevant",
    "X_nonhuman",
    "X_review_offtopic",
)

#: Tiers worth a human reading the record. The living review reports these separately.
CANDIDATE_TIERS = frozenset({
    "T1_primary_MED", "T2_human_uv_nutrition", "T3_review_source_mining",
    "T4_human_uv_mechanistic",
})

_LEADING_YEAR = re.compile(r"\b(1[6-9]\d{2}|20\d{2})\b")


def pubmed_year(value: object) -> int | None:
    """The publication year as an integer, or None when there isn't one.

    PubMed's PubDate/Year is a bare year, but records without one fall back to
    PubDate/MedlineDate, which is free text: '2022 May-Jun 01', '1973 Dec 21-28',
    '1998 Nov-Dec'. scripts/pubmed_fetch_abstracts.py:56 stored that string verbatim, and
    `int(year)` in the screening sort key then raised ValueError on it -- so the screening
    step could not be re-run at all once such a record entered the corpus. Two already had.
    """
    if isinstance(value, int):
        return value
    match = _LEADING_YEAR.search(str(value or ""))
    return int(match.group(1)) if match else None


@dataclass(frozen=True)
class Screened:
    """One screening decision, with the strings that produced it."""

    tier: str
    reason: str
    evidence_terms: dict[str, list[str]] = field(default_factory=dict)

    @property
    def is_candidate(self) -> bool:
        return self.tier in CANDIDATE_TIERS


def matched_terms(pattern: re.Pattern[str], text: str) -> list[str]:
    """Every distinct match, lowercased and sorted -- the auditable evidence for a decision."""
    return sorted({m.group(0).lower() for m in pattern.finditer(text)})


def screen(title: str, abstract: str, *, mesh: Sequence[str] = (),
           pubtypes: Sequence[str] = ()) -> Screened:
    """Tier one record. Pure: same inputs, same decision, no I/O.

    Extracted verbatim from scripts/screen_candidates.py, including the order of the
    branches -- the tiering is a first-match cascade, so reordering it changes results.
    """
    text = f"{title} {abstract}"
    ptypes = " ".join(pubtypes)

    h = {
        "med": matched_terms(MED_RX, text),
        "erythema": matched_terms(ERY_RX, text),
        "uv": matched_terms(UV_RX, text),
        "fatty_acid": matched_terms(FA_RX, text),
        "antiox": matched_terms(AOX_RX, text),
        "diet": matched_terms(DIET_RX, text),
        "human": matched_terms(HUMAN_RX, text),
        "animal": matched_terms(ANIMAL_RX, text),
        "cell": matched_terms(CELL_RX, text),
    }

    is_human = bool(h["human"]) or "Humans" in mesh
    # A record indexed as a clinical trial is not treated as a review even when its
    # publication types also include one.
    is_review = bool(REVIEW_RX.search(ptypes)) and not re.search(
        r"Clinical Trial|Randomized", ptypes, re.I)
    has_nutrition = (bool(h["fatty_acid"] or h["antiox"])
                     and bool(h["diet"] or h["fatty_acid"] or h["antiox"]))
    has_uv_outcome = bool(h["med"] or h["erythema"]) and bool(h["uv"])

    if is_review and (has_nutrition and (h["uv"] or h["erythema"])):
        tier, reason = "T3_review_source_mining", "review/meta-analysis usable for reference chasing"
    elif is_review:
        tier, reason = "X_review_offtopic", "review without nutrition+UV combination"
    elif not is_human and (h["animal"] or h["cell"]):
        tier, reason = "X_nonhuman", "animal or cell-only evidence"
    elif has_uv_outcome and has_nutrition and is_human and h["med"]:
        tier, reason = "T1_primary_MED", "human + nutritional exposure + MED reported"
    elif has_uv_outcome and has_nutrition and is_human:
        tier, reason = ("T2_human_uv_nutrition",
                        "human + nutritional exposure + UV erythema outcome (MED unclear)")
    elif has_nutrition and h["uv"] and is_human:
        tier, reason = "T4_human_uv_mechanistic", "human + nutrition + UV but non-erythema outcome"
    else:
        tier, reason = "X_irrelevant", "does not meet exposure+outcome combination"

    return Screened(tier=tier, reason=reason,
                    evidence_terms={k: v for k, v in h.items() if v})


def screen_abstract_record(record: Mapping[str, Any]) -> Screened:
    """Screen a record in the shape data/raw/pubmed/abstracts.json stores."""
    return screen(record.get("title") or "", record.get("abstract") or "",
                  mesh=record.get("mesh") or (), pubtypes=record.get("pubtypes") or ())


def sort_key(row: Mapping[str, Any]) -> tuple[str, int]:
    """Tier ascending, then year descending -- the order the screening output is written in.

    A record with no parseable year sorts last within its tier rather than crashing.
    """
    year = pubmed_year(row.get("year"))
    return (str(row.get("tier", "")), -(year if year is not None else 0))
