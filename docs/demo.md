# The 60-second demo

For showing someone what this is without them reading anything. Timings are from a real
run; the whole thing fits in a minute if the dashboard is already built.

## Before you start

```bash
export NPI_TEST_DSN='dbname=npi_test'
npm --prefix frontend run build:static
python3 scripts/export_static_api.py --out frontend/dist/api
(cd frontend/dist && python3 -m http.server 8199)
```

## 0:00 — the question, and the answer nobody wants

> "The claim that seed oils make you burn more easily is everywhere. This checks it against
> the trials."

Open **http://localhost:8199**. Point at the four tiles.

> "The answer is that the trial has never been run. Not weak evidence — no evidence. A
> dedicated search returns zero human trials manipulating dietary linoleic acid and
> measuring erythema. That's the finding."

## 0:15 — the thing that makes it a synthesis rather than an opinion

Click **Synthesis**. Point at the design gradient: **+70.7% → +15.3% → −1.5%**.

> "Uncontrolled studies report a 70% rise in burn threshold. Controlled active arms report
> 15%. Control arms — people taking nothing — move −1.5%. The better the study, the smaller
> the benefit."

Scroll to **Does the gradient survive dropping a trial?**

> "And that isn't one study carrying it. Drop each of the ten trials in turn and the
> ordering holds every time. Though the magnitude swings from +50% to +94%, because that
> stratum has three arms — so the ordering is the finding, not the percentages."

## 0:35 — the honesty, which is the actual point

Click **Conclusions**.

> "Every conclusion is graded, and most of them are 'limited' or 'insufficient'. A random
> forest hit R² = 0.54 here — then ablation showed it had learned study *design*, not
> biology. Its top feature would have published as 'longer supplementation produces greater
> photoprotection'. No model is reported."

## 0:45 — it maintains itself

```bash
python3 scripts/living_review.py --dry-run
```

> "A monthly Action re-runs the 20 pre-registered searches and opens a pull request with
> anything new, screened by the same rules. 23 seconds, about 20 requests, because the
> baseline is committed and it only fetches what it hasn't seen."

> "Its first run found 211 records the corpus had never screened — but only 11 of them were
> published recently. The rest were a retrieval backlog from a search cap that got lifted
> and never re-run. It says that, rather than claiming 211 discoveries."

## 0:55 — close

```bash
python3 scripts/check_db_freshness.py
```

> "And this tells you when the database has drifted from the inputs the committed reports
> were built from. It's how I found that the dev database was 11 records and 633 evidence
> terms behind the code."

---

## If they have longer, the three places to look

1. **`db/schema.sql`** — `trial_families` above `studies`, arms on the trial not the paper.
   A partial unique index makes it physically impossible for two companion papers to both
   enter the synthesis set. Counting publications would have inflated 569 participants to 819.
2. **`src/meta_analysis/effect_sizes.py`** — raises `InsufficientData` rather than guessing.
   Within-arm changes get no standard error, because the variance of a paired change needs a
   pre/post correlation no trial reports.
3. **`docs/limitations.md`** — including the two findings that make the project look worse:
   the corpus under-recalls its own search, and no formal RoB 2 / ROBINS-I assessment was
   ever carried out, so the tables reserved for it are deliberately empty.
