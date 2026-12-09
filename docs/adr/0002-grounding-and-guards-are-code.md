# 0002: Grounding and matching guards are code, not model features

## Context
An LLM can read a listing well and still invent a value that is not there. A pair model can score two variants of a
drill as the same product, because their titles are nearly identical.

## Decision
- A reader value is published only if a parsed number in the listing maps to it, it is spelled out in the
  description, or it is a visual facet read from the photo.
- Two listings whose key facets disagree are never merged automatically.
- A new listing is not merged into one of several sibling variant pages unless its facets or its full model code
  tell them apart.
- New listings merge with each other only when every numeric key facet is present and equal.

## Consequences
Wrong values roughly halve against trusting the reader, and mixed-product clusters fall sharply. Some true duplicates
are not merged automatically; they go to pair review or stay separate. Both effects are measured in the README.
