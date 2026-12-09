# seller-catalog-resolver

Catalogue quality for a DIY, home and garden marketplace where thousands of sellers list the same products in five languages. For each new listing it:

- puts the listing in the right category;
- reads its filter values (volts, ampere-hours, millimetres, thread sizes, pack sizes, colours), converting every unit to one canonical unit;
- attaches it to the existing product page when it is the same product;
- passes only genuine disagreements to a person.

A small model handles most listings. An LLM, or a VLM for facts that are only in the photo, is called only where the small model is unsure. Code checks every value against the listing before it is published.

> Generated from `results/` by `scr readme`. Do not edit by hand: edit `docs/README.template.md`.

## Results (held-out world, run once)

This is a simulated marketplace with a known truth (see [Limits](#limits)), seed 6161:

- 5,606 products and 290 sellers;
- 4,051 listings in the reviewed catalogue the models learn from;
- 7,597 new listings arriving over 6 weeks;
- a wave of bulk importers in week 3, writing in a style the catalogue has never seen.

Every design sees the same listings, and the reader gives the same answers to every design that asks it about a listing.

![Fully findable](docs/charts/findable.svg)

![Wrong values](docs/charts/wrong.svg)

| Design | Right category | Key facets right | Published values right | Wrong values / 1k | **Fully findable** | Cost / 1k listings | Reviewer h / 1k |
|---|---|---|---|---|---|---|---|
| Seller's category + rules | 89.4% | 65.6% | 91.1% | 138 | **50.4%** | €0.00 | 0.00 |
| Small models only | 97.0% | 72.4% | 96.0% | 65 | **56.5%** | €0.02 | 0.00 |
| LLM/VLM on every listing | 93.8% | 72.4% | 88.3% | 207 | **57.6%** | €8.95 | 0.00 |
| Cascade | 99.3% | 79.5% | 97.1% | 51 | **65.5%** | €6.17 | 0.12 |
| Cascade, reader trusted | 99.3% | 79.5% | 93.4% | 122 | **65.6%** | €5.97 | 0.11 |
| Cascade, no reviewers | 98.9% | 78.9% | 97.0% | 53 | **64.9%** | €2.62 | 0.00 |
| Cascade, never retrained | 99.0% | 79.1% | 96.9% | 54 | **65.2%** | €6.86 | 0.14 |
| Resolver (cascade + matching) | 99.3% | 81.0% | 97.0% | 55 | **68.0%** | €50.00 | 1.58 |

*Fully findable* means the listing is in the right category and every key filter value is right. That is the listing a customer filtering by "18 V" and "4.0 Ah" actually finds.

**What the numbers say:**

- **The resolver makes 68.0% of new listings fully findable.** The alternatives:
  - the seller's own category with rules: 50.4% (+17.6 points, 95% CI 16.8 to 18.5);
  - the LLM/VLM on every listing: 57.6% (+10.5 points, CI 9.8 to 11.2).
- **Wrong filter values per 1,000 listings, by design:** 55 for the resolver; 207 for the LLM on everything; 138 for seller rules. A wrong value is worse than an empty one: it shows a 12 V drill to someone who filtered for 18 V.
- **Cost:** €6.17 per 1,000 listings for the cascade, against €8.95 for the LLM on everything.
  - The reader is called on 46.5% of listings, and the VLM on 11.0% only.
  - A person sees 1.2% of listings.
  - Matching costs another 11.1 hours of pair review over the run, bringing the resolver to €50.00 per 1,000 listings.
- **Grounding is what keeps the reader honest.** Trusting the reader's values instead of checking them against the text or photo raises wrong values from 51 to 122 per 1,000 listings.
- **Category:** the cascade puts 99.3% of listings in the right category; sellers' own picks get 89.4% right.
- **The ceiling is the listing itself.** Only 66.6% of new listings carry every key facet in their text or photo. For the rest, the resolver:
  - asks the seller (387 missing facets per 1,000 listings);
  - fills from the matched product page (290 facets filled);
  - corrects seller errors where a reviewer confirmed the duplicate (27 facets corrected).

![Cost and quality](docs/charts/cost.svg)

### Matching duplicate offers

![Attached to existing page](docs/charts/matching.svg)

| Matching | Pair precision | Pair recall | Attached to existing page | …when GTIN or full model code is present | New listings in mixed clusters / 1k | Review hours |
|---|---|---|---|---|---|---|
| GTIN only | 80.7% | 22.9% | 24.3% | 34.6% | 65 | 0.0 |
| Title similarity | 1.1% | 3.3% | 1.3% | 1.5% | 246 | 0.0 |
| Classifier, no guards | 74.2% | 49.0% | 45.6% | 60.8% | 154 | 0.0 |
| Resolver | 90.6% | 55.4% | 53.9% | 70.2% | 41 | 11.1 |

The resolver attaches 53.9% of new listings to their existing product page; GTIN matching attaches 24.3%.

Two guards keep its merges 90.6% precise, both written as code:

- **Facets:** two listings whose published key facets disagree are never merged.
- **Variants:** a new listing is not merged into one of several variant pages, such as the 2.0 Ah and 4.0 Ah kits, unless its facets or model code tell them apart. 951 high-scoring pairs were held for this reason.

With the same classifier and no guards, mixed clusters rise from 41 to 154 per 1,000 new listings. With GTIN matching they are 65, because sellers copy a sibling variant's GTIN. Merging on title similarity alone collapses whole brands together: titles such as "Precisa Wasserwaage" are identical across products.

### Weekly retraining on what people and agreeing models confirm

![Flywheel](docs/charts/flywheel.svg)

Each week the small models retrain on two kinds of listing:

- listings reviewers resolved;
- listings where the small model and the reader independently agreed and every value is grounded.

In the last week, the bulk importers' listings get the right category 99.0% of the time with retraining, and 97.3% with a model that was never retrained. The share handled with no reader and no person in the last two weeks is 50.1% against 42.9%.

### How many reviewer hours, and how good the reader must be

| Reviewer hours a week | Fully findable | Wrong / 1k | Cost / 1k |
|---|---|---|---|
| 0 | 65.2% | 50 | €2.54 |
| 1 | 65.5% | 51 | €6.17 |
| 2 | 65.5% | 51 | €6.17 |
| 5 | 65.5% | 51 | €6.17 |
| 45 | 65.5% | 51 | €6.17 |

After grounding, people are needed for disagreements only (0.12 h per 1,000 listings). Their time is better spent on duplicate pairs.

| Reader | LLM on everything: findable | wrong / 1k | Cascade: findable | wrong / 1k |
|---|---|---|---|---|
| stronger reader | 62.8% | 96 | 65.7% | 46 |
| weaker reader | 52.6% | 304 | 65.2% | 54 |

A stronger LLM narrows the gap but does not close it: an LLM still invents values that are not in the listing, and only a check against the text catches them.

### Dashboard

`cd dashboard && npm ci && npm run dev` opens the same numbers, plus resolved example listings with their evidence highlighted.

| One listing at a time | Designs compared |
|---|---|
| ![Listings view](docs/screens/listings.png) | ![Designs view](docs/screens/designs.png) |
| **Duplicate offers** | **Weeks and claims** |
| ![Matching view](docs/screens/matching.png) | ![Weekly view](docs/screens/weekly.png) |

## How it works

```mermaid
flowchart LR
  A[New listing<br/>title, description,<br/>seller category, GTIN, photo] --> P[Parser<br/>units to canonical values]
  P --> S[Small models<br/>category: char n-gram logistic regression<br/>attributes: which number is which]
  S -->|confident| V{Validation<br/>allowed values,<br/>cm/mm slip fix}
  S -->|unsure| R[Reader<br/>LLM on text,<br/>VLM on photo if needed]
  R --> G{Grounding<br/>value in text,<br/>spelled out, or photo}
  G -->|supported| V
  G -->|not supported| Q[Reviewer queue<br/>disagreements only]
  V --> M[Matching<br/>pgvector neighbours + GTIN + model code<br/>pair model, facet and variant guards]
  M --> E[Enrichment<br/>fill from the product page]
  E --> PUB[Publish facets<br/>and page link]
  Q --> PUB
  PUB --> T[Weekly retrain<br/>reviewed + agreed rows]
  T --> S
```

- **Parser** (`resolve/parse.py`): turns "1/2\"", "1,2 kW", "5000 mAh", "3G2,5", "M8x40", "30x60 cm" and "blanc chaud" into canonical values. Model codes such as `CE-67X8` are not read as dimensions.
- **Small models** (`resolve/models.py`): TF-IDF over character n-grams with a logistic regression for the category (multilingual by construction, retrained in seconds). A logistic regression over (attribute, number) features decides which number is the diameter and which the length.
- **Reader** (`resolve/reader.py`): `OpenAIReader` asks for structured output against the category schema and quotes its evidence. In the study, `SimReader` stands in for it; its accuracy and price are stated in `configs/resolver.yml` and varied above.
- **Route** (`resolve/route.py`): decides who settles each field.
  - Small model above threshold: publish.
  - Reader value grounded in the text, spelled out, or in the photo: publish.
  - Disagreement with some evidence present: a reviewer decides.
  - No evidence at all: ask the seller. Never guess.
- **Matching** (`resolve/match.py`, `store/pgvector.py`):
  - Candidates come from 128-dimension embeddings in pgvector (HNSW, cosine), plus GTIN and model-code blocks.
  - A gradient-boosted pair model scores them; the guards are code; uncertain pairs go to review.
- **Pipeline** (`pipeline/dag.py`): a weekly Airflow DAG runs extract, resolve, quality gate, reader batch, match and enrich, publish, retrain. The quality gate stops the run if the share of listings sent to the reader jumps.
- **Service** (`service/app.py`): FastAPI `POST /v1/listings:resolve` returns the category, every facet with its evidence, and what is still open or missing. It runs in Docker on Kubernetes (`deploy/k8s`).

## Run it

```bash
pip install -e ".[dev]"
pytest -q                     # unit tests; the pgvector test runs when PG_DSN is set
scr dev                       # the dev world, every design (about 4 minutes)
scr claims                    # pre-registered claims on the dev results
scr resolve "Voltrex perceuse visseuse 18V 4,0Ah KR-21N6" --description "Mandrin: 13 mm"
uvicorn scr.service.app:app   # the API
cd dashboard && npm ci && npm run dev   # the dashboard
```

## Pre-registered claims

The claims in `configs/claims.yml` were written after the dev world and committed before the held-out world was run. `results/heldout.lock` records the commit. The held-out world was run once; see `docs/HELDOUT_LOG.md`.

**15 of 15 hold on the heldout world.**

| | Claim |
|---|---|
| ✅ | The resolver makes more new listings fully findable (right category, every key filter value right) than the seller's own category with first-match rules, by at least 10 points, and the 95% interval excludes zero. |
| ✅ | The resolver makes more listings fully findable than sending every listing to the LLM/VLM, and the interval excludes zero. |
| ✅ | Sending every listing to the LLM/VLM publishes at least twice as many wrong filter values per 1,000 listings as the cascade. |
| ✅ | The cascade (small models, reader where unsure, reviewers for disagreements) costs less per 1,000 listings than the LLM/VLM on everything. |
| ✅ | Checking every reader value against the text or photo at least halves wrong filter values compared with trusting the reader. |
| ✅ | The cascade puts at least 98% of new listings in the right category; the seller's own pick manages at most 92%. |
| ✅ | At least 96% of the filter values the cascade publishes are right. |
| ✅ | Matching new listings to existing product pages adds at least 1 point of key-facet coverage and costs at most 10 wrong values per 1,000 listings. |
| ✅ | Merges made by the resolver are at least 88% precise (pairwise), more precise than GTIN alone. |
| ✅ | The resolver attaches at least 1.8 times as many new listings to their existing product page as GTIN matching. |
| ✅ | Fewer new listings end up in a cluster that mixes products than with GTIN matching, and less than half as many as with the same classifier without the facet and variant guards. |
| ✅ | After the bulk importers arrive, weekly retraining raises their category accuracy in the last week by at least 1 point over a frozen model. |
| ✅ | Weekly retraining handles more of the importers' listings without the reader or a person in the last two weeks than a frozen model. |
| ✅ | The cascade needs at most half an hour of reviewer time per 1,000 new listings. |
| ✅ | With a stronger or a weaker reader, the cascade still makes more listings findable, with fewer wrong values, than the reader on everything. |

## Limits

- **The marketplace is simulated:** the products, sellers, writing styles, languages, photos and seller errors. Real listings are messier in ways this world does not model: free-text marketing copy, bundles, accessories sold as the product, and images of the wrong item.
- **The LLM and VLM are simulated** (`SimReader`) with stated accuracy and prices. The real adapter is in the code but is not run here. The sensitivity table shows how the conclusions move with a better or worse reader.
- **The small models are classical** (TF-IDF, logistic regression, gradient boosting). A fine-tuned small transformer or VLM served with vLLM would replace them behind the same interface. Training one is not part of this repository.
- **Reviewers are simulated:** 98.5% accurate, with a fixed number of seconds per listing and per pair.
- **Infrastructure:** the Airflow DAG and Kubernetes manifests are checked for shape, not deployed. pgvector retrieval is tested against a real database in CI.
- **Scale:** the taxonomy has 23 categories, not thousands, and a run covers about 13,000 listings, not millions.
