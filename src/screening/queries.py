"""The pre-registered PubMed search, as data.

These query strings defined the corpus. They lived as dict literals inside
scripts/pubmed_search.py and scripts/gap_search.py, both of which run their searches at
import time -- so the living-review job could not reuse them without re-running the whole
discovery phase. Changing a term here changes what the review covers, which is why they
sit in one place with the PRISMA record (20 queries) asserting the count.

QUERIES is the main search; GAPS is the targeted recall check for the linoleic-acid
question and the author groups most likely to hold unindexed trials.
"""
from __future__ import annotations

QUERIES: dict[str, str] = {
    'q01_med_omega3': '"minimal erythema dose"[tiab] AND (omega-3[tiab] OR n-3[tiab] OR EPA[tiab] OR DHA[tiab] OR "fish oil"[tiab] OR eicosapentaenoic[tiab] OR docosahexaenoic[tiab])',
    'q02_med_linoleic': '"minimal erythema dose"[tiab] AND (linoleic[tiab] OR omega-6[tiab] OR n-6[tiab] OR PUFA[tiab] OR "polyunsaturated"[tiab] OR arachidonic[tiab])',
    'q03_med_antioxidant': '"minimal erythema dose"[tiab] AND (antioxidant*[tiab] OR carotenoid*[tiab] OR "beta-carotene"[tiab] OR lycopene[tiab] OR "vitamin E"[tiab] OR "vitamin C"[tiab] OR tocopherol[tiab] OR polyphenol*[tiab] OR flavanol*[tiab])',
    'q04_med_any_supp': '"minimal erythema dose"[tiab] AND (supplement*[tiab] OR diet*[tiab] OR nutrition*[tiab] OR oral[tiab]) AND humans[mh]',
    'q05_uv_erythema_diet': '(erythema[tiab] AND (ultraviolet[tiab] OR UV[tiab] OR "solar simulated"[tiab])) AND (diet*[tiab] OR nutrition*[tiab] OR supplement*[tiab]) AND humans[mh]',
    'q06_fattyacid_skin_uv': '(("fatty acid"[tiab] OR "fatty acids"[tiab]) AND skin[tiab] AND (ultraviolet[tiab] OR UV[tiab])) AND humans[mh]',
    'q07_photoprotection_nutrition': '("systemic photoprotection"[tiab] OR "oral photoprotection"[tiab] OR "nutritional photoprotection"[tiab] OR "dietary photoprotection"[tiab])',
    'q08_epa_sunburn': '(eicosapentaenoic[tiab] OR "fish oil"[tiab] OR omega-3[tiab]) AND (sunburn[tiab] OR "UV-induced"[tiab] OR photosensitivit*[tiab] OR "solar simulated radiation"[tiab]) AND humans[mh]',
    'q09_carotenoid_uv_human': '(carotenoid*[tiab] OR "beta-carotene"[tiab] OR lycopene[tiab] OR lutein[tiab] OR astaxanthin[tiab]) AND (erythema[tiab] OR "UV protection"[tiab] OR photoprotect*[tiab]) AND humans[mh]',
    'q10_uv_p53_diet': '(ultraviolet[tiab] OR UV[tiab]) AND skin[tiab] AND (p53[tiab] OR "DNA damage"[tiab] OR "thymine dimer"[tiab] OR "cyclobutane pyrimidine"[tiab]) AND (omega-3[tiab] OR "fish oil"[tiab] OR EPA[tiab] OR supplement*[tiab] OR antioxidant*[tiab]) AND humans[mh]',
    'q11_reviews': '(("minimal erythema dose"[tiab] OR photoprotect*[tiab]) AND (diet*[tiab] OR nutrition*[tiab] OR supplement*[tiab] OR "fatty acid*"[tiab] OR antioxidant*[tiab])) AND (systematic[sb] OR meta-analysis[pt] OR review[pt])',
    'q12_uv_prostaglandin_skin': '(ultraviolet[tiab] OR UV[tiab]) AND skin[tiab] AND (prostaglandin*[tiab] OR "PGE2"[tiab] OR "lipid mediator*"[tiab] OR eicosanoid*[tiab]) AND humans[mh]',
}

GAPS: dict[str, str] = {
    'g01_linoleic_human_uv': '(linoleic[tiab] OR "omega-6"[tiab] OR "n-6"[tiab] OR "seed oil*"[tiab] OR "safflower"[tiab] OR "sunflower oil"[tiab] OR "corn oil"[tiab] OR "soybean oil"[tiab]) AND (erythema[tiab] OR sunburn[tiab] OR "minimal erythema"[tiab]) AND humans[mh]',
    'g02_dietary_fat_uv_human': '(("dietary fat"[tiab] OR "fat intake"[tiab] OR "low-fat diet"[tiab] OR "saturated fat"[tiab] OR "polyunsaturated fat"[tiab]) AND (skin[tiab] AND (ultraviolet[tiab] OR UV[tiab] OR sun[tiab]))) AND humans[mh]',
    'g03_rhodes_group': 'Rhodes LE[au] AND (erythema[tiab] OR ultraviolet[tiab] OR photoprotect*[tiab] OR "fatty acid*"[tiab])',
    'g04_pilkington': 'Pilkington SM[au] OR (Kendall AC[au] AND skin[tiab])',
    'g05_med_trial_any': '"minimal erythema dose"[tiab] AND (randomized controlled trial[pt] OR clinical trial[pt] OR "double-blind"[tiab] OR placebo[tiab])',
    'g06_omega3_sunburn_sysrev': '((omega-3[tiab] OR "fish oil"[tiab] OR EPA[tiab]) AND (erythema[tiab] OR sunburn[tiab] OR photoprotect*[tiab])) AND (systematic[sb] OR meta-analysis[pt])',
    'g07_black_dietaryfat': 'Black HS[au] AND (fat[tiab] OR "fatty acid*"[tiab] OR skin[tiab])',
    'g08_nutrient_med_broad': '("erythema* threshold*"[tiab] OR "sunburn threshold"[tiab] OR "UV sensitivity"[tiab] OR "photosensitivity"[tiab]) AND (supplement*[tiab] OR dietary[tiab] OR oral[tiab]) AND humans[mh]',
}


#: Every query the review runs, main search first. The PRISMA report records 20.
ALL_QUERIES: dict[str, str] = {**QUERIES, **GAPS}
