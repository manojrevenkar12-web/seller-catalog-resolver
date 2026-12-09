# 0001: Small models first, the LLM only where they are unsure

## Context
A marketplace with millions of listings could send every listing to an LLM or VLM. That is simple to build and
expensive to run, and an LLM asked for a value that is not in the listing will sometimes return one anyway.

## Decision
A character n-gram categoriser and an attribute assigner trained on the reviewed catalogue answer first. The reader is
called only for listings where either is below its threshold (`configs/resolver.yml`), and the VLM only when a visual
key facet is still open and a photo exists.

## Consequences
The reader is called on about half the listings and the VLM on about a tenth, at a lower cost than calling it on
everything and with fewer wrong values. Small models need retraining when sellers change style: see ADR 0003.
