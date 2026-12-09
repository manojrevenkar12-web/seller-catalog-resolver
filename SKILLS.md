# SKILLS.md

## Add a category

1. Add a `Category` to `src/scr/world/taxonomy.py`: nouns in all five languages, attributes with allowed values,
   `key=True` on filter facets, `visual=True` on what a photo shows, `confusable` neighbours.
2. Add labels for any new attribute to `LABELS`, and its dimension to `ATTR_DIM` in `resolve/parse.py`.
3. If sellers write it in a new unit or pattern, extend the parser and add a case to `tests/test_parse.py`.
4. `pytest -q`, then `scr dev && scr claims`. The new category must not lower `category_accuracy` below the claim.

## Change a threshold

Thresholds are in `configs/resolver.yml`. Change one only on the dev world, rerun `scr dev`, and record why in an ADR.
After the held-out run, thresholds are frozen for that run's claims.

## Swap the reader for a real model

`OpenAIReader` in `resolve/reader.py` returns the same fields as `SimReader`. To evaluate a real model, label a sample
of listings, run both readers on it, and compare accuracy by field against `configs/resolver.yml`'s assumptions before
trusting the study's cost and quality numbers for that model.

## Look at a disagreement

`scr resolve "<title>" --description "<desc>"` prints the category, every facet with its evidence, and what is open
or missing. Open means evidence exists but the models disagree; missing means there is nothing to read.
