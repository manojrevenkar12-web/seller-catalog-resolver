# Held-out log

The held-out world (seed 6161) is run once, after the claims in `configs/claims.yml` are committed and locked
(`results/heldout.lock`). This file records what happened.

## 9 December 2026: the one run

- Claims locked at commit `56096f4` (`results/heldout.lock`, sha `2b42da298c72438f`).
- `scr heldout` ran once on seed 6161: 7,597 new listings, 5,606 products.
- **15 of 15 pre-registered claims held.** No claim, threshold, world setting or line of resolver code was changed
  between the lock and the run.
- Closest margins:
  - `matching_fills_facets`: coverage +1.6 points against a +1.0 bar.
  - `retraining_learns_new_sellers`: +1.6 points against a +1.0 bar.
- Not claimed, but worth knowing: on this world the resolver's cost per 1,000 listings (€50) is dominated by pair
  review for matching (11.1 hours over six weeks). The catalogue cascade on its own costs €6.17 per 1,000.
