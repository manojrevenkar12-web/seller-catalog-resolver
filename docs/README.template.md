# seller-catalog-resolver

Catalogue quality for a DIY, home and garden marketplace where thousands of sellers list the same products in five languages. For each new listing it:

- puts the listing in the right category;
- reads its filter values (volts, ampere-hours, millimetres, thread sizes, pack sizes, colours), converting every unit to one canonical unit;
- attaches it to the existing product page when it is the same product;
- passes only genuine disagreements to a person.

A small model handles most listings. An LLM, or a VLM for facts that are only in the photo, is called only where the small model is unsure. Code checks every value against the listing before it is published.

> Generated from `results/` by `scr readme`. Do not edit by hand: edit `docs/README.template.md`.

## Results ({{split}} world, run once)

This is a simulated marketplace with a known truth (see [Limits](#limits)), seed {{seed}}:

- {{products}} products and {{sellers}} sellers;
- {{history}} listings in the reviewed catalogue the models learn from;
- {{stream}} new listings arriving over {{weeks}} weeks;
- a wave of bulk importers in week {{wave}}, writing in a style the catalogue has never seen.

Every design sees the same listings, and the reader gives the same answers to every design that asks it about a listing.

![Fully findable](docs/charts/findable.svg)

![Wrong values](docs/charts/wrong.svg)

| Design | Right category | Key facets right | Published values right | Wrong values / 1k | **Fully findable** | Cost / 1k listings | Reviewer h / 1k |
|---|---|---|---|---|---|---|---|
{{table}}

*Fully findable* means the listing is in the right category and every key filter value is right. That is the listing a customer filtering by "18 V" and "4.0 Ah" actually finds.

**What the numbers say:**

- **The resolver makes {{f_res}} of new listings fully findable.** The alternatives:
  - the seller's own category with rules: {{f_rules}} ({{d_rules}} points, 95% CI {{ci_rules}});
  - the LLM/VLM on every listing: {{f_llm}} ({{d_llm}} points, CI {{ci_llm}}).
- **Wrong filter values per 1,000 listings, by design:** {{w_res}} for the resolver; {{w_llm}} for the LLM on everything; {{w_rules}} for seller rules. A wrong value is worse than an empty one: it shows a 12 V drill to someone who filtered for 18 V.
- **Cost:** {{c_casc}} per 1,000 listings for the cascade, against {{c_llm}} for the LLM on everything.
  - The reader is called on {{reader_share}} of listings, and the VLM on {{vision_share}} only.
  - A person sees {{reviewed_share}} of listings.
  - Matching costs another {{pair_hours}} hours of pair review over the run, bringing the resolver to {{c_res}} per 1,000 listings.
- **Grounding is what keeps the reader honest.** Trusting the reader's values instead of checking them against the text or photo raises wrong values from {{w_casc}} to {{w_nog}} per 1,000 listings.
- **Category:** the cascade puts {{cat_casc}} of listings in the right category; sellers' own picks get {{cat_rules}} right.
- **The ceiling is the listing itself.** Only {{readable}} of new listings carry every key facet in their text or photo. For the rest, the resolver:
  - asks the seller ({{missing}} missing facets per 1,000 listings);
  - fills from the matched product page ({{filled}} facets filled);
  - corrects seller errors where a reviewer confirmed the duplicate ({{corrected}} facets corrected).

![Cost and quality](docs/charts/cost.svg)

### Matching duplicate offers

![Attached to existing page](docs/charts/matching.svg)

| Matching | Pair precision | Pair recall | Attached to existing page | …when GTIN or full model code is present | New listings in mixed clusters / 1k | Review hours |
|---|---|---|---|---|---|---|
{{match_table}}

The resolver attaches {{att_res}} of new listings to their existing product page; GTIN matching attaches {{att_gtin}}.

Two guards keep its merges {{p_res}} precise, both written as code:

- **Facets:** two listings whose published key facets disagree are never merged.
- **Variants:** a new listing is not merged into one of several variant pages, such as the 2.0 Ah and 4.0 Ah kits, unless its facets or model code tell them apart. {{held_variant}} high-scoring pairs were held for this reason.

With the same classifier and no guards, mixed clusters rise from {{mix_res}} to {{mix_clf}} per 1,000 new listings. With GTIN matching they are {{mix_gtin}}, because sellers copy a sibling variant's GTIN. Merging on title similarity alone collapses whole brands together: titles such as "Precisa Wasserwaage" are identical across products.

### Weekly retraining on what people and agreeing models confirm

![Flywheel](docs/charts/flywheel.svg)

Each week the small models retrain on two kinds of listing:

- listings reviewers resolved;
- listings where the small model and the reader independently agreed and every value is grounded.

In the last week, the bulk importers' listings get the right category {{imp_acc_r}} of the time with retraining, and {{imp_acc_f}} with a model that was never retrained. The share handled with no reader and no person in the last two weeks is {{imp_auto_r}} against {{imp_auto_f}}.

### How many reviewer hours, and how good the reader must be

| Reviewer hours a week | Fully findable | Wrong / 1k | Cost / 1k |
|---|---|---|---|
{{sweep_table}}

After grounding, people are needed for disagreements only ({{hours_rev}} h per 1,000 listings). Their time is better spent on duplicate pairs.

| Reader | LLM on everything: findable | wrong / 1k | Cascade: findable | wrong / 1k |
|---|---|---|---|---|
{{sens_table}}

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

{{claims}}

## Limits

- **The marketplace is simulated:** the products, sellers, writing styles, languages, photos and seller errors. Real listings are messier in ways this world does not model: free-text marketing copy, bundles, accessories sold as the product, and images of the wrong item.
- **The LLM and VLM are simulated** (`SimReader`) with stated accuracy and prices. The real adapter is in the code but is not run here. The sensitivity table shows how the conclusions move with a better or worse reader.
- **The small models are classical** (TF-IDF, logistic regression, gradient boosting). A fine-tuned small transformer or VLM served with vLLM would replace them behind the same interface. Training one is not part of this repository.
- **Reviewers are simulated:** 98.5% accurate, with a fixed number of seconds per listing and per pair.
- **Infrastructure:** the Airflow DAG and Kubernetes manifests are checked for shape, not deployed. pgvector retrieval is tested against a real database in CI.
- **Scale:** the taxonomy has 23 categories, not thousands, and a run covers about 13,000 listings, not millions.
