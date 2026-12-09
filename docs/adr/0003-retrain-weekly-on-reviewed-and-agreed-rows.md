# 0003: Retrain weekly on what reviewers resolved and what two readers agreed on

## Context
When a new cohort of sellers arrives with its own abbreviations, a model trained once falls behind, and more of their
listings go to the reader and to people.

## Decision
Each week the small models retrain on the reviewed catalogue, on listings reviewers resolved, and on listings where the
small model and the reader agreed on the category and every published value is grounded ("silver" rows).

## Consequences
On the importer cohort, category accuracy and the share handled without escalation recover within two to three weeks.
Silver rows can teach the model a shared mistake of both readers; the Airflow quality gate and the weekly claims on
reviewer-resolved rows are the check.
