# Runbook

## The weekly run stopped at `quality_report`
The share of listings sent to the reader is above the limit (70% by default). Usually a new seller or a feed in an
unusual format.
1. Group the week's `resolved.json` by seller and find the ones with the highest `needs_reader` share.
2. Look at five of their listings with `scr resolve`. A new unit or abbreviation: extend the parser (SKILLS.md). A new
   writing style: let the week's reviewed rows retrain the model, and lower that seller's volume into the reader batch.
3. Rerun from `resolve_listings`.

## Customers report a product in the wrong filter
1. Find the listing and its published facets; the API response shows the source and evidence for each.
2. Source `small_model` or `reader` with evidence that does not mean the value: a parser or assigner bug. Add the case
   to `tests/test_parse.py` and fix.
3. Source `reviewer`: a reviewer error or a seller error the reviewer copied; correct it and note the seller.
4. Value came from enrichment: check the cluster for a wrong merge (two variants on one page) and split it.

## Two different products share one page
1. Split the cluster; mark the pair as different in the pair-review log so the pair model learns it.
2. Check whether a guard should have stopped it: conflicting facets (guard 1) or a variant family (guard 2).
