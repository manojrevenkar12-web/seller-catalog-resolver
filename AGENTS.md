# AGENTS.md

Catalogue quality for a multi-seller DIY marketplace: categorise listings, read and normalise their filter values,
match duplicate offers to product pages, and route only real disagreements to people.

## Fast feedback

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q      # ~20 s
scr claims                              # claims on the committed dev results
scr readme && git diff --exit-code README.md docs/charts/
```

`scr dev` reruns the whole dev study (about 4 minutes). Run it after any change under `src/scr/resolve`,
`src/scr/world` or `configs/`, then `scr claims`, `scr readme`, `scr export`.

## Invariants

1. **Models read, code decides.** A model value is published only after `snap` (allowed values, unit-slip fix) and,
   for reader values, `grounded` (in the text, spelled out, or in the photo). Never publish an ungrounded reader value.
2. **Empty beats wrong.** If nothing in a listing supports a facet, it stays empty and goes to the seller request
   queue. Do not fill facets from priors, brands or model codes.
3. **Guards are code.** Two listings with conflicting key facets, or a new listing that cannot be told apart from a
   sibling variant page, are never merged automatically. Do not move a guard into the pair model.
4. **Same luck for every design.** Randomness in the world, the reader and reviewers is keyed on (seed, listing,
   field) through `lib/keyed.py`. Never use call-order randomness in a comparison.
5. **Settings live in config.** Thresholds, reader accuracy and prices, reviewer time: `configs/resolver.yml`.
   World shape: `configs/world.yml`. No magic numbers in `resolve/`.
6. **Generated files are generated.** `README.md`, `docs/charts/*`, `results/*`, `dashboard/public/data/results.json`
   come from commands. Edit `docs/README.template.md` and the code instead.
7. **Held-out once.** `configs/claims.yml` is frozen once `results/heldout.lock` exists. `scr heldout` refuses to run
   twice. Never edit claims, thresholds or the world after the held-out run to change an outcome.

## Conventions

- Python 3.11+, ruff, line length 120. Small modules with a docstring that says why the module exists.
- Tests next to behaviour: a bug fix comes with a test that fails without it.
- Commit as the repository owner; keep messages in the imperative.
